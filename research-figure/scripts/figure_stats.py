"""Explicitly requested tests on raw observations, with auditable Excel output."""

import math
import warnings
from collections import defaultdict
from inspect import signature
from io import BytesIO
from itertools import combinations
from zipfile import ZipFile

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from scipy import stats

from figure_workbook import append_worksheet


GROUP_TESTS = {"welch_t", "student_t", "paired_t", "anova"}
CORRELATIONS = {"pearson", "spearman"}
RESULT_FIELDS = ("name", "method", "source", "variables", "n", "statistic", "p",
                 "family", "p_holm", "status", "detail",
                 "comparison", "mean_difference", "p_adjusted", "adjustment")


class TestUnavailable(ValueError):
    pass


def selected_groups(table, test):
    labels = table.labels(test["group"])
    values = table.numbers(test["value"], allow_missing=True)
    names = test["groups"]
    if len(set(names)) != len(names):
        raise ValueError("list each group only once")
    identity = table.labels(test["pair"], allow_missing=True) if test["method"] == "paired_t" else labels
    observations = {name: [] for name in names}
    for label, value, pair in zip(labels, values, identity):
        if label not in observations:
            continue
        if value is None and test.get("missing") != "omit":
            raise TestUnavailable("blank observation; set missing=omit only if appropriate")
        if value is not None:
            observations[label].append((pair, value))
    if test["method"] == "paired_t":
        a, b = (dict(observations[name]) for name in names)
        if any(None in group or len(group) != len(observations[name])
               for name, group in zip(names, (a, b))):
            raise TestUnavailable("pair IDs must be nonblank and unique within each group")
        if a.keys() != b.keys() and test.get("missing") != "omit":
            raise TestUnavailable("unmatched pair IDs; check the selection or explicitly omit")
        shared = [key for key in a if key in b]
        return [[group[key] for key in shared] for group in (a, b)]
    return [[value for _, value in observations[name]] for name in names]


def group_test(table, test, row, descriptives):
    method, names = test["method"], test["groups"]
    minimum_groups = 3 if method == "anova" else 2
    if len(names) < minimum_groups or method != "anova" and len(names) != 2:
        raise ValueError(f"{method}: expected {'at least 3' if method == 'anova' else '2'} named groups")
    row["variables"] = f"{test['value']} by {test['group']}: {', '.join(names)}"
    values = selected_groups(table, test)
    row["n"] = ", ".join(f"{name}: {len(group)}" for name, group in zip(names, values))
    for name, group in zip(names, values):
        descriptives.append((row["name"], name, len(group), float(np.mean(group)) if group else None,
                             float(np.std(group, ddof=1)) if len(group) > 1 else None))
    if any(len(group) < 2 for group in values):
        raise TestUnavailable("at least two observations per selected group or two matched pairs are required")
    if method == "anova":
        row["detail"] = "One-way independent-groups ANOVA; equal within-group variance assumed"
        return stats.f_oneway(*values), values
    alternative = test.get("alternative", "two-sided")
    row["detail"] = f"{alternative}; {'paired by ' + test['pair'] if method == 'paired_t' else 'independent groups'}"
    if method == "paired_t":
        return stats.ttest_rel(*values, alternative=alternative), values
    return stats.ttest_ind(*values, equal_var=method == "student_t", alternative=alternative), values


def post_hoc_plan(test):
    options = test.get("post_hoc")
    if options is None:
        return None
    if test["method"] != "anova" or not isinstance(options, dict):
        raise ValueError("post_hoc must be an object on a one-way ANOVA test")
    method = options.get("method")
    if method == "tukey_hsd":
        return method, None
    if method == "dunnett":
        control = options.get("control")
        if control not in test["groups"]:
            raise ValueError("Dunnett's test needs a control named in groups")
        return method, test["groups"].index(control)
    raise ValueError("Choose tukey_hsd or dunnett for post_hoc")


def compare_groups(plan, names, values, parent):
    method, control = plan
    counts = [len(sample) for sample in values]
    means = [float(np.mean(sample)) for sample in values]
    if method == "tukey_hsd":
        result = stats.tukey_hsd(*values)
        comparisons = [(a, b, result.statistic[a, b], result.pvalue[a, b])
                       for a, b in combinations(range(len(names)), 2)]
        adjustment = "Tukey HSD" if len(set(counts)) == 1 else "Tukey-Kramer"
    else:
        treatments = [i for i in range(len(names)) if i != control]
        # SciPy 1.15 renamed random_state to rng.
        rng_key = "rng" if "rng" in signature(stats.dunnett).parameters else "random_state"
        result = stats.dunnett(*(values[i] for i in treatments), control=values[control],
                               **{rng_key: np.random.default_rng(0)})
        comparisons = [(a, control, statistic, p)
                       for a, statistic, p in zip(treatments, result.statistic, result.pvalue)]
        adjustment = "Dunnett"

    for a, b, statistic, p in comparisons:
        row = {key: parent[key] for key in ("name", "source", "variables")}
        row.update(method=method, comparison=f"{names[a]} - {names[b]}",
                   n=f"{names[a]}: {counts[a]}, {names[b]}: {counts[b]}",
                   mean_difference=means[a] - means[b], adjustment=adjustment)
        if math.isfinite(statistic) and math.isfinite(p):
            row.update(statistic=float(statistic), p_adjusted=float(p), status="ok",
                       detail="Two-sided; family-wise adjustment")
        else:
            row.update(status="not run", detail="post hoc statistic or adjusted p-value is undefined")
        yield row


def correlation_test(table, test, row):
    row["variables"] = f"{test['x']} vs {test['y']}"
    x = table.numbers(test["x"], allow_missing=True)
    y = table.numbers(test["y"], allow_missing=True)
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    row["n"] = len(pairs)
    if len(pairs) != len(x) and test.get("missing") != "omit":
        raise TestUnavailable("blank pair member; set missing=omit only if appropriate")
    if len(pairs) < 3:
        raise TestUnavailable("at least three complete pairs are required")
    x, y = (np.asarray(series) for series in zip(*pairs))
    if np.ptp(x) == 0 or np.ptp(y) == 0:
        raise TestUnavailable("correlation is undefined for a constant column")
    alternative = test.get("alternative", "two-sided")
    if test["method"] == "pearson":
        row["detail"] = f"{alternative}; Pearson analytic p-value"
        return stats.pearsonr(x, y, alternative=alternative)
    if len(pairs) > 500:
        row["detail"] = f"{alternative}; Spearman asymptotic p-value"
        return stats.spearmanr(x, y, alternative=alternative)

    x, y = stats.rankdata(x), stats.rankdata(y)
    x -= np.mean(x)
    y -= np.mean(y)
    denominator = np.linalg.norm(x) * np.linalg.norm(y)

    def rho(ranks, axis):
        return np.sum(ranks * y, axis=axis) / denominator

    exact = len(x) <= 8
    count = np.inf if exact else 9999
    row["detail"] = (f"{alternative}; exact pairings permutation" if exact
                     else f"{alternative}; 9999 pairings permutations (seed 0)")
    result = stats.permutation_test((x,), rho, permutation_type="pairings", n_resamples=count,
                                    batch=256, alternative=alternative, random_state=0)
    return result.statistic, result.pvalue


def run_tests(tables, tests, default_source):
    results, descriptives = [], []
    for index, test in enumerate(tests, start=1):
        method = test["method"]
        if method not in GROUP_TESTS | CORRELATIONS:
            raise ValueError(f"Unknown statistical test {method!r}")
        plan = post_hoc_plan(test)
        table = tables[test.get("source", default_source)]
        row = dict(name=test.get("name", f"{method} {index}"), method=method,
                   source=table.source, family=test.get("family"), status="ok")
        with warnings.catch_warnings(record=True) as messages:
            warnings.simplefilter("always")
            try:
                if method in GROUP_TESTS:
                    (statistic, p), values = group_test(table, test, row, descriptives)
                else:
                    statistic, p = correlation_test(table, test, row)
                if not all(math.isfinite(value) for value in (statistic, p)):
                    raise TestUnavailable("statistic is undefined for these observations")
                row.update(statistic=float(statistic), p=float(p))
                if messages:
                    row["detail"] += " | " + " | ".join(str(message.message) for message in messages)
            except TestUnavailable as error:
                row.update(status="not run", detail=str(error))
        results.append(row)
        if plan is not None and row["status"] == "ok":
            results.extend(compare_groups(plan, test["groups"], values, row))

    families = defaultdict(list)
    for row in results:
        if row.get("family"):
            families[row["family"]].append(row)
    for rows in families.values():
        adjusted = 0.0
        valid = sorted((row for row in rows if row["status"] == "ok"), key=lambda row: row["p"])
        for index, row in enumerate(valid):
            adjusted = max(adjusted, min(1.0, (len(rows) - index) * row["p"]))
            row["p_holm"] = adjusted
    return results, descriptives


def append_rows(sheet, rows):
    for values in rows:
        sheet.append(values)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"


def fit_columns(sheet):
    for column in sheet.columns:
        width = max(len(str(cell.value or "")) for cell in column)
        sheet.column_dimensions[get_column_letter(column[0].column)].width = max(12, min(100, width + 3))


def add_table(sheet, headers, rows):
    append_rows(sheet, (headers, *rows))
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="264653")
    fit_columns(sheet)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def write_results(path, sources, tests, results, descriptives, *, source_workbook=None):
    book = Workbook()
    sheet = book.active
    test_rows = [tuple(row.get(key) for key in RESULT_FIELDS) for row in results]
    descriptive_headers = ("test", "group", "n", "mean", "sample SD")
    source_headers = ("field", "value")
    notes = [
        ("status", "Results recorded per requested test" if tests else "No statistical test requested"),
        ("p_holm", "Holm adjustment within each named family; blank if no family was supplied"),
        ("p_adjusted", "Family-wise adjusted p-value for an ANOVA post hoc comparison"),
        ("comparison", "The first group minus the second group for post hoc mean differences"),
        ("missing", "Tests omit missing observations only with an explicit missing=omit"),
    ]
    notes.extend((name, table.source) for name, table in sources.items())
    if source_workbook is None:
        sheet.title = "Tests"
        add_table(sheet, RESULT_FIELDS, test_rows)
        add_table(book.create_sheet("Descriptives"), descriptive_headers, descriptives)
        add_table(book.create_sheet("Sources"), source_headers, notes)
        book.save(path)
        return

    append_rows(sheet, (RESULT_FIELDS, *test_rows))
    fit_columns(sheet)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    sheet.append([])
    append_rows(sheet, (("Group descriptives",), descriptive_headers, *descriptives))
    sheet.append([])
    append_rows(sheet, (("Sources and notes",), source_headers, *notes))

    # The worksheet uses inline strings and default cell styles so it can use the original workbook's resources.
    with BytesIO() as buffer:
        book.save(buffer)
        with ZipFile(buffer) as generated:
            append_worksheet(source_workbook, path, "Statistics", generated.read("xl/worksheets/sheet1.xml"))
