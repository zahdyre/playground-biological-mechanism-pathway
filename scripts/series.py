"""Render measured XY series; preserve row-to-mark and category-to-style mappings."""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from lxml import etree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def draw(spec_file, output):
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    table = spec_file.parent / spec["table"]
    with table.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=spec.get("delimiter", ","))
        cols = [spec[key] for key in ("x", "y", "group")]
        if not set(cols).issubset(reader.fieldnames or []):
            raise ValueError(f"Missing columns in {reader.fieldnames}, need {cols}")
        rows = list(reader)
    groups = sorted({r[cols[2]] for r in rows})
    styles = spec["styles"]
    if not rows or set(groups) != set(styles):
        raise ValueError(f"Legend mismatch: observed {groups}, configured {list(styles)}")
    encodings = [(s["color"], s["marker"]) for s in styles.values()]
    if len(set(encodings)) != len(encodings):
        raise ValueError("Give each category a distinguishable encoding")
    plt.rcParams.update({"svg.fonttype":"none", "svg.hashsalt":"source-figure-v1",
                         "font.family":spec.get("font","DejaVu Sans"), "font.size":9})
    fig, ax = plt.subplots(figsize=[v/25.4 for v in spec["size_mm"]], constrained_layout=True)
    evidence = []
    for group, style in styles.items():
        points = []
        for number, row in enumerate(rows, start=2):
            if row[cols[2]] != group:
                continue
            x, y = [float(row[c]) for c in cols[:2]]
            if not all(map(math.isfinite, [x, y])):
                raise ValueError(f"Nonfinite measurement at record {number}")
            points.append((x,y))
            mark, = ax.plot(x, y, linestyle="none", markersize=5, **style)
            mark.set_gid(f"record-{number}")
            evidence.append(dict(id=mark.get_gid(), record=number, group=group,
                                 x=row[cols[0]], y=row[cols[1]], columns=cols))
        if spec.get("connect_in_record_order", False):
            ax.plot(*zip(*points), color=style["color"], lw=1, zorder=1)
        ax.plot([], [], linestyle="none", label=group, **style)
    ax.set(xlabel=spec["xlabel"], ylabel=spec["ylabel"])
    ax.legend(frameon=False)
    for axis in ("x","y"):
        if axis+"lim" in spec:
            getattr(ax, "set_"+axis+"lim")(spec[axis+"lim"])
    fig.savefig(output, format="svg", metadata={"Date": None})
    plt.close(fig)
    # Several SVG readers ignore CSS font shorthand. Keep explicit text properties.
    tree = etree.parse(str(output))
    for label in tree.xpath('//*[local-name()="text"]'):
        style = label.get("style", "")
        match = re.search(r"(?:^|;)\s*font:\s*([\d.]+)px\s+([^;]+)", style)
        if match:
            label.set("font-size", match[1])
            label.set("font-family", spec.get("font", "DejaVu Sans"))
    tree.write(str(output), encoding="UTF-8", xml_declaration=True)
    output.with_suffix(".mapping.json").write_text(json.dumps(dict(
        table=spec["table"], sha256=hashlib.sha256(table.read_bytes()).hexdigest(),
        styles=styles, marks=evidence), ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    draw(a.spec, a.output)
