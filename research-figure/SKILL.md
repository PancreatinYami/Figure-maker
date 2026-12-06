---
name: research-figure
description: Create or regenerate research article plots from specified CSV columns or Excel sheet ranges as Illustrator-editable SVG, optionally export statistical tests to Excel, and save reusable figure and style settings.
---

# Research Figure

Use [the command guide](references/commands.md) for the required inputs by plot type, recipe fields, examples, and methods for Excel statistics. Use the bundled Python renderer so repeated requests keep the same measured style and SVG object structure.

1. Identify the figure type and the source file. For Excel, ask for the sheet and exact cell rectangle for each plot or statistics table. Inspect the named rectangle and map requested columns by header or physical column. Resolve any ambiguity about the X or Y variable, displayed axis title, units, scale, or series-to-axis assignment as soon as it appears. Ask one focused question covering the affected axes and wait for the answer before rendering. Use the user's exact wording and units, including instructions to leave an axis title blank. Confirm any unresolved statistical design before running the tests.
2. Write a JSON recipe with named sources, figure layers, and any explicitly requested tests. Use supplied means and SD for bars. For confirmed single observations, set `single_observation` and omit the error column. Read raw observations for tests and confirm what counts as an independent sample or how pairs are matched.
3. Run `python3 <skill>/scripts/render_figure.py plot RECIPE --output FIGURE.svg`. Install requirements in the project's selected environment when needed. Preserve the source workbook and return the SVG, resolved settings, and the Excel results workbook when statistics were requested. Inspect omitted or undefined tests and mention their reasons.
4. Regenerate with saved settings and `--data`. Apply `--match-width` or `--match-height` to reuse either artboard dimension. Keep the resolved style unless asked to apply the latest preset.
5. To reuse edits, compare the edited and original SVG with `learn`. Use the exact same objects when their IDs survive export. Review ambiguous or one-off edits with the user before promoting them to a shared preset. For a screenshot or an export with changed IDs, use its appearance as a reference and confirm settings whose exact values are unclear.

Before delivery, inspect the SVG artboard size and visible labels. Spot-check mapped data values, editable text, individual SVG marks, and the sources and sample counts recorded for statistical results.
