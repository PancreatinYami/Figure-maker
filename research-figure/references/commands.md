# Research figure command guide

## Quick start

Type `$research-figure` in this project. Give the file, Excel sheet and range, plot type, and the columns for X, Y, and legend groups.

> `$research-figure` `data.xlsx`의 `Summary!A1:G7`로 막대+점을 그려줘. X는 `Dose` 열, 범례는 `Treatment` 열을 써줘. Y는 `Average ± SD`, 점은 `Rep1`–`Rep3`이고, 축 제목은 `Dose (µM)`와 `Response (a.u.)`야. 크기는 120×80 mm, 글꼴은 Arial Bold로 해줘.

- **그래프** 산점도, 선, 막대, 박스, 바이올린, 히트맵, 막대+점, 선+막대
- **크기** 85×65, 120×80, 180×100 mm 또는 가로·세로 직접 지정. 기본은 120×80 mm
- **글꼴·굵기** 기본 Arial Regular. 축 제목 9 pt, 눈금·범례 8 pt. 글자 굵기와 축·데이터 선 두께는 각각 지정 가능. 축과 데이터 선 기본 1.25 pt
- **색상** 범주형 계열 기본은 [ggsci NPG NRC 10색](https://nanx.me/ggsci/reference/pal_npg.html). 히트맵은 값에 따라 연속 색상 사용

## What to specify in a request

Give the file and plot type. For Excel, provide **sheet and cell range**, including the header row. If the range has no header, say so. Give actual column names or Excel column letters.

Give the displayed X and Y titles and units when they differ from the file headers or their meaning could be unclear. For multiple Y axes, state which series uses each axis. If the data mapping, title, unit, or scale is ambiguous, the skill will ask for clarification before drawing. To intentionally leave an axis title blank, say so in the request.

| Plot | Required information |
|---|---|
| Scatter, line | X and Y columns. Provide the Y column and label for each additional series. |
| Bar | X groups and average/SD columns, or raw measurements with a request to compute mean and sample SD. For a known singlicate, say that each bar is one observation. |
| Bar + scatter | Bar inputs and the replicate columns or raw replicate range. Each bar and its replicates use the same X group. |
| Line + bar | Shared X, line Y, bar average and SD. Specify axis assignments when units differ. |
| Box, violin | X groups and individual Y measurements, one value per row. |
| Heatmap | Row labels, column labels, and values. Supply a matrix or long table. |

Useful optional inputs include axis limits and tick steps, category order, a named style, a figure size, and what to copy from a previous figure.

> `Sheet1!R15:T21`로 그룹 막대를 그려줘. R열을 X로, `Trp`와 `Product`를 각 막대로 써줘. 각 그룹은 singlicate야. 축 제목은 생략하고 이전 그림과 가로폭을 맞춰줘.

> `Measurements!A1:G4`에서 `Group`별로 `Average`와 `STDEV`를 그리고 `Rep1`–`Rep4`를 막대 옆에 표시해줘. X축 제목은 `Treatment`, Y축 제목은 `Response (a.u.)`로 해줘. `Measurements!A7:B19`의 원자료로 지정한 세 그룹의 일원 ANOVA도 해줘.

## Recipe and render

Write a JSON file with source paths relative to that recipe. Use `@R` for a physical Excel column. A header may be blank if its column is selected by letter.

```json
{
  "sources": {
    "plot": {"file": "measurements.xlsx", "sheet": "Sheet1", "range": "R15:T21"}
  },
  "figure": {
    "size": "standard",
    "x": {"column": "@R", "scale": "category", "rotation": 30},
    "layers": [
      {"kind": "bar", "y": "Trp", "label": "Trp", "single_observation": true},
      {"kind": "bar", "y": "Product", "label": "Product", "single_observation": true}
    ]
  }
}
```

```sh
python3 research-figure/scripts/render_figure.py plot input.json --output figure.svg
python3 research-figure/scripts/render_figure.py plot figure.settings.json --data new.xlsx --output next.svg
python3 research-figure/scripts/render_figure.py plot input.json --match-width previous.settings.json --output aligned.svg
```

`--data new.xlsx` replaces the workbook for every rectangle that used the default source's original file. Use `--data raw=other.xlsx` to replace a single named source.

For a CSV source, use `{"file":"data.csv"}`. Set `"header":false` for a headerless table and refer to Excel columns by `@<letter>` or CSV columns by `"1"`, `"2"`, and so forth. Excel formula cells use the value saved in the workbook. If that value is missing, provide a saved calculation or paste the values into the specified cells.

### Excel layouts

| Layout | Map it in the recipe |
|---|---|
| One row per category with multiple series in columns | Select one range and map each series to its own mean, SD, and replicate columns. |
| One row per raw measurement with a series column | Give each series a source alias for the same range and set `where` to its exact label. |
| Summary and raw readings in separate sheets or blocks | Define a source for each range. Join raw points to summary bars by X using `replicate_data`. |
| Merged or stacked headers with repeated names | Start the range on the last header row. Use physical column letters such as `@E` to disambiguate repeated headers. |
| Categories in columns and measurements in rows | Set `"transpose":true` on the selected range, then map the transposed column headers by name. |

For a tidy raw table, a source can use `"where":{"Treatment":"Control"}`. A layer such as `{"kind":"bar","source":"control","y":"Response","aggregation":"mean_sd"}` uses the sample SD and shows the raw points. Each bar needs at least two observations for this mode. Set `"show_points":false` for bars and error bars alone. For supplied means and SD with a separate raw table, use `"replicate_data":{"source":"control-raw","x":"Dose","y":"Response"}` on the bar layer. The raw and summary ranges must contain the same X groups for that series.

- **Layers** use `kind`, `y`, and optionally `label`, `source`, `x`, `axis`, `color`, `marker`, and `linestyle`. A bar takes `error` for the SD column and `replicates` for replicate columns in the same rows. The X tick centers the bar or the group of bar positions. Replicate dots default to 4 pt in diameter and sit 1 pt from the right edge, spreading rightward as needed. Set `bar_replicate_diameter_pt` and `bar_replicate_gap_pt` in style overrides to adjust them. A box accepts `whisker_iqr`; a violin and a line accept `show_points`.
- **Bar spacing** defaults to 82% group width and 6% of the series slot as the base gap. Set `bar_group_width` and `bar_slot_gap` in style overrides to adjust either. Bars with individual measurements reserve additional space for the points.
- **Editable bars** are individual SVG paths with geometry trimmed at the plot boundaries. Select a bar directly in Illustrator to change its shape, fill, or stroke.
- **Axes** use `figure.x` and an ordered `figure.y_axes` list. Use `label` for the confirmed title and unit on each axis. Give each Y axis an `id`. The first is left. Up to three additional axes are right, moving outward in list order. Use `scale`, `limits`, `ticks`, `step`, or `cross_at` as needed. Category X uses input order unless `order` is given. Numeric X and dates retain their actual spacing.
- **Heatmap** uses one layer. For a matrix specify `rows` and `columns`. For a long table specify `x`, `y`, and `value`. Optional settings include `cmap`, `center`, `color_limits`, `annotations` and `color_label`.
- **Figure size** is `compact` (85 × 65 mm), `standard` (120 × 80 mm), `wide` (180 × 100 mm), or `[width_mm,height_mm]`. Use `--match-width` and `--match-height` independently. Titles, ticks, and marks keep their point sizes.
- **Style** sets `preset`, optional `personal` and `paper` names, and per-figure `overrides`. Built-in visual presets include `grouped-open`, `bar-reference`, `dual-y-replicates`, `fold-change-box`, `comparison-scatter`, `log-value-scatter`, and `diverging-heatmap`. The recipe stores the resolved style for repeatability.

## Statistical tests and the companion Excel file

Give the test, the exact source rectangle containing **raw observations**, and the columns and groups or pairs to compare. Use a separate named source when the plot reads a different rectangle. For independent comparisons, each observation must represent the experimental unit for the requested test. For paired comparisons, give the pair ID column. Confirm the design with the user when it is unclear.

Add an `analysis` array to the recipe. Each entry can give a result `name`, named `source`, and optionally a `family` for Holm adjustment across related tests.

| Method | Fields |
|---|---|
| `welch_t` | `group`, `value`, `groups` with two independent groups |
| `student_t` | Same fields, for an independent equal-variance t-test |
| `paired_t` | Same fields and `pair` for matching IDs |
| `anova` | `group`, `value`, `groups` with at least three independent groups. Use for one-way, equal-variance omnibus ANOVA |
| `pearson`, `spearman` | `x` and `y`, with one matched pair of values per row |

The default hypothesis is two-sided for t-tests and correlations. Specify `alternative` to use a directional test. Use `missing:"omit"` when you want incomplete observations explicitly omitted. For multiple planned comparisons specify a common `family`; the workbook includes both raw and Holm-adjusted p-values. A request with too few observations, a constant correlation column, or an undefined statistic is recorded with a reason and blank statistic and p-value cells. Spearman uses an exact pairings permutation test up to eight pairs, 9,999 seeded permutations through 500 pairs, and the asymptotic p-value above that size.

```json
{
  "method": "welch_t",
  "name": "Control vs treatment",
  "source": "raw",
  "group": "Group",
  "value": "Value",
  "groups": ["Control", "Treatment"],
  "family": "planned treatment comparisons"
}
```

A recipe with tests writes `figure.stats.xlsx` alongside the SVG. Its sheets contain the requested tests and sample counts, group descriptives, and selected source regions. `--stats-output` sets the destination. Sample counts and test status should be checked before reporting results in an article.

## Store and select reusable styles

Keep named presets under `<library>/personal/<name>.json` or `<library>/paper/<name>.json`. The bundled `styles/` location is the default. Set `style.library` to use a shared library or a library belonging to a particular project.

```json
{
  "style": {
    "library": "../shared-figure-styles",
    "personal": "lab",
    "paper": "paper-2026"
  }
}
```

An absolute library path works from any recipe location. Relative paths in a recipe are resolved from that recipe's folder and carried into the saved figure settings. The CLI accepts `--style-library DIRECTORY` to select a different library relative to the shell's working directory or by absolute path. Styles apply in this order: built-in preset, personal preset, paper preset, and per-figure overrides. Use `--refresh-style` to reload named styles when replaying a saved figure. Passing `--style-library` also reloads the named styles.

## Save a style from a reference image

Give the reference image, the preset name and scope, and the destination library if you want to choose its location. For example, “이 이미지 스타일을 논문용 `paper-2026`으로 만들어서 `~/Documents/figure-styles`에 저장해줘.”

The skill inspects the image and writes the appearance settings it can read, such as the palette, frame, legend position, and whether grid lines are visible. It uses confirmed measurements or user-provided values for physical dimensions and keeps the figure defaults for uncertain values. The same preset can then be applied to any suitable dataset. Data mapping and the wording and units of axis labels come from each new plotting request.

The generated file may contain overrides like these:

```json
{
  "frame": "open",
  "grid": false,
  "palette": ["#1e477a", "#5d4677"],
  "legend_location": "below"
}
```

```sh
python3 research-figure/scripts/render_figure.py save-style overrides.json --scope paper --name paper-2026 --style-library ~/Documents/figure-styles
```

## Save repeatable Illustrator edits as a style

Export the edited artboard to SVG with editable text, choose **Object IDs → Layer Names**, and preserve the original artboard dimensions. Compare both files to see which changes can become reusable settings.

```sh
python3 research-figure/scripts/render_figure.py learn original.svg edited.svg
python3 research-figure/scripts/render_figure.py learn original.svg edited.svg --apply --scope paper --name paper-2026 --style-library ~/Documents/figure-styles
```

Apply a saved preset with `"style":{"paper":"paper-2026"}`, or use `personal` for an author-specific preset. The comparison reads matched object styles including color, stroke width, and font settings. When a change affects only some matched objects, review the intended scope and enter the rule in that preset or the figure recipe. Use the same style files to capture visual reference rules that need a manual mapping, such as marker shape, legend placement, or frame visibility.
