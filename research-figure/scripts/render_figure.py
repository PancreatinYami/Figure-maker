#!/usr/bin/env python3
"""Render a research figure and manage reusable style presets."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path


# Prefer the caller's cache policy. A user cache may be read-only in Codex.
if not os.environ.get("MPLCONFIGDIR"):
    cache_dir = Path(tempfile.gettempdir()) / f"research-figure-mpl-{os.getuid()}"
    cache_dir.mkdir(mode=0o700, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(cache_dir)

from figure_data import read_table
from figure_plot import bar_has_replicates, render_figure
from figure_stats import run_tests, write_results
from figure_style import merge_style, read_style, resolve_style, size_mm, style_path
from figure_svg import learn_overrides


def read_json(path):
    return Path(path).read_text(encoding="utf-8")


def dump_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                          encoding="utf-8")


def save_preset(scope, name, changes, library=None):
    target = style_path(scope, name, library)
    before = read_style(target) if target.exists() else {}
    combined = merge_style(before, changes)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".json", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        dump_json(temporary, combined)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target.resolve()


def chart_kind(layers):
    kinds = {layer["kind"] for layer in layers}
    if kinds == {"bar", "line"}:
        return "line-bar"
    if kinds == {"bar"} and any(bar_has_replicates(layer) for layer in layers):
        return "bar-scatter"
    return layers[0]["kind"] if layers else "bar"


def select_stats_workbook(input_paths, source):
    excel_sources = {name: path for name, path in input_paths.items() if path.suffix.lower() in {".xlsx", ".xlsm"}}
    if source is not None:
        if source not in excel_sources:
            raise ValueError("--stats-workbook must name an Excel source in the recipe")
        return excel_sources[source]
    workbooks = set(excel_sources.values())
    if len(workbooks) > 1:
        raise ValueError("Several Excel files are in use. Select the results workbook with --stats-workbook SOURCE "
                         f"({', '.join(excel_sources)})")
    return next(iter(workbooks), None)


def run_plot(args):
    recipe = json.loads(read_json(args.recipe))
    base = Path(args.recipe).resolve().parent
    sources = recipe["sources"]
    default_source = recipe.get("default_source", next(iter(sources)))
    for override in args.data:
        source, separator, filename = override.partition("=")
        if separator:
            sources[source]["file"] = str(Path(filename).resolve())
        else:
            previous = (base / sources[default_source]["file"]).resolve()
            for selection in sources.values():
                if (base / selection["file"]).resolve() == previous:
                    selection["file"] = str(Path(source).resolve())
    tables = {name: read_table(spec, base) for name, spec in sources.items()}
    figure = recipe["figure"]
    library = None
    if args.style_library is not None:
        library = Path(args.style_library).expanduser().resolve()
    elif "library" in recipe.get("style", {}):
        library = (base / Path(recipe["style"]["library"]).expanduser()).resolve()
    style = resolve_style(recipe, chart_kind(figure["layers"]),
                          refresh=args.refresh_style or args.style_library is not None, library=library)
    size = size_mm(figure.get("size", "standard"))
    for index, previous in enumerate((args.match_width, args.match_height)):
        if previous:
            size[index] = size_mm(json.loads(read_json(previous))["figure"]["size"])[index]

    output = Path(args.output).resolve()
    if output.suffix.lower() != ".svg":
        raise ValueError("--output must be an .svg file")
    settings = output.with_suffix(".settings.json")
    figures_dir = next((parent for parent in output.parents if parent.name == "figures"), None)
    if figures_dir is not None:
        settings = (figures_dir.with_name("figure-settings") / settings.relative_to(figures_dir)).resolve()
    analysis = recipe.get("analysis", [])
    input_paths = {name: (base / source["file"]).resolve() for name, source in sources.items()}
    source_name = args.stats_workbook if args.stats_workbook is not None else recipe.get("stats_workbook")
    stats_workbook = select_stats_workbook(input_paths, source_name) if analysis or args.stats_output else None
    stats_suffix = stats_workbook.suffix.lower() if stats_workbook is not None else ".xlsx"
    stats_output = Path(args.stats_output).resolve() if args.stats_output else (
        output.with_suffix(f".stats{stats_suffix}") if analysis else None)
    if stats_output and stats_output.suffix.lower() != stats_suffix:
        raise ValueError(f"--stats-output must use {stats_suffix} for the selected data source")
    destinations = [output, settings, *([stats_output] if stats_output else [])]
    if set(input_paths.values()).intersection(destinations) or Path(args.recipe).resolve() in (output, stats_output):
        raise ValueError("Choose output files apart from the source data and recipe")
    results, descriptives = run_tests(tables, analysis, default_source)
    recipe["resolved_style"] = style
    figure["size"] = size
    for name, source in sources.items():
        source["file"] = os.path.relpath(input_paths[name], settings.parent)
    if library is not None:
        recipe.setdefault("style", {})["library"] = os.path.relpath(library, settings.parent)
    if args.stats_workbook is not None:
        recipe["stats_workbook"] = args.stats_workbook
    for destination in destinations:
        destination.parent.mkdir(parents=True, exist_ok=True)
    # Prepare every result before replacing any existing output.
    staged = []
    try:
        for destination in destinations:
            with tempfile.NamedTemporaryFile(prefix=f".{destination.stem}-", suffix=destination.suffix,
                                             dir=destination.parent, delete=False) as handle:
                staged.append(Path(handle.name))
        render_figure(figure, tables, default_source, style, size, staged[0])
        dump_json(staged[1], recipe)
        if stats_output:
            write_results(staged[2], tables, analysis, results, descriptives, source_workbook=stats_workbook)
        for temporary, destination in zip(staged, destinations):
            temporary.replace(destination)
            print(destination)
    finally:
        for temporary in staged:
            temporary.unlink(missing_ok=True)
    for row in results:
        if row["status"] != "ok":
            print(f"{row['name']}: {row['status']} — {row['detail']}", file=sys.stderr)


def run_learn(args):
    changes, review, matched = learn_overrides(args.original, args.edited)
    colors = {}
    for key in list(changes):
        if key.startswith("series:"):
            colors[bytes.fromhex(key.split(":", 1)[1]).decode("utf-8")] = changes.pop(key)
    if colors:
        changes["series_colors"] = colors
    print(json.dumps({"matched_objects": matched, "proposed_style": changes, "review": review},
                     indent=2, ensure_ascii=False))
    if args.apply:
        if review:
            raise ValueError("Review mixed changes and save the confirmed settings as a style JSON")
        if not changes:
            raise ValueError("No repeatable supported style changes were found")
        print(save_preset(args.scope, args.name, changes, args.style_library))


def run_save_style(args):
    changes = read_style(Path(args.overrides))
    print(save_preset(args.scope, args.name, changes, args.style_library))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    plot = actions.add_parser("plot", help="Render a recipe")
    plot.add_argument("recipe")
    plot.add_argument("--output", required=True, help="Editable SVG output path")
    plot.add_argument("--stats-output", help="Optional path for an Excel results workbook")
    plot.add_argument("--stats-workbook", metavar="SOURCE", help="Excel recipe source to copy when adding results")
    plot.add_argument("--data", action="append", default=[], metavar="[SOURCE=]FILE")
    plot.add_argument("--match-width", metavar="SETTINGS")
    plot.add_argument("--match-height", metavar="SETTINGS")
    plot.add_argument("--refresh-style", action="store_true")
    plot.add_argument("--style-library", metavar="DIRECTORY")
    plot.set_defaults(run=run_plot)
    learn = actions.add_parser("learn", help="Compare original and edited SVG artwork")
    learn.add_argument("original")
    learn.add_argument("edited")
    learn.add_argument("--apply", action="store_true")
    learn.add_argument("--scope", choices=("personal", "paper"), default="personal")
    learn.add_argument("--name", default="edited")
    learn.add_argument("--style-library", metavar="DIRECTORY")
    learn.set_defaults(run=run_learn)
    save = actions.add_parser("save-style", help="Save visual overrides as a named preset")
    save.add_argument("overrides", metavar="OVERRIDES.json")
    save.add_argument("--scope", choices=("personal", "paper"), required=True)
    save.add_argument("--name", required=True)
    save.add_argument("--style-library", metavar="DIRECTORY")
    save.set_defaults(run=run_save_style)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, TypeError, KeyError, ValueError, IndexError) as error:
        parser.exit(2, f"research-figure: {error}\n")


if __name__ == "__main__":
    main()
