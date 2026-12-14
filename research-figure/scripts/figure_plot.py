"""Publication figure composition with point-based styling and vector export."""

import math
from statistics import mean, stdev
from dataclasses import dataclass
from typing import Optional

import matplotlib as mpl
import matplotlib.dates as mdates
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import Normalize, TwoSlopeNorm, to_rgb
from matplotlib.container import BarContainer
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle
from matplotlib.patches import Patch, Rectangle

from figure_svg import rewrite_svg


KINDS = {"scatter", "line", "bar", "box", "violin", "heatmap"}
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "<")
LINESTYLES = ("-", "--", "-.", ":")


@dataclass
class Swarm:
    axis: Axes
    position: float
    left: float
    right: float
    values: list
    marker: str
    gid: str
    bar_clearance_pt: Optional[float] = None
    visible: bool = True

    def has_zero_on_boundary(self):
        return (self.bar_clearance_pt is not None and 0 in self.values
                and 0 in self.axis.get_ylim())


def unique(items):
    return list(dict.fromkeys(items))


def set_gid(artists, prefix):
    for index, artist in enumerate(artists):
        artist.set_gid(f"{prefix}-{index}")


def open_or_closed(style):
    return {"left", "bottom", "top", "right"} if style["frame"] == "closed" else {"left", "bottom"}


def apply_scale(ax, direction, config):
    scale = config.get("scale", "linear")
    set_scale = ax.set_xscale if direction == "x" else ax.set_yscale
    axis = ax.xaxis if direction == "x" else ax.yaxis
    if scale == "log":
        set_scale("log", base=config.get("base", 10))
    elif scale == "date" and direction == "x":
        axis.set_major_locator(mdates.AutoDateLocator())
        axis.set_major_formatter(mdates.DateFormatter(config.get("format", "%Y-%m-%d")))
    elif scale not in ({"linear", "category"} if direction == "x" else {"linear"}):
        raise ValueError(f"Unsupported {direction.upper()} scale {scale!r}")
    if "ticks" in config:
        axis.set_major_locator(mticker.FixedLocator(config["ticks"]))
    elif "step" in config:
        if scale != "linear":
            raise ValueError(f"{direction.upper()} step requires a linear axis")
        axis.set_major_locator(mticker.MultipleLocator(config["step"]))
    if "limits" in config:
        limits = config["limits"]
        if scale == "log" and min(limits) <= 0:
            raise ValueError("A log axis requires positive limits")
        (ax.set_xlim if direction == "x" else ax.set_ylim)(limits)
    if config.get("format") and scale not in {"date", "category"}:
        axis.set_major_formatter(mticker.StrMethodFormatter(config["format"]))


def decorate(ax, style, sides, index):
    for name, spine in ax.spines.items():
        spine.set_visible(name in sides)
        spine.set_linewidth(style["frame_pt"])
        spine.set_edgecolor(style["axis_color"])
        spine.set_gid(f"rf-frame-{index}-{name}")
    ax.tick_params(which="major", direction="out", length=style["tick_length_pt"],
                   width=style["tick_pt"], colors=style["axis_color"],
                   labelsize=style["tick_font_pt"], pad=style["label_pad_pt"])
    if style["minor_ticks"]:
        ax.minorticks_on()
        ax.tick_params(which="minor", direction="out", length=style["minor_tick_length_pt"],
                       width=style["tick_pt"], colors=style["axis_color"])
    for axis in (ax.xaxis, ax.yaxis):
        axis.label.set_gid(f"rf-axislabel-{index}-{axis.axis_name}")
        axis.label.set_fontsize(style["axis_font_pt"])
        axis.label.set_color(style["axis_color"])
        axis.labelpad = style["label_pad_pt"]


def fit_layout(fig, axes, style, below=None, marker_pad_pt=0):
    """Allocate margins in physical units using the measured glyph boundaries."""
    width, height = fig.get_size_inches() * fig.dpi
    pad = max(style["canvas_pad_pt"], marker_pad_pt) * fig.dpi / 72
    gap = style["axis_gap_pt"] * fig.dpi / 72
    offsets = [0] * (len(axes) - 1)
    box = [0.13, 0.15, 0.72, 0.76]
    for _ in range(12):
        for ax in axes:
            ax.set_position(box)
        for ax, offset in zip(axes[1:], offsets):
            ax.spines["right"].set_position(("outward", offset * 72 / fig.dpi))
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        updated = []
        for ax in axes[1:]:
            extent = ax.yaxis.get_tightbbox(renderer)
            used = max(0, extent.x1 - ax.bbox.x1) if extent else 0
            updated.append(used + gap)
        target_offsets = [0, *updated][:len(offsets)]
        bounds = [ax.get_tightbbox(renderer) for ax in axes]
        left = max(0, axes[0].bbox.x0 - min(b.x0 for b in bounds)) + pad
        right = max(0, max(b.x1 for b in bounds) - axes[0].bbox.x1) + pad
        bottom = max(0, axes[0].bbox.y0 - min(b.y0 for b in bounds)) + pad
        top = max(0, max(b.y1 for b in bounds) - axes[0].bbox.y1) + pad
        if below is not None:
            bottom += below.get_window_extent(renderer).height + gap
        target_box = [left / width, bottom / height, (width - left - right) / width,
                      (height - bottom - top) / height]
        if min(target_box[2:]) < 0.18:
            raise ValueError("The labels and axes need more space. Specify a larger figure size or shorten the labels.")
        if np.allclose(box, target_box, atol=0.002) and np.allclose(offsets, target_offsets, atol=0.45):
            return
        box, offsets = target_box, target_offsets
    raise ValueError("Plot margins did not converge at this size; specify a wider or taller artboard")


def swarm_positions(swarm, diameter):
    ax, x, values = swarm.axis, swarm.position, swarm.values
    transform = ax.transData
    px = transform.transform([(swarm.left, values[0]), (swarm.right, values[0]), (x, values[0])])[:, 0]
    low, high = sorted(px[:2])
    pixels_per_pt = ax.figure.dpi / 72
    span = diameter * pixels_per_pt
    center = px[2]
    if swarm.bar_clearance_pt is not None:
        # The first column sits against the bar. Ties can spread to the right.
        low += (swarm.bar_clearance_pt * pixels_per_pt) + span / 2
        high = max(low, high - span / 2)
        center = low
    else:
        low, high = min(low + span / 2, center), max(high - span / 2, center)
    offsets = [0]
    for step in range(1, math.ceil((high - low) / span * 2) + 1):
        offsets.extend((step * span / 2, -step * span / 2))
    candidates = unique(float(np.clip(center + offset, low, high)) for offset in offsets)
    placed, locations = [], [0] * len(values)
    for index in sorted(range(len(values)), key=lambda i: values[i]):
        y = transform.transform((x, values[index]))[1]
        placed = [(old_x, old_y) for old_x, old_y in placed if y - old_y < span]
        distances = [min((math.hypot(candidate - old_x, y - old_y) for old_x, old_y in placed),
                         default=math.inf) for candidate in candidates]
        choice = next((candidate for candidate, distance in zip(candidates, distances) if distance >= span - 0.01),
                      candidates[int(np.argmax(distances))])
        placed.append((choice, y))
        locations[index] = transform.inverted().transform((choice, y))[0]
    return locations


def point_artist(ax, x, y, marker, diameter, fill, edge, edge_width, gid, order=5, *, clip_on=True):
    return ax.scatter(x, y, s=diameter ** 2, marker=marker, facecolor=fill, edgecolor=edge,
                      linewidth=edge_width, gid=gid, zorder=order, clip_on=clip_on)


def baseline_marker_pad(swarms, style):
    pad = 0
    for shape in unique(swarm.marker for swarm in swarms if swarm.has_zero_on_boundary()):
        marker = MarkerStyle(mpl.rcParams["scatter.marker"] if shape is None else shape)
        path = marker.get_path()
        if not len(path.vertices):
            continue
        bounds = path.get_extents(marker.get_transform())
        radius = max(abs(bound) for bound in bounds.extents) * style["bar_replicate_diameter_pt"]
        # Allow for the marker stroke as well as its path.
        pad = max(pad, radius + style["point_edge_pt"] / 2)
    return pad


def plot_swarm(swarm, style):
    if not swarm.visible:
        return
    diameter_key = "bar_replicate_diameter_pt" if swarm.bar_clearance_pt is not None else "replicate_diameter_pt"
    diameter = style[diameter_key]
    appearance = (swarm.marker, diameter, style["replicate_fill"], style["point_edge_color"], style["point_edge_pt"])
    xs = swarm_positions(swarm, diameter + style["point_edge_pt"])
    regular, baseline = [], []
    if swarm.has_zero_on_boundary():
        left, right = sorted(swarm.axis.get_xlim())
        for x, y in zip(xs, swarm.values):
            points = baseline if y == 0 and left <= x <= right else regular
            points.append((x, y))
    else:
        regular = list(zip(xs, swarm.values))
    if regular:
        point_artist(swarm.axis, *zip(*regular), *appearance, swarm.gid)
    if baseline:
        point_artist(swarm.axis, *zip(*baseline), *appearance, f"{swarm.gid}-baseline", clip_on=False)


def axis_values(table, column, scale):
    if scale == "category":
        return table.labels(column)
    if scale == "date":
        return [float(mdates.date2num(np.datetime64(value))) for value in table.column(column)]
    return table.numbers(column)


def check_log(ax, values):
    if ax.get_yscale() == "log" and any(value is not None and value <= 0 for value in values):
        raise ValueError("The selected Y data contain nonpositive values for a log axis")


def layer_name(layer, index):
    return layer.get("label", f"Series {index + 1}")


def style_for_layers(layers, style):
    labels = [layer_name(layer, index) for index, layer in enumerate(layers)]
    palette = style["palette"]
    if not palette:
        raise ValueError("A figure palette needs at least one color")
    colors = {label: palette[index % len(palette)] for index, label in enumerate(unique(labels))}
    colors.update(style["series_colors"])

    explicit = {}
    for layer, label in zip(layers, labels):
        color = layer.get("color")
        if color is not None:
            previous = explicit.setdefault(label, color)
            if mpl.colors.to_rgba(previous) != mpl.colors.to_rgba(color):
                raise ValueError(f"Conflicting colors for legend label {label!r}")
    colors.update(explicit)

    result = []
    seen = set()
    for index, (layer, label) in enumerate(zip(layers, labels)):
        marker = layer.get("marker", style["series_markers"].get(label, MARKERS[index % len(MARKERS)]))
        line = layer.get("linestyle", style["series_linestyles"].get(label, LINESTYLES[index % len(LINESTYLES)]))
        gid = label.encode("utf-8").hex() or "none"
        if label in seen:
            gid = f"{gid}-layer-{index + 1}"
        seen.add(label)
        result.append((label, colors[label], marker, line, gid))
    return result


def bar_has_replicates(layer):
    return bool(layer.get("replicates") or layer.get("replicate_data")
                or layer.get("aggregation") == "mean_sd")


def samples_by_x(x, values):
    groups = {}
    for position, value in zip(x, values):
        bucket = groups.setdefault(position, [])
        if value is not None:
            bucket.append(value)
    return groups


def bar_measurements(layer, table, x, separate_points):
    if "aggregation" in layer:
        if layer["aggregation"] != "mean_sd" or any(key in layer for key in
                ("error", "single_observation", "replicates", "replicate_data")):
            raise ValueError("mean_sd aggregation expects only one raw Y column and no summary or replicate columns")
        groups = samples_by_x(x, table.numbers(layer["y"], allow_missing=layer.get("missing") == "omit"))
        if any(len(values) < 2 for values in groups.values()):
            raise ValueError("Mean and sample SD require at least two measurements for every bar")
        samples = list(groups.values())
        return list(groups), [mean(v) for v in samples], [stdev(v) for v in samples], samples

    if len(x) != len(set(x)):
        raise ValueError("Each bar series needs one summary row per X value")
    if "error" not in layer and not layer.get("single_observation"):
        raise ValueError("Specify the SD column, request mean_sd aggregation, or confirm a singlicate")
    if separate_points is not None:
        if "replicates" in layer or set(separate_points) != set(x):
            raise ValueError("Use a single replicate source with the same X groups as the bar summary")
        points = [separate_points[position] for position in x]
    elif layer.get("replicates"):
        columns = [table.numbers(column, allow_missing=True) for column in layer["replicates"]]
        points = [[value for value in row if value is not None] for row in zip(*columns)]
    else:
        points = None
    errors = table.numbers(layer["error"]) if "error" in layer else None
    return x, table.numbers(layer["y"]), errors, points


def plot_bar(ax, layer, table, x, style, color, marker, gid, slot, swarms, separate_points=None):
    x, y, errors, points = bar_measurements(layer, table, x, separate_points)
    if ax.get_yscale() != "linear":
        raise ValueError("Bars use a linear Y axis with a zero baseline")
    offset, bar_width, lane_end = slot
    direction = -1 if ax.xaxis_inverted() else 1
    bar_x = np.asarray(x) + offset
    bars = ax.bar(bar_x, y, width=bar_width, color=color, edgecolor=style["bar_edge_color"],
                  linewidth=style["bar_edge_pt"], zorder=2)
    set_gid(bars, f"rf-bar-{gid}")
    if errors is not None:
        if any(value < 0 for value in errors):
            raise ValueError("SD cannot be negative")
        _, caps, lines = ax.errorbar(bar_x, y, yerr=errors, fmt="none", ecolor=style["axis_color"],
                                     elinewidth=style["error_pt"], capsize=style["error_cap_pt"] / 2,
                                     capthick=style["error_pt"], zorder=4)
        set_gid([*caps, *lines], f"rf-error-{gid}")
    if points is not None:
        for position, values in zip(bar_x, points):
            if values:
                start = position + direction * bar_width / 2
                end = position + direction * lane_end
                clearance = style["bar_edge_pt"] / 2 + style["bar_replicate_gap_pt"]
                swarms.append(Swarm(ax, start, start, end, values, marker,
                                    f"rf-replicate-{gid}-{len(swarms)}", clearance,
                                    visible=layer.get("show_points", True)))
                ax.update_datalim([(position, value) for value in values])
        ax.autoscale_view()
    return Patch(facecolor=color, edgecolor=style["bar_edge_color"], linewidth=style["bar_edge_pt"])


def plot_distribution(ax, layer, table, x, style, color, marker, gid, swarms):
    groups = {}
    for position, value in zip(x, table.numbers(layer["y"], allow_missing=layer.get("missing") == "omit")):
        if value is not None:
            groups.setdefault(position, []).append(value)
    if not groups:
        raise ValueError("A distribution plot needs at least one observation")
    width = layer.get("width", 0.64)
    for index, (position, values) in enumerate(groups.items()):
        check_log(ax, values)
        key = f"{gid}-{index}"
        if layer["kind"] == "box":
            factor = layer.get("whisker_iqr", style["whisker_iqr"])
            if not math.isfinite(factor) or factor < 0:
                raise ValueError("whisker_iqr must be a finite nonnegative number")
            result = ax.boxplot([values], positions=[position], widths=width, whis=factor, patch_artist=True,
                                manage_ticks=False, showfliers=False,
                                boxprops={"facecolor": color, "linewidth": style["box_edge_pt"]},
                                whiskerprops={"linewidth": style["box_edge_pt"]},
                                capprops={"linewidth": style["box_edge_pt"]},
                                medianprops={"color": "white", "linewidth": style["line_pt"]})
            for role, artists in result.items():
                svg_role = "box" if role == "boxes" else role
                set_gid(artists, f"rf-{svg_role}-{key}")
            lo, hi = np.quantile(values, [0.25, 0.75])
            span = (hi - lo) * factor
            normal = [value for value in values if lo - span <= value <= hi + span]
            outliers = [value for value in values if value < lo - span or value > hi + span]
            for shape, observations in ((marker, normal), (style["outlier_marker"], outliers)):
                if observations:
                    swarms.append(Swarm(ax, position, position - width / 2, position + width / 2,
                                        observations, shape, f"rf-replicate-{key}-{len(swarms)}"))
            ax.update_datalim([(position, value) for value in values])
            ax.autoscale_view()
        else:
            if len(values) < 2:
                raise ValueError("A violin needs at least two observations per group")
            result = ax.violinplot([values], positions=[position], widths=width,
                                   showextrema=False, bw_method=style["violin_bandwidth"])
            for body in result["bodies"]:
                body.set_facecolor(color)
                body.set_alpha(1)
                body.set_edgecolor(style["bar_edge_color"])
                body.set_linewidth(style["box_edge_pt"])
                body.set_gid(f"rf-violin-{key}")
            q1, median, q3 = np.quantile(values, [0.25, 0.5, 0.75])
            ax.vlines(position, q1, q3, color="black", linewidth=style["line_pt"], zorder=4)
            point_artist(ax, [position], [median], "o", style["point_diameter_pt"], "white", "black",
                         style["point_edge_pt"], f"rf-median-{key}")
            if layer.get("show_points"):
                swarms.append(Swarm(ax, position, position - width / 2, position + width / 2, values, marker,
                                    f"rf-replicate-{key}"))
    return Patch(facecolor=color, edgecolor=style["bar_edge_color"])


def plot_xy(ax, layer, table, x, style, color, marker, line, gid):
    y = table.numbers(layer["y"], allow_missing=layer.get("missing") == "omit")
    check_log(ax, y)
    if ax.get_xscale() == "log" and min(x) <= 0:
        raise ValueError("The selected X data contain nonpositive values for a log axis")
    if not any(value is not None for value in y):
        raise ValueError("The selected series has no values")
    if layer["kind"] == "line":
        points = sorted(zip(x, y), key=lambda point: point[0])
        if len({point[0] for point in points}) != len(points):
            raise ValueError("Each line series needs one observation per X value")
        return ax.plot(*zip(*points), color=color, linestyle=line, linewidth=style["line_pt"],
                       marker=marker if layer.get("show_points") else None, markersize=style["point_diameter_pt"],
                       markeredgewidth=style["point_edge_pt"], zorder=6, gid=f"rf-line-{gid}")[0]
    pairs = [(a, b) for a, b in zip(x, y) if b is not None]
    return point_artist(ax, *zip(*pairs), marker, style["point_diameter_pt"], color,
                        style["point_edge_color"], style["point_edge_pt"], f"rf-point-{gid}")


def render_cartesian(fig, figure, tables, default_source, style):
    primary = fig.add_axes([.15, .15, .7, .7])
    specs = figure.get("y_axes", [{"id": "left"}])
    ids = [config["id"] for config in specs]
    if not 1 <= len(ids) <= 4 or len(set(ids)) != len(ids):
        raise ValueError("Use one primary and up to three uniquely named secondary Y axes")
    axes = [primary, *(primary.twinx() for _ in ids[1:])]
    for index, (ax, config) in enumerate(zip(axes, specs)):
        decorate(ax, style, {"right"} if index else open_or_closed(style), index)
        ax.set_ylabel(config.get("label", ""))
        apply_scale(ax, "y", config)
        ax.margins(y=style["axis_padding"])
        if index:
            ax.patch.set_visible(False)
            ax.xaxis.set_visible(False)
            ax.set_zorder(index)
        if "cross_at" in config:
            if index:
                raise ValueError("Only the primary Y axis can cross at an X coordinate")
            ax.spines["left"].set_position(("data", config["cross_at"]))
    xconfig, layers = figure["x"], figure["layers"]
    xscale = xconfig.get("scale", "linear")
    primary.set_xlabel(xconfig.get("label", ""))
    primary.margins(x=style["axis_padding"])
    apply_scale(primary, "x", xconfig)
    if "cross_at" in xconfig:
        primary.spines["bottom"].set_position(("data", xconfig["cross_at"]))
    if style["grid"]:
        primary.grid(True, color="#cccccc", linewidth=style["tick_pt"], zorder=0)

    tables_for_layers = [tables[layer.get("source", default_source)] for layer in layers]
    raw_x = [axis_values(table, layer.get("x", xconfig.get("column")), xscale)
             for table, layer in zip(tables_for_layers, layers)]
    if xscale == "category":
        categories = xconfig.get("order", unique(value for values in raw_x for value in values))
        if len(categories) != len(set(categories)) or set(categories) != set(value for xs in raw_x for value in xs):
            raise ValueError("The category order must list each input category exactly once")
        positions = {name: index for index, name in enumerate(categories)}
        primary.set_xticks(list(positions.values()), categories, rotation=xconfig.get("rotation", 0))
        primary.set_xlim(xconfig.get("limits", [-.5, len(categories) - .5]))
        raw_x = [[positions[value] for value in values] for values in raw_x]
    elif xconfig.get("rotation"):
        primary.tick_params(axis="x", labelrotation=xconfig["rotation"])
    numeric_bars = sorted({value for layer, values in zip(layers, raw_x) if layer["kind"] == "bar" for value in values})
    if numeric_bars and xscale == "log":
        raise ValueError("Bars require a linear, date, or categorical X axis")
    spacing = min(np.diff(numeric_bars), default=1)
    bar_layers = [layer for layer in layers if layer["kind"] == "bar"]
    count = len(bar_layers)
    bar_slot = spacing * style["bar_group_width"] / max(1, count)
    usable_width = bar_slot * (1 - style["bar_slot_gap"])
    bar_widths = [usable_width * (1 - style["bar_replicate_slot"]) if bar_has_replicates(layer)
                  else usable_width for layer in bar_layers]
    bar_index = 0
    swarms, handles, labels, overlay_lines = [], [], [], []
    for layer, table, x, appearance in zip(layers, tables_for_layers, raw_x, style_for_layers(layers, style)):
        ax = axes[ids.index(layer.get("axis", ids[0]))]
        kind = layer["kind"]
        label, color, marker, line, gid = appearance
        if kind == "bar":
            offset = (bar_index - (count - 1) / 2) * bar_slot
            next_index = bar_index + (-1 if ax.xaxis_inverted() else 1)
            lane_end = (bar_slot - bar_widths[next_index] / 2 if 0 <= next_index < count
                        else (bar_slot + spacing - bar_slot * count) / 2)
            separate_points = None
            if "replicate_data" in layer:
                config = layer["replicate_data"]
                raw = tables[config["source"]]
                point_x = axis_values(raw, config["x"], xscale)
                if xscale == "category":
                    if set(point_x) - positions.keys():
                        raise ValueError("Replicate data contain an X group missing from the figure")
                    point_x = [positions[value] for value in point_x]
                separate_points = samples_by_x(point_x, raw.numbers(
                    config["y"], allow_missing=config.get("missing") == "omit"))
            slot = (offset, bar_widths[bar_index], lane_end)
            handle = plot_bar(ax, layer, table, x, style, color, marker, gid, slot, swarms, separate_points)
            bar_index += 1
        elif kind in {"box", "violin"}:
            handle = plot_distribution(ax, layer, table, x, style, color, marker, gid, swarms)
        else:
            handle = plot_xy(ax, layer, table, x, style, color, marker, line, gid)
            if count and kind == "line" and ax is not axes[-1]:
                overlay_lines.append(handle)
        handles.append(handle)
        labels.append(label)
    for index, reference in enumerate(figure.get("reference_lines", [])):
        ax = axes[ids.index(reference.get("axis", ids[0]))]
        direction = reference.get("direction", "y")
        line = ax.axhline if direction == "y" else ax.axvline
        line(reference["value"], linestyle=reference.get("linestyle", "--"),
             color=reference.get("color", "#808080"), linewidth=reference.get("width_pt", style["line_pt"]),
             gid=f"rf-reference-{index}", zorder=3)
    for ax in axes:
        set_bar_limit(ax)

    legend = None
    below = style["legend_location"] == "below"
    if style["legend"] is True or style["legend"] == "auto" and len(labels) > 1:
        if below:
            legend = fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, 0),
                                ncols=min(len(labels), 4), fontsize=style["legend_font_pt"], frameon=False)
        else:
            legend = axes[-1].legend(handles, labels, loc=style["legend_location"],
                                     fontsize=style["legend_font_pt"], frameon=False)
        set_gid(legend.get_texts(), "rf-legend")
    fit_layout(fig, axes, style, legend if below else None, marker_pad_pt=baseline_marker_pad(swarms, style))
    for ax in axes:
        ax.set_autoscale_on(False)
    for swarm in swarms:
        plot_swarm(swarm, style)
    for line in overlay_lines:
        # Keep its scale and clipping while drawing it above bars on every Y axis.
        line.remove()
        axes[-1].add_line(line)
    for index, ax in enumerate(axes):
        trim_bars_to_axes(ax)
        set_gid(ax.get_xticklabels(), f"rf-ticklabel-{index}-x")
        set_gid(ax.get_yticklabels(), f"rf-ticklabel-{index}-y")


def trim_bars_to_axes(ax):
    """Export each visible bar as one editable path without an SVG clip path."""
    x_min, x_max = sorted(ax.get_xlim())
    y_min, y_max = sorted(ax.get_ylim())
    for container in ax.containers:
        if not isinstance(container, BarContainer):
            continue
        for bar in container.patches:
            bounds = bar.get_bbox()
            left, right = max(bounds.xmin, x_min), min(bounds.xmax, x_max)
            bottom, top = max(bounds.ymin, y_min), min(bounds.ymax, y_max)
            if left > right or bottom > top:
                bar.set_visible(False)
                continue
            bar.set_bounds(left, bottom, right - left, top - bottom)
            bar.set_clip_on(False)


def set_bar_limit(ax):
    if not ax.get_autoscaley_on() or not any(isinstance(c, BarContainer) for c in ax.containers):
        return
    if ax.dataLim.ymin >= 0:
        ax.set_ylim(bottom=0)
    elif ax.dataLim.ymax <= 0:
        ax.set_ylim(top=0)


def heatmap_values(table, layer):
    if "columns" in layer:
        cols = [table.headers[table.column_index(name)] or name for name in layer["columns"]]
        rows = table.labels(layer["rows"])
        values = list(zip(*(table.numbers(column, allow_missing=True) for column in layer["columns"])))
        if len(set(rows)) != len(rows) or len(set(cols)) != len(cols):
            raise ValueError("Heatmap matrix labels must be unique")
        return rows, cols, np.asarray(values, dtype=float)
    x, y = table.labels(layer["x"]), table.labels(layer["y"])
    rows, cols = unique(y), unique(x)
    cells = list(zip(y, x))
    if len(set(cells)) != len(cells):
        raise ValueError("Long heatmap data must have one value for each row/column pair")
    lookup = dict(zip(cells, table.numbers(layer["value"], allow_missing=True)))
    return rows, cols, np.asarray([[lookup.get((row, col)) for col in cols] for row in rows], dtype=float)


def render_heatmap(fig, figure, table, layer, style):
    rows, cols, values = heatmap_values(table, layer)
    valid = values[np.isfinite(values)]
    if not len(valid):
        raise ValueError("Heatmap needs at least one numeric cell")
    lo, hi = layer.get("color_limits", [min(valid), max(valid)])
    center = layer.get("center", 0 if lo < 0 < hi else None)
    if center is not None:
        norm = TwoSlopeNorm(vcenter=center, vmin=lo, vmax=hi)
        cmap = mpl.colormaps[layer.get("cmap", style["diverging_cmap"])]
    else:
        if lo == hi:
            pad = max(0.5, abs(lo) * .05)
            lo, hi = lo - pad, hi + pad
        norm = Normalize(vmin=lo, vmax=hi, clip=True)
        cmap = mpl.colormaps[layer.get("cmap", style["sequential_cmap"])]
    ax = fig.add_axes([.15, .15, .65, .72])
    color_ax = fig.add_axes([.82, .2, .025, .6])
    decorate(ax, style, open_or_closed(style), 0)
    ax.set_xlim(0, len(cols))
    ax.set_ylim(len(rows), 0)
    ax.set_xticks(np.arange(len(cols)) + .5, cols, rotation=layer.get("rotation", 0))
    ax.set_yticks(np.arange(len(rows)) + .5, rows)
    ax.set_xlabel(layer.get("x_label", ""))
    ax.set_ylabel(layer.get("y_label", ""))
    bar = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), cax=color_ax)
    bar.solids.set_rasterized(False)
    bar.outline.set_linewidth(style["frame_pt"])
    bar.ax.tick_params(labelsize=style["tick_font_pt"], width=style["tick_pt"], length=style["tick_length_pt"])
    bar.set_label(layer.get("color_label", ""), size=style["axis_font_pt"])
    for row, col in np.ndindex(values.shape):
        value = values[row, col]
        color = cmap(norm(value)) if np.isfinite(value) else style["missing_cell_color"]
        ax.add_patch(Rectangle((col, row), 1, 1, facecolor=color, edgecolor=style["axis_color"],
                               linewidth=style["heatmap_cell_edge_pt"], gid=f"rf-cell-{row}-{col}"))
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bounds = ax.get_tightbbox(renderer)
    c_bounds = color_ax.get_tightbbox(renderer)
    width, height = fig.get_size_inches() * fig.dpi
    pad = style["canvas_pad_pt"] * fig.dpi / 72
    lmargin = max(0, ax.bbox.x0 - bounds.x0) + pad
    bmargin = max(0, ax.bbox.y0 - bounds.y0) + pad
    tmargin = max(0, bounds.y1 - ax.bbox.y1, c_bounds.y1 - color_ax.bbox.y1) + pad
    color_width = 6 * fig.dpi / 72
    color_right = max(0, c_bounds.x1 - color_ax.bbox.x1) + pad
    gap = style["axis_gap_pt"] * fig.dpi / 72
    w = width - lmargin - color_width - gap - color_right
    h = height - bmargin - tmargin
    if w < width * .18 or h < height * .18:
        raise ValueError("The heatmap labels need more space; specify a larger figure size")
    ax.set_position([lmargin / width, bmargin / height, w / width, h / height])
    color_ax.set_position([(lmargin + w + gap) / width, (bmargin + h * .12) / height,
                           color_width / width, h * .76 / height])
    annotate = layer.get("annotations", style["heatmap_annotations"])
    if annotate:
        texts = []
        for row, col in np.ndindex(values.shape):
            value = values[row, col]
            if np.isfinite(value):
                rgb = to_rgb(cmap(norm(value)))
                luminance = sum(channel * weight for channel, weight in zip(rgb, (.2126, .7152, .0722)))
                text = ax.text(col + .5, row + .5, format(value, layer.get("number_format", ".3g")),
                               ha="center", va="center", color="black" if luminance > .52 else "white",
                               fontsize=style["tick_font_pt"], gid=f"rf-celltext-{row}-{col}")
                texts.append(text)
        if annotate == "auto" and any(text.get_window_extent(renderer).width + 4 > w / len(cols) or
                                      text.get_window_extent(renderer).height + 4 > h / len(rows) for text in texts):
            for text in texts:
                text.remove()
    set_gid(ax.get_xticklabels(), "rf-ticklabel-0-x")
    set_gid(ax.get_yticklabels(), "rf-ticklabel-0-y")
    set_gid(bar.ax.get_yticklabels(), "rf-ticklabel-color-y")


def render_figure(figure, tables, default_source, style, size, output):
    layers = figure["layers"]
    if not layers or any(layer["kind"] not in KINDS for layer in layers):
        raise ValueError("Specify one or more supported plot layers")
    with mpl.rc_context({"svg.fonttype": "none", "svg.hashsalt": "research-figure",
                         "font.family": style["font"], "font.weight": style["font_weight"],
                         "font.size": style["font_size_pt"],
                         "axes.unicode_minus": True}):
        fig = Figure(figsize=np.asarray(size) / 25.4, dpi=144, facecolor=style["background"])
        FigureCanvasAgg(fig)
        if layers[0]["kind"] == "heatmap" and len(layers) == 1:
            layer = layers[0]
            render_heatmap(fig, figure, tables[layer.get("source", default_source)], layer, style)
        elif any(layer["kind"] == "heatmap" for layer in layers):
            raise ValueError("A heatmap occupies its own single-panel SVG")
        else:
            render_cartesian(fig, figure, tables, default_source, style)
        fig.savefig(output, format="svg", facecolor=style["background"], metadata={"Date": None})
    rewrite_svg(output, size)
