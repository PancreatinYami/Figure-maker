"""Create equivalent Excel layouts and figure recipes from synthetic replicates."""

import json
import random
import statistics
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter


DOSES = (0, 2, 8, 20, 40)
SERIES = ("Control", "Formulation A", "Formulation B")
REPLICATE_HEADERS = [f"Rep{i}" for i in range(1, 7)]


def measurements():
    rng = random.Random(60913)
    centers = (
        (8.5, 11.2, 16.7, 21.4, 19.1),
        (9.1, 15.3, 23.2, 32.0, 28.1),
        (7.7, 12.1, 19.5, 25.4, 24.2),
    )
    return {
        (dose, series): [round(rng.gauss(centers[j][i], .65 + .18 * i + .17 * j), 4)
                         for _ in range(3 + (i + 2 * j) % 4)]
        for i, dose in enumerate(DOSES) for j, series in enumerate(SERIES)
    }


def source(file, sheet, area, **settings):
    return {"file": f"../inputs/{file.name}", "sheet": sheet.title, "range": area, **settings}


def rectangle(sheet, first="A1"):
    return f"{first}:{get_column_letter(sheet.max_column)}{sheet.max_row}"


def wide_values(samples):
    fields = ["Mean", "SD", *REPLICATE_HEADERS]
    headers = ["Dose", *(f"{label} {field}" for label in SERIES for field in fields)]
    rows = [headers]
    for dose in DOSES:
        row = [dose]
        for series in SERIES:
            values = samples[dose, series]
            row.extend([statistics.mean(values), statistics.stdev(values), *values])
            row.extend([None] * (len(REPLICATE_HEADERS) - len(values)))
        rows.append(row)
    return rows


def wide_layers(source_name, physical_start=None):
    layers = []
    width = 2 + len(REPLICATE_HEADERS)
    for index, series in enumerate(SERIES):
        if physical_start is None:
            columns = [f"{series} {field}" for field in ("Mean", "SD", *REPLICATE_HEADERS)]
        else:
            columns = [f"@{get_column_letter(physical_start + index * width + i)}" for i in range(width)]
        y, error, *replicates = columns
        layers.append({"kind": "bar", "source": source_name, "label": series,
                       "y": y, "error": error, "replicates": replicates})
    return layers


def write_recipe(folder, name, sources, layers, x=None, y_label="Response (a.u.)", category=True):
    figure = {
        "size": "wide",
        "x": x or {"column": "Dose", "scale": "category", "label": "Dose (µM)",
                   "order": [str(dose) for dose in DOSES]},
        "y_axes": [{"id": "left", "label": y_label}],
        "layers": layers,
    }
    if not category:
        figure["x"].pop("order", None)
        figure["x"]["scale"] = "linear"
    path = folder / f"{name}.json"
    path.write_text(json.dumps({"sources": sources, "figure": figure,
                                "style": {"overrides": {"legend_location": "below"}}},
                               indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def generate_layouts(folder):
    inputs, recipes = folder / "inputs", folder / "recipes"
    inputs.mkdir(parents=True, exist_ok=True)
    recipes.mkdir(parents=True, exist_ok=True)
    samples = measurements()
    wide = wide_values(samples)
    results = {}

    name = "01_wide_summary_and_replicates"
    file = inputs / f"{name}.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Response summary"
    for row in wide:
        sheet.append(row)
    heatmap = book.create_sheet("Standardized response")
    heatmap.append(["Dose", *SERIES])
    means = [[statistics.mean(samples[dose, series]) for dose in DOSES] for series in SERIES]
    for index, dose in enumerate(DOSES):
        heatmap.append([str(dose), *((row[index] - statistics.mean(row)) / statistics.stdev(row)
                                        for row in means)])
    book.save(file)
    results[name] = write_recipe(recipes, name, {"wide": source(file, sheet, rectangle(sheet))}, wide_layers("wide"))

    name = "02_tidy_observations"
    file = inputs / f"{name}.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Instrument readings"
    sheet.append(["Dose", "Condition", "Run ID", "Observed"])
    for (dose, series), values in samples.items():
        for run, value in enumerate(values, 1):
            sheet.append([dose, series, f"{dose}-{SERIES.index(series)}-{run}", value])
    book.save(file)
    sources = {f"series{i}": source(file, sheet, rectangle(sheet), where={"Condition": series})
               for i, series in enumerate(SERIES)}
    layers = [{"kind": "bar", "source": f"series{i}", "label": series, "y": "Observed",
               "aggregation": "mean_sd"} for i, series in enumerate(SERIES)]
    results[name] = write_recipe(recipes, name, sources, layers)

    name = "03_split_summary_and_raw_sheets"
    file = inputs / f"{name}.xlsx"
    book = Workbook()
    summary = book.active
    summary.title = "Reported results"
    summary.append(["Condition", "Dose", "Average", "St.Dev."])
    for (dose, series), values in samples.items():
        summary.append([series, dose, statistics.mean(values), statistics.stdev(values)])
    sources, layers = {}, []
    for i, series in enumerate(SERIES):
        raw = book.create_sheet(f"{series} raw")
        raw.append(["Dose", "Run", "Signal"])
        for dose in DOSES:
            for run, value in enumerate(samples[dose, series], 1):
                raw.append([dose, run, value])
        sources[f"summary{i}"] = source(file, summary, rectangle(summary), where={"Condition": series})
        sources[f"raw{i}"] = source(file, raw, rectangle(raw))
        layers.append({"kind": "bar", "source": f"summary{i}", "label": series,
                       "y": "Average", "error": "St.Dev.",
                       "replicate_data": {"source": f"raw{i}", "x": "Dose", "y": "Signal"}})
    book.save(file)
    results[name] = write_recipe(recipes, name, sources, layers)

    name = "04_merged_headers_and_offset"
    file = inputs / f"{name}.xlsx"
    book = Workbook()
    book.active.title = "Experiment log"
    book.active.append(["Synthetic validation workbook", "Results are on the Plate 2 tab"])
    sheet = book.create_sheet("Plate 2")
    sheet["A2"] = "Dose response – relative fluorescence"
    sheet["A3"] = "Run IDs and doses use the original instrument order"
    width = 2 + len(REPLICATE_HEADERS)
    for index, series in enumerate(SERIES):
        start = 5 + index * width
        sheet.merge_cells(start_row=6, end_row=6, start_column=start, end_column=start + width - 1)
        sheet.cell(6, start, series)
    repeated_headers = ["Dose", *(["Mean", "SD", *REPLICATE_HEADERS] * len(SERIES))]
    for row_index, row in enumerate([repeated_headers, *wide[1:]], 7):
        for column_index, value in enumerate(row, 4):
            sheet.cell(row_index, column_index, value)
    book.save(file)
    results[name] = write_recipe(recipes, name, {"merged": source(file, sheet, rectangle(sheet, "D7"))},
                                 wide_layers("merged", physical_start=5))

    name = "05_transposed_plate_table"
    file = inputs / f"{name}.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "Across doses"
    sheet["B2"] = "Treatments by column; values listed down the rows"
    for row_index, row in enumerate(zip(*wide), 4):
        for column_index, value in enumerate(row, 2):
            sheet.cell(row_index, column_index, value)
    book.save(file)
    results[name] = write_recipe(recipes, name, {"turned": source(file, sheet, rectangle(sheet, "B4"),
                                                                  transpose=True)}, wide_layers("turned"))
    return results


def gallery_recipes(folder, layouts):
    wide = json.loads(layouts["01_wide_summary_and_replicates"].read_text())
    tidy = json.loads(layouts["02_tidy_observations"].read_text())
    folder = folder / "recipes"
    sources = wide["sources"]
    summaries = [{key: value for key, value in layer.items() if key != "replicates"}
                 for layer in wide["figure"]["layers"]]
    gallery = {"bar": write_recipe(folder, "plot_bar", sources, summaries)}
    for plot in ("scatter", "line"):
        layers = [{"kind": plot, "label": layer["label"], "y": layer["y"], "show_points": True}
                  for layer in summaries]
        gallery[plot] = write_recipe(folder, f"plot_{plot}", sources, layers, category=False)
    for plot in ("box", "violin"):
        distribution = dict(tidy["sources"]["series0"], where={"Dose": 20})
        gallery[plot] = write_recipe(folder, f"plot_{plot}", {"samples": distribution},
                                     [{"kind": plot, "y": "Observed", "show_points": True}],
                                     x={"column": "Condition", "scale": "category", "label": "Condition"})
    summary = sources["wide"]
    colors = dict(summary, sheet="Standardized response", range="A1:D6")
    gallery["heatmap"] = write_recipe(folder, "plot_heatmap", {"matrix": colors}, [
        {"kind": "heatmap", "rows": "Dose", "columns": list(SERIES), "x_label": "Condition",
         "y_label": "Dose (µM)", "color_label": "Standardized response"}])
    gallery["line-bar"] = write_recipe(folder, "plot_line_bar", sources, [
        *summaries[:2], {"kind": "line", "y": summaries[2]["y"], "label": summaries[2]["label"], "show_points": True}
    ], category=False)
    return gallery


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    inputs = generate_layouts(destination)
    for recipe in (*inputs.values(), *gallery_recipes(destination, inputs).values()):
        print(recipe)
