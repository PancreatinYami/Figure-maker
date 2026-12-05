"""Write independent synthetic measurements and an example recipe for smoke testing."""

import json
import statistics
import sys
from pathlib import Path

from openpyxl import Workbook


def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    panel = book.active
    panel.title = "Measurements"
    panel.append(["Group", "Average", "STDEV", "Rep1", "Rep2", "Rep3", "Rep4"])
    groups = {"Control": [1.0, 1.1, 0.9, 1.0], "Treatment A": [1.5, 1.4, 1.6, 1.5],
              "Treatment B": [2.0, 2.2, 1.8, 2.0]}
    for group, values in groups.items():
        panel.append([group, statistics.mean(values), statistics.stdev(values), *values])
    panel.cell(7, 1, "Group")
    panel.cell(7, 2, "Value")
    row = 8
    for group, values in groups.items():
        for value in values:
            panel.cell(row, 1, group)
            panel.cell(row, 2, value)
            row += 1
    panel.cell(7, 4, "Dose")
    panel.cell(7, 5, "Response")
    for row, response in enumerate([.7, 1.0, 1.6, 1.5, 1.9, 2.4, 2.8, 3.1], 8):
        panel.cell(row, 4, row - 7)
        panel.cell(row, 5, response)
    workbook = folder / "synthetic-input.xlsx"
    book.save(workbook)

    regions = {"bars": "A1:G4", "raw": "A7:B19", "correlation": "D7:E15"}
    settings = {
        "sources": {name: {"file": workbook.name, "sheet": panel.title, "range": area}
                    for name, area in regions.items()},
        "figure": {
            "size": "standard", "x": {"column": "Group", "scale": "category"},
            "y_axes": [{"id": "left", "label": "Response (a.u.)"}],
            "layers": [{"kind": "bar", "y": "Average", "error": "STDEV", "label": "Response",
                        "replicates": ["Rep1", "Rep2", "Rep3", "Rep4"]}],
        },
        "analysis": [
            {"name": "Control vs A", "method": "welch_t", "source": "raw", "group": "Group",
             "value": "Value", "groups": ["Control", "Treatment A"], "family": "vs control"},
            {"name": "Control vs B", "method": "welch_t", "source": "raw", "group": "Group",
             "value": "Value", "groups": ["Control", "Treatment B"], "family": "vs control"},
            {"name": "Overall groups", "method": "anova", "source": "raw", "group": "Group",
             "value": "Value", "groups": list(groups)},
            {"name": "Linear association", "method": "pearson", "source": "correlation",
             "x": "Dose", "y": "Response"},
            {"name": "Rank association", "method": "spearman", "source": "correlation",
             "x": "Dose", "y": "Response"},
        ],
    }
    recipe = folder / "synthetic-input.json"
    recipe.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    return recipe


if __name__ == "__main__":
    print(generate(Path(sys.argv[1])))
