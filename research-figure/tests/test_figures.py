import json
import math
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from render_figure import main

from figure_data import Table
from excel_layouts import generate_layouts, measurements
from figure_plot import render_cartesian, render_figure
from figure_stats import run_tests
from figure_style import BASE
from figure_svg import SVG, learn_overrides, tag
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from openpyxl import load_workbook
from synthetic_example import generate
from unittest.mock import patch


def path_coordinates(group):
    outline = group.find(tag("path")).get("d")
    coordinates = [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?", outline)]
    return coordinates[::2], coordinates[1::2]


def bar_edges(group):
    xs, _ = path_coordinates(group)
    return min(xs), max(xs)


class ResearchFigureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def svg(self, name, layers, table, figure=None, width=120):
        output = self.path / f"{name}.svg"
        options = {"x": {"column": "X", "scale": "category"}, "layers": layers}
        options.update(figure or {})
        render_figure(options, {"main": table}, "main", BASE, (width, 80), output)
        root = ET.parse(output).getroot()
        self.assertEqual(root.get("width"), f"{width}mm")
        self.assertEqual(root.get("height"), "80mm")
        self.assertFalse(root.findall(f".//{{{SVG}}}use"))
        self.assertFalse(root.findall(f".//{{{SVG}}}image"))
        return root

    def test_single_plot_types_and_combination(self):
        table = Table(("X", "Y", "Error", "Predictor"),
                      [("A", 1, .1, -2), ("B", 2, .2, 0), ("C", 3, .3, 4)], 2, 1, "synthetic")
        for kind in ("scatter", "line", "bar"):
            with self.subTest(kind=kind):
                layer = {"kind": kind, "y": "Y", "error": "Error"}
                root = self.svg(kind, [layer], table)
                self.assertTrue(any("A" == item.text for item in root.iter(tag("text"))))
        root = self.svg("combo", [{"kind": "line", "y": "Predictor", "axis": "secondary"},
                                  {"kind": "bar", "y": "Y", "error": "Error"}], table,
                        {"y_axes": [{"id": "main"}, {"id": "secondary", "label": "Secondary value"}]})
        self.assertIn("Secondary value", "".join(root.itertext()))

    def test_distributions_keep_extreme_values(self):
        table = Table(("X", "Y"), [("A", value) for value in (1, 1, 2, 2, 9)] +
                      [("B", value) for value in (2, 3, 4, 5)], 2, 1, "synthetic")
        root = self.svg("box", [{"kind": "box", "y": "Y"}], table)
        dots = [item for item in root.iter(tag("path")) if item.get("id", "").startswith("rf-replicate-")]
        self.assertEqual(len(dots), 9)
        self.svg("violin", [{"kind": "violin", "y": "Y", "show_points": True}], table)

    def test_heatmap_cells_are_independent(self):
        table = Table(("Row", "A", "B"), [("one", -1, None), ("two", 0, 2)], 2, 1, "synthetic")
        root = self.svg("heatmap", [{"kind": "heatmap", "rows": "Row", "columns": ["A", "B"]}], table)
        self.assertEqual(sum(node.get("id", "").startswith("rf-cell-") for node in root.iter()), 4)

    def test_three_right_axes(self):
        headers = ("X", "A", "B", "C", "D")
        table = Table(headers, [("a", 1, 2, 3, 4), ("b", 3, 4, 5, 6)], 2, 1, "synthetic")
        axes = [{"id": key, "label": f"Axis {key}"} for key in headers[1:]]
        layers = [{"kind": "line", "y": key, "axis": key, "label": key} for key in headers[1:]]
        root = self.svg("axes", layers, table, {"y_axes": axes}, width=180)
        for key in headers[1:]:
            self.assertIn(f"Axis {key}", "".join(root.itertext()))
        right = {node.get("id") for node in root.iter() if node.get("id", "").endswith("-right")}
        self.assertTrue({"rf-frame-1-right", "rf-frame-2-right", "rf-frame-3-right"}.issubset(right))

    def test_grouped_bar_centers_are_symmetric_around_tick(self):
        table = Table(("X", "A", "B", "SD", "Rep"), [("control", 2, 1, .2, 2.1)], 2, 1, "synthetic")
        layers = [
            {"kind": "bar", "y": "A", "error": "SD", "replicates": ["Rep"]},
            {"kind": "bar", "y": "B", "error": "SD"},
        ]
        root = self.svg("grouped", layers, table)
        tick = root.find(".//*[@id='rf-ticklabel-0-x-0']").find(tag("text"))
        centers = [sum(bar_edges(node)) / 2 for node in root.iter()
                   if node.get("id", "").startswith("rf-bar-")]
        self.assertEqual(len(centers), 2)
        self.assertAlmostEqual(sum(centers) / 2, float(tick.get("x")), places=5)

    def test_zero_baseline_respects_data_range_and_explicit_axes(self):
        def axes_for(layer, values, y_config=None, x_config=None):
            table = Table(("X", "Y", "SD"), [(i, value, sd) for i, (value, sd) in enumerate(values)],
                          2, 1, "synthetic")
            fig = Figure(figsize=(5, 3))
            FigureCanvasAgg(fig)
            options = {"x": {"column": "X", **(x_config or {})}, "layers": [layer],
                       "y_axes": [{"id": "left", **(y_config or {})}]}
            render_cartesian(fig, options, {"main": table}, "main", BASE)
            return fig.axes[0]

        bar = {"kind": "bar", "y": "Y", "error": "SD"}
        self.assertEqual(axes_for(bar, [(1, .1), (2, .2)]).get_ylim()[0], 0)
        self.assertEqual(axes_for(bar, [(-1, .1), (-2, .2)]).get_ylim()[1], 0)
        self.assertEqual(axes_for(bar, [(0, 0)]).get_ylim()[0], 0)
        for values in ([(1, .1), (-2, .2)], [(1, 1.5), (2, .2)]):
            low, high = axes_for(bar, values).get_ylim()
            self.assertLess(low, 0)
            self.assertGreater(high, 0)

        ax = axes_for(bar, [(1, .1), (2, .2)], {"limits": [3, .5]},
                      {"scale": "category", "limits": [-.4, .6]})
        self.assertEqual(ax.get_ylim(), (3, .5))
        self.assertEqual(ax.get_xlim(), (-.4, .6))
        for kind in ("scatter", "box"):
            ax = axes_for({"kind": kind, "y": "Y"}, [(1, 0), (2, 0)])
            self.assertGreater(ax.get_ylim()[0], 0)
        ax = axes_for({"kind": "scatter", "y": "Y"}, [(1, 0), (10, 0)],
                      {"scale": "log", "limits": [.5, 20]})
        self.assertEqual(ax.get_yscale(), "log")
        self.assertEqual(ax.get_ylim(), (.5, 20))

    def test_bar_variants_preserve_geometry_and_show_unclipped_zero_points(self):
        layer = {"kind": "bar", "y": "Y", "error": "SD", "replicates": ["Rep1", "Rep2"]}
        figure = {"x": {"column": "X", "scale": "linear"}}
        for sign, edge in ((1, "bottom"), (-1, "top")):
            with self.subTest(signed_values=sign):
                table = Table(("X", "Y", "SD", "Rep1", "Rep2"),
                              [(0, 2 * sign, .2, 0, 3 * sign), (1, 3 * sign, .3, 7 * sign, 3 * sign)],
                              2, 1, "synthetic")
                dotted = self.svg("dotted", [layer], table, figure)
                plain = self.svg("plain", [{**layer, "show_points": False}], table, figure)
                for prefix in ("rf-bar-", "rf-frame-", "rf-ticklabel-"):
                    self.assertEqual([ET.tostring(node) for node in dotted.iter()
                                      if node.get("id", "").startswith(prefix)],
                                     [ET.tostring(node) for node in plain.iter()
                                      if node.get("id", "").startswith(prefix)])
                dots = [node for node in dotted.iter() if node.get("id", "").startswith("rf-replicate-")]
                baseline = [node for node in dots if node.get("id").endswith("-baseline")]
                self.assertEqual(len(baseline), 1)
                self.assertTrue(all("clip-path" not in node.attrib for node in baseline[0].iter()))
                point = baseline[0].find(f".//{tag('path')}")
                _, center_y = map(float, point.get("transform").removeprefix("translate(").rstrip(")").split())
                _, edge_y = path_coordinates(dotted.find(f".//*[@id='rf-frame-0-{edge}']"))
                self.assertAlmostEqual(center_y, edge_y[0], places=5)
                _, _, _, height = map(float, dotted.get("viewBox").split())
                radius = (BASE["bar_replicate_diameter_pt"] + BASE["point_edge_pt"]) / 2
                self.assertGreaterEqual(center_y - radius, 0)
                self.assertLessEqual(center_y + radius, height)
                self.assertFalse(any(node.get("id", "").startswith("rf-replicate-") for node in plain.iter()))

    def test_five_excel_layouts_produce_identical_bar_figures(self):
        layouts = generate_layouts(self.path)
        self.assertEqual(len(layouts), 5)
        expected = None
        for name, recipe in layouts.items():
            with self.subTest(layout=name):
                svg = self.path / f"{name}.svg"
                with patch.object(sys, "argv", ["render_figure", "plot", str(recipe), "--output", str(svg)]):
                    main()
                contents = svg.read_bytes()
                if expected is None:
                    expected = contents
                    root = ET.parse(svg).getroot()
                    names = [node.get("id", "") for node in root.iter()]
                    self.assertEqual(sum(name.startswith("rf-bar-") for name in names), 15)
                    self.assertEqual(sum(name.startswith("rf-replicate-") and "-object-" in name
                                         for name in names), sum(map(len, measurements().values())))
                self.assertEqual(contents, expected)

    def test_bar_geometry_respects_axis_limits_without_masks(self):
        table = Table(("X", "Y"), [(0, 3), (1, -2), (3, 4)], 2, 1, "synthetic")
        layers = [{"kind": "bar", "y": "Y", "single_observation": True}]
        figure = {"x": {"column": "X", "limits": [-.1, 1.1]},
                  "y_axes": [{"id": "left", "limits": [-1, 2]}]}
        root = self.svg("trimmed", layers, table, figure)
        bars = [node for node in root.iter() if node.get("id", "").startswith("rf-bar-")]
        self.assertEqual(len(bars), 2)
        for bar in bars:
            self.assertIsNone(bar.find(tag("path")).get("clip-path"))
        left, top = path_coordinates(root.find(".//*[@id='rf-frame-0-top']"))
        right, bottom = path_coordinates(root.find(".//*[@id='rf-frame-0-bottom']"))
        positive, negative = [path_coordinates(bar) for bar in bars]
        self.assertAlmostEqual(min(positive[0]), min(left), places=5)
        self.assertAlmostEqual(min(positive[1]), min(top), places=5)
        self.assertAlmostEqual(max(negative[0]), max(right), places=5)
        self.assertAlmostEqual(max(negative[1]), max(bottom), places=5)

    def test_shared_style_library_with_saved_figure(self):
        def run(*args):
            with patch.object(sys, "argv", ["render_figure", *map(str, args)]):
                main()

        recipe = generate(self.path / "project")
        library = self.path / "shared-styles"
        draft = self.path / "overrides.json"
        draft.write_text('{"frame":"open","palette":["#1e477a"],"tick_font_pt":9}')
        run("save-style", draft, "--scope", "personal", "--name", "lab", "--style-library", library)
        draft.write_text('{"palette":["#5d4677"]}')
        run("save-style", draft, "--scope", "paper", "--name", "paper-a", "--style-library", library)

        spec = json.loads(recipe.read_text())
        spec["style"] = {"library": "../shared-styles", "personal": "lab", "paper": "paper-a"}
        spec.pop("analysis")
        recipe.write_text(json.dumps(spec))
        output = self.path / "exports" / "figures" / "manuscript" / "styled.svg"
        run("plot", recipe, "--output", output)
        settings = self.path / "exports" / "figure-settings" / "manuscript" / "styled.settings.json"
        saved = json.loads(settings.read_text())
        self.assertFalse(output.with_suffix(".settings.json").exists())
        self.assertEqual(saved["style"]["library"], "../../../shared-styles")
        self.assertEqual(saved["resolved_style"]["frame"], "open")
        self.assertEqual(saved["resolved_style"]["tick_font_pt"], 9)
        self.assertIn("#5d4677", output.read_text())
        self.assertIsNone(ET.parse(output).find(".//*[@id='rf-frame-0-top']"))

        alternate = self.path / "other-styles"
        shutil.copytree(library, alternate)
        draft.write_text('{"palette":["#147261"]}')
        run("save-style", draft, "--scope", "paper", "--name", "paper-a", "--style-library", alternate)
        replay = self.path / "replay.svg"
        run("plot", settings, "--output", replay)
        self.assertIn("#5d4677", replay.read_text())
        run("plot", replay.with_suffix(".settings.json"), "--output", replay)
        self.assertIn("#5d4677", replay.read_text())
        run("plot", settings, "--output", replay, "--refresh-style")
        self.assertIn("#5d4677", replay.read_text())
        run("plot", settings, "--output", replay, "--style-library", alternate)
        self.assertIn("#147261", replay.read_text())

        spec.pop("style")
        recipe.write_text(json.dumps(spec))
        fresh = output.with_name("fresh.svg")
        run("plot", recipe, "--output", fresh)
        root = ET.parse(fresh).getroot()
        self.assertEqual({node.get("id") for node in root.iter() if node.get("id", "").startswith("rf-frame-")},
                         {f"rf-frame-0-{side}" for side in ("left", "right", "top", "bottom")})
        self.assertIn(BASE["palette"][0], fresh.read_text())

    def test_excel_workflow_and_style_changes(self):
        recipe = generate(self.path)
        figures = self.path / "figures"
        settings_dir = self.path / "figure-settings"
        svg = figures / "figure.svg"
        settings = settings_dir / "figure.settings.json"
        with patch.object(sys, "argv", ["render_figure", "plot", str(recipe), "--output", str(svg)]):
            main()
        results = load_workbook(figures / "figure.stats.xlsx", read_only=True)
        self.addCleanup(results.close)
        rows = list(results["Tests"].values)
        self.assertAlmostEqual(rows[1][5], -math.sqrt(75))
        self.assertAlmostEqual(rows[3][5], 75)
        self.assertAlmostEqual(rows[4][5], .9872875170907954)
        self.assertAlmostEqual(rows[5][6], 16 / 40320)
        self.assertEqual(rows[1][8], rows[2][8])
        self.assertTrue(all(row[9] == "ok" for row in rows[1:]))
        tree = ET.parse(svg)
        first_bar = next(node for node in tree.iter() if node.get("id", "").startswith("rf-bar-"))
        left_edge, right_edge = bar_edges(first_bar)
        first_tick = tree.find(".//*[@id='rf-ticklabel-0-x-0']").find(tag("text"))
        self.assertAlmostEqual((left_edge + right_edge) / 2, float(first_tick.get("x")), places=5)
        first_dots = next(node for node in tree.iter() if node.get("id", "").startswith("rf-replicate-"))
        points = [node for node in first_dots.iter(tag("path")) if node.get("transform")]
        self.assertEqual(len(points), 4)
        radius = float(points[0].get("d").split()[2])
        self.assertEqual(radius * 2, BASE["bar_replicate_diameter_pt"])
        centers = [float(point.get("transform").split("(")[1].split()[0]) for point in points]
        gap = min(centers) - radius - BASE["point_edge_pt"] / 2 - right_edge - BASE["bar_edge_pt"] / 2
        self.assertAlmostEqual(gap, BASE["bar_replicate_gap_pt"], places=5)
        self.assertGreater(max(centers), min(centers))
        changes_made = 0
        for node in tree.getroot().iter():
            if node.tag == tag("text"):
                node.attrib.pop("font-weight", None)
                node.set("font-family", "ArialMT")
            if node.get("id", "").startswith("rf-bar-"):
                for path in node.iter(tag("path")):
                    path.set("style", path.get("style", "").replace(BASE["palette"][0], "#147261"))
                    changes_made += 1
        self.assertEqual(changes_made, 3)
        edit = self.path / "edit.svg"
        tree.write(edit, encoding="utf-8")
        recovered, review, count = learn_overrides(svg, edit)
        self.assertEqual(recovered, {"series:526573706f6e7365": "#147261"})
        self.assertFalse(review)
        self.assertGreater(count, 5)
        with patch.object(sys, "argv", ["render_figure", "plot", str(settings),
                                       "--match-width", str(settings),
                                       "--output", str(figures / "repeat.svg")]):
            main()
        self.assertEqual(svg.read_bytes(), (figures / "repeat.svg").read_bytes())
        shutil.copyfile(self.path / "synthetic-input.xlsx", self.path / "new.xlsx")
        with patch.object(sys, "argv", ["render_figure", "plot", str(settings),
                                       "--data", str(self.path / "new.xlsx"),
                                       "--output", str(figures / "next.svg")]):
            main()
        replay = json.loads((settings_dir / "next.settings.json").read_text())
        self.assertEqual({source["file"] for source in replay["sources"].values()}, {"../new.xlsx"})

    def test_anova_exports_all_pairs_or_control_pairs(self):
        recipe = generate(self.path)
        spec = json.loads(recipe.read_text())
        test = spec["analysis"][2]
        spec["analysis"] = [
            {**test, "name": "All pairs", "family": "planned tests",
             "post_hoc": {"method": "tukey_hsd"}},
            {**test, "name": "Control comparisons",
             "post_hoc": {"method": "dunnett", "control": "Control"}},
        ]
        recipe.write_text(json.dumps(spec))
        output = self.path / "post-hoc.svg"
        with patch.object(sys, "argv", ["render_figure", "plot", str(recipe), "--output", str(output)]):
            main()
        results = load_workbook(output.with_suffix(".stats.xlsx"), read_only=True)
        self.addCleanup(results.close)
        rows = iter(results["Tests"].values)
        fields = next(rows)
        records = [dict(zip(fields, row)) for row in rows]
        omnibus = [row for row in records if row["method"] == "anova"]
        tukey = [row for row in records if row["method"] == "tukey_hsd"]
        dunnett = [row for row in records if row["method"] == "dunnett"]
        self.assertEqual(len(omnibus), 2)
        self.assertTrue(all(row["p"] is not None for row in omnibus))
        self.assertEqual([row["comparison"] for row in tukey],
                         ["Control - Treatment A", "Control - Treatment B", "Treatment A - Treatment B"])
        self.assertEqual([row["comparison"] for row in dunnett],
                         ["Treatment A - Control", "Treatment B - Control"])
        self.assertEqual([row["mean_difference"] for row in tukey], [-0.5, -1.0, -0.5])
        self.assertEqual([row["mean_difference"] for row in dunnett], [0.5, 1.0])
        for row in tukey + dunnett:
            self.assertEqual(row["status"], "ok")
            self.assertLessEqual(row["p_adjusted"], 1)
            self.assertGreaterEqual(row["p_adjusted"], 0)
            self.assertIsNone(row["p"])
            self.assertIsNone(row["p_holm"])

    def test_paired_ids_and_singletons(self):
        test = {"method": "paired_t", "group": "Group", "groups": ["A", "B"],
                "value": "Value", "pair": "ID"}
        table = Table(("Group", "Value", "ID"),
                      [("A", 1, "p1"), ("B", 5, "p3"), ("A", 2, "p2"),
                       ("B", 2, "p1"), ("A", 3, "p3"), ("B", 4, "p2")], 2, 1, "synthetic")
        rows, _ = run_tests({"raw": table}, [test], "raw")
        self.assertEqual(rows[0]["status"], "ok")
        self.assertAlmostEqual(rows[0]["statistic"], -5)
        table.rows = [("A", 1, "p1"), ("B", 2, "p1")]
        rows, _ = run_tests({"raw": table}, [test], "raw")
        self.assertEqual(rows[0]["status"], "not run")
        self.assertNotIn("p", rows[0])


if __name__ == "__main__":
    unittest.main()
