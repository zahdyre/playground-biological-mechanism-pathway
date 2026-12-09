"""Measure pixel changes inside and outside declared edit rectangles (PNG coordinates)."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw


def compare(before, after, regions):
    with Image.open(before) as a, Image.open(after) as b:
        if a.size != b.size:
            raise ValueError("Export both revisions at identical physical size and resolution.")
        w, h = a.size
        diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
        channels = diff.split()
        changes = ImageChops.lighter(ImageChops.lighter(*channels[:2]), channels[2])
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)
        for x0, y0, x1, y1 in regions:
            if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
                raise ValueError(f"Invalid half-open image rectangle {(x0,y0,x1,y1)}")
            draw.rectangle((x0, y0, x1-1, y1-1), fill=255)
        outside = ImageChops.subtract(changes, mask)
        total = w*h - changes.histogram()[0]
        count = w*h - outside.histogram()[0]
        return dict(size_px=[w,h], changed_inside=total-count, changed_outside=count,
                    outside_bbox=outside.getbbox(), regions_xyxy=regions)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "regions_json", "report"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    result = compare(a.before, a.after, json.loads(a.regions_json.read_text(encoding="utf-8")))
    a.report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if result["changed_outside"]:
        raise SystemExit("Changes outside authorized region; inspect outside_bbox")
