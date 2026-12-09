---
name: research-figure
description: Create or regenerate research article plots from CSV or Excel as Illustrator-editable SVG, optionally export statistical tests to Excel, and build reusable figure styles from reference images or SVG edits.
---

# Research Figure

Use [the command guide](references/commands.md) for the required inputs by plot type, recipe fields, examples, and methods for Excel statistics. Use the bundled Python renderer so repeated requests keep the same measured style and SVG object structure.

When invoked by name alone or asked how to start, show the [quick-start manual](references/quick-start.md) with the plot choices, a ready-to-copy request, and the size and typography defaults. If the user already supplies a full figure request, proceed with that request. Introduce the options briefly when they help resolve a missing choice.

1. Identify the figure type and the source file. Use the exact Excel sheet and range supplied by the user. When a workbook layout is unfamiliar, inspect the headers and measurements, then use the matching source layout from the guide. Ask for any uncertain sheet, range, or axis assignment before rendering. Resolve ambiguity about the X or Y variable, displayed title, units, or scale as soon as it appears. Use the user's exact wording and units, including instructions to leave an axis title blank. Confirm any unresolved statistical design before running tests.
2. Write a JSON recipe with named sources, figure layers, and any explicitly requested tests. Use supplied means and SD for bars. Use `mean_sd` aggregation when the request calls for summaries from raw replicates. For confirmed single observations, set `single_observation`. Use exact group or series matches to join raw replicates to summary bars. Read raw observations for tests and confirm what counts as an independent sample or how pairs are matched.
3. Run `python3 <skill>/scripts/render_figure.py plot RECIPE --output FIGURE.svg`. Install requirements in the project's selected environment when needed. Preserve the source workbook and return the SVG, resolved settings, and the Excel results workbook when statistics were requested. Inspect omitted or undefined tests and mention their reasons.
4. Regenerate with saved settings and `--data`. Apply `--match-width` or `--match-height` to reuse either artboard dimension. Keep the resolved style unless asked to apply the latest preset.
5. For custom styles, use the user's top-level figure work folder, or the current working directory when none is specified. Look up reference filenames under `figure-references/` and save and select personal or paper presets under the sibling `figure-styles/`. Honor explicit reference paths and libraries, including the library recorded in saved settings. Set `style.library` to the chosen directory in new recipes with named styles, relative to the recipe or as an absolute path. Pass the same directory via `--style-library` when saving presets.
6. To create a style from a reference image, inspect the image and write JSON overrides for visible choices such as palette, frame, grid, font weight, and legend. Use the supported keys in `scripts/figure_style.py`. Keep defaults for unverified physical sizes and font details unless the user supplies them or asks for estimates. Keep the styling reusable by taking data, labels, units, scales, and axis ranges from the current figure request. Save the overrides with `save-style` and a named personal or paper preset.
7. To reuse Illustrator edits, compare the edited and original SVG with `learn`. Use the exact same objects when their IDs survive export. Review ambiguous or one-off edits before promoting them to a shared preset. Use the reference-image workflow when object IDs are unavailable.

Before delivery, inspect the SVG artboard size and visible labels. Spot-check mapped data values, editable text, individual SVG marks, and the sources and sample counts recorded for statistical results.
