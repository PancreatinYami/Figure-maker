---
name: research-figure
description: Create or regenerate research article plots from CSV or Excel as Illustrator-editable SVG, optionally export statistical tests to Excel, and build reusable figure styles from reference images or SVG edits.
---

# Research Figure

Use [the command guide](references/commands.md) for the required inputs by plot type, recipe fields, examples, and methods for Excel statistics. Use the bundled Python renderer so repeated requests keep the same measured style and SVG object structure.

When invoked by name alone or asked how to start, use the [quick-start manual](references/quick-start.md) to show the plot choices, a ready-to-copy request, and the size and typography defaults. At the start of the first use in a conversation, briefly mention the optional mean and sample SD for bars, Student/Welch/paired t-tests, one-way ANOVA with Tukey or Dunnett, and Pearson/Spearman correlations. Tell the user that requested results are added to a new worksheet in a copy of their Excel workbook. If the user already supplies a full figure request, include this note in the first response and proceed with the request.

1. Identify the figure type and the source file. Use the exact Excel sheet and range supplied by the user. When a workbook layout is unfamiliar, inspect the headers and measurements, then use the matching source layout from the guide. Ask for any uncertain sheet, range, or axis assignment before rendering. Resolve ambiguity about the X or Y variable, displayed title, units, or scale as soon as it appears. Use the user's exact wording and units, including instructions to leave an axis title blank. Confirm any unresolved statistical design before running tests.
2. Write a JSON recipe with named sources, figure layers, and any explicitly requested tests. Use supplied means and SD for bars. Use `mean_sd` aggregation when the request calls for summaries from raw replicates. For confirmed single observations, set `single_observation`. Use exact group or series matches to join raw replicates to summary bars. Read raw observations for tests and confirm what counts as an independent sample or how pairs are matched.
3. Run `python3 <skill>/scripts/render_figure.py plot RECIPE --output figures/FIGURE.svg` from the top-level figure work folder. Reuse that project's `figures/` for subsequent plots and honor an explicitly requested destination. The renderer creates the sibling `figure-settings/` for resolved settings. Install requirements in the project's selected environment when needed. When statistics are requested, return the Excel copy with an added results worksheet, or the results workbook for CSV-only inputs, alongside the SVG and resolved settings. If the request uses multiple Excel workbooks, confirm which workbook to copy and specify its recipe source with `--stats-workbook SOURCE`. Inspect omitted or undefined tests and mention their reasons.
4. Regenerate with saved settings and `--data`. Apply `--match-width` or `--match-height` to reuse either artboard dimension. Keep the resolved style unless asked to apply the latest preset.
5. For custom styles, use the user's top-level figure work folder, or the current working directory when none is specified. Look up reference filenames under `figure-references/` and save and select personal or paper presets under `figure-styles/` at that same level. Honor explicit reference paths and libraries, including a shared library in a higher-level folder or a library recorded in saved settings. Set `style.library` to the chosen directory in new recipes with named styles, relative to the recipe or as an absolute path. Pass the same directory via `--style-library` when saving presets.
6. To create a style from a reference image, inspect the image and write JSON overrides for visible choices such as palette, frame, grid, font weight, and legend. Use the supported keys in `scripts/figure_style.py`. Keep defaults for unverified physical sizes and font details unless the user supplies them or asks for estimates. Keep the styling reusable by taking data, labels, units, scales, and axis ranges from the current figure request. Save the overrides with `save-style` and a named personal or paper preset.
7. To reuse Illustrator edits, compare the edited and original SVG with `learn`. Use the exact same objects when their IDs survive export. Review ambiguous or one-off edits before promoting them to a shared preset. Use the reference-image workflow when object IDs are unavailable.

### Axis limits and paired bar figures

Honor the requested axis limits and scale. For a linear value axis with bars and automatic limits, put 0 at the lower end when the plotted values are all nonnegative and at the upper end when they are all nonpositive. A series of all zeros starts at 0. Include error-bar endpoints, replicates, and other data on the same axis when determining the range. Mixed signs put 0 inside the range. Use data-driven limits for axes without a zero-baseline series, such as scatter and box plots.

Keep a bar replicate at exactly 0 centered on the baseline and fully visible when 0 is an axis endpoint. For paired bar figures with and without dots, use the same recipe, size, and style. Keep the replicate mapping in both variants and set `show_points: false` on the bar layers of the plain variant so both use the same axis limits and bar geometry.

Keep bars within each X group close together. In dense grouped bar figures with dots, check the actual space between neighboring bars at the requested figure size. Keep enough room for the marker, its stroke and its clearance from the bar. Increase the group width within the X spacing before reducing the bar widths to make room for dots.

### Choosing a style

Use the built-in defaults for a new figure with no style request. The default bar frame is a closed box. Use a previous figure, SVG, settings file, or preset as a style source only when the user specifies the reference or asks to regenerate from saved settings. Treat matching Excel filenames, sheets, and cell ranges in the project or its parent folders as data context. If the requested reference is ambiguous, confirm it before applying it. If the user asks to match only a dimension, copy that dimension alone.

Use one color per legend label. For related plots requested together, share a single `series_colors` mapping so a series keeps its color when the legend order or subset changes. The default palette uses the ten NPG colors followed by purple `#88359A`.

For independent two-group t-tests, assume within-group normality. Choose Student's pooled test when equal population variances are justified and Welch's when group variances may differ. For classical one-way ANOVA with independent observations, within-group normality, and equal variances, run the requested `post_hoc` method. Use Tukey for all group pairs or Dunnett for treatment-versus-control comparisons. Confirm the control group when it is unclear.

Before delivery, inspect the SVG artboard size and visible labels. Spot-check mapped data values, editable text, individual SVG marks, and the sources and sample counts recorded for statistical results.
