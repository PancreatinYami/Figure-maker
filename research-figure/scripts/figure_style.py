"""Resolve built-in and named style presets to a reusable settings snapshot."""

import json
import re
from pathlib import Path


STYLE_DIR = Path(__file__).resolve().parent.parent / "styles"
SIZES = {"compact": [85, 65], "standard": [120, 80], "wide": [180, 100]}
# ggsci pal_npg("nrc") in palette order, with full opacity.
NPG_COLORS = ["#e64b35", "#4dbbd5", "#00a087", "#3c5488", "#f39b7f",
              "#8491b4", "#91d1c2", "#dc0000", "#7e6148", "#b09c85"]
BASE = {
    "font": "Arial", "font_weight": "normal", "font_size_pt": 11, "axis_font_pt": 10,
    "tick_font_pt": 9, "legend_font_pt": 9, "frame": "closed",
    "axis_color": "#000000", "frame_pt": 1.25,
    "tick_pt": 0.75, "tick_length_pt": 3, "minor_ticks": False, "minor_tick_length_pt": 1.5,
    "grid": False, "line_pt": 1.25, "point_diameter_pt": 3.5, "replicate_diameter_pt": 2.5,
    "point_edge_pt": 0.5, "point_edge_color": "#000000", "replicate_fill": "#ffffff",
    "bar_edge_pt": 1.25, "box_edge_pt": 1.25, "bar_edge_color": "#000000",
    "bar_group_width": 0.90, "bar_slot_gap": 0.04, "bar_replicate_slot": 0.27,
    "bar_replicate_diameter_pt": 4, "bar_replicate_gap_pt": 1,
    "error_pt": 1, "error_cap_pt": 4, "axis_padding": 0.05, "axis_gap_pt": 9,
    "canvas_pad_pt": 3, "label_pad_pt": 4, "legend": "auto", "legend_location": "best",
    "background": "none", "palette": [*NPG_COLORS, "#9040a0"],
    "series_colors": {}, "series_markers": {}, "series_linestyles": {},
    "violin_bandwidth": "scott", "whisker_iqr": 1.5, "outlier_marker": "D",
    "missing_cell_color": "#ededed", "sequential_cmap": "viridis", "diverging_cmap": "RdBu_r",
    "heatmap_annotations": "auto", "heatmap_cell_edge_pt": 0,
}
BUILTINS = {
    "scatter": {"point_diameter_pt": 4.25},
    "line": {},
    "bar": {},
    "bar-scatter": {},
    "line-bar": {},
    "box": {},
    "violin": {},
    "heatmap": {},
    "grouped-open": {"frame": "open", "font_weight": "bold", "bar_edge_pt": 0,
                     "palette": ["#1e477a", "#5d4677"], "legend_location": "below"},
    "bar-reference": {"palette": ["#f2a000"], "legend_location": "upper left"},
    "dual-y-replicates": {"palette": ["#63bb66", "#bcd9bb"], "legend_location": "upper left"},
    "fold-change-box": {"palette": ["#1b3a7a"], "outlier_marker": "D"},
    "comparison-scatter": {"palette": ["#458bbd", "#e59637", "#b95065"]},
    "log-value-scatter": {"palette": ["#3d80a8", "#45a588"], "point_edge_pt": 0},
    "diverging-heatmap": {"diverging_cmap": "RdBu_r", "heatmap_annotations": "auto"},
}


def merge_style(base, overrides):
    unknown = overrides.keys() - BASE.keys()
    if unknown:
        raise ValueError(f"Unknown style keys: {', '.join(sorted(unknown))}")
    merged = dict(base)
    for key, value in overrides.items():
        merged[key] = {**merged.get(key, {}), **value} if isinstance(BASE[key], dict) else value
    return merged


def style_path(scope, name, library=None):
    if scope not in {"personal", "paper"} or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("A style needs scope personal or paper and a name using letters, numbers, - or _")
    return (STYLE_DIR if library is None else Path(library).expanduser()) / scope / f"{name}.json"


def read_style(path):
    style = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(style, dict):
        raise ValueError(f"{path}: a style must be a JSON object")
    return style


def resolve_style(spec, kind, refresh=False, *, library=None):
    if "resolved_style" in spec and not refresh:
        # Saved settings predating font_size_pt used Matplotlib's 10 pt fallback.
        return merge_style({**BASE, "font_size_pt": 10}, spec["resolved_style"])
    choice = spec.get("style", {})
    style = merge_style(BASE, BUILTINS[choice.get("preset", kind)])
    for scope in ("personal", "paper"):
        if scope in choice:
            style = merge_style(style, read_style(style_path(scope, choice[scope], library)))
    return merge_style(style, choice.get("overrides", {}))


def size_mm(size):
    size = SIZES[size] if isinstance(size, str) else size
    if len(size) != 2 or any(not 0 < float(value) < float("inf") for value in size):
        raise ValueError("Figure size must be a preset or two positive values in mm")
    return [float(value) for value in size]
