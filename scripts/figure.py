"""Source-preserving SVG edits and measured vector/raster exports. Python 3.9+."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def edit(source, plan, target):
    from lxml import etree
    if source.resolve() == target.resolve():
        raise ValueError("Use a distinct output path to preserve the source.")
    tree = etree.parse(str(source), etree.XMLParser(resolve_entities=False, no_network=True))
    changes = json.loads(plan.read_text(encoding="utf-8"))
    if not changes:
        raise ValueError("Empty change set")
    for op in changes:
        matches = tree.xpath("//*[@id=$id]", id=op["id"])
        if len(matches) != 1 or not op["source"].strip():
            raise ValueError(f"Missing/ambiguous ID or evidence: {op}")
        obj = matches[0]
        field = op["field"]
        if field == "text":
            if len(obj):
                raise ValueError("Select a leaf tspan to preserve rich text")
            old = obj.text
        else:
            old = obj.get(field)
        if old != op["before"]:
            raise ValueError(f"Prior value mismatch for {op['id']} / {field}: {old!r}")
        if field == "text":
            obj.text = op["after"]
        else:
            obj.set(field, op["after"])
    tree.write(str(target), encoding="UTF-8", xml_declaration=True)
    write_json(target.with_suffix(".changes.json"), dict(original=digest(source),
               edited=digest(target), changes=changes))


def run(*args):
    return subprocess.run(list(map(str, args)), check=True, capture_output=True,
                          encoding="utf-8", errors="replace").stdout.strip()


def millimetres(value):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(mm|cm|in|pt|px)?", value.strip())
    if not m:
        raise ValueError("Set absolute SVG width and height including physical units")
    factor = {"mm": 1, "cm": 10, "in": 25.4, "pt": 25.4/72, "px": 25.4/96}
    return float(m[1]) * factor[m[2] or "px"]


def export(source, out, dpi):
    from PIL import Image, ImageChops
    root = ET.parse(source).getroot()
    ids = [n.get("id") for n in root.iter() if n.get("id")]
    if len(ids) != len(set(ids)):
        raise ValueError("Repeated SVG id")
    width, height = [millimetres(root.attrib[k]) for k in ("width", "height")]
    if min(width, height, dpi) <= 0:
        raise ValueError("Dimensions and DPI must be positive")
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        base = Path(folder) / source.stem
        pdf = base.with_suffix(".pdf")
        png = base.with_suffix(".png")
        if shutil.which("inkscape"):
            backend = "inkscape"
            run(backend, source, "--export-type=pdf", f"--export-filename={pdf}")
        else:
            try:
                import cairosvg
            except (ImportError, OSError):
                import fitz
                backend = "PyMuPDF"
                with fitz.open(source) as svg, fitz.open() as dest:
                    with fitz.open("pdf", svg.convert_to_pdf()) as converted:
                        page = dest.new_page(width=width*72/25.4, height=height*72/25.4)
                        page.show_pdf_page(page.rect, converted, 0)
                    dest.save(pdf)
            else:
                backend = "CairoSVG"
                cairosvg.svg2pdf(url=str(source), write_to=str(pdf))
        info = run("pdfinfo", pdf)
        size = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", info)
        if not size or not re.search(r"Pages:\s+1\b", info):
            raise ValueError("Unexpected PDF geometry")
        points = list(map(float, size.groups()))
        if any(abs(p*25.4/72 - mm) > .15 for p, mm in zip(points, (width, height))):
            raise ValueError(f"PDF size mismatch: {points} pt")
        run("pdftoppm", "-r", dpi, "-singlefile", "-png", pdf, base)
        with Image.open(png) as raster:
            rgb = raster.convert("RGB")
            pixels = rgb.size
            expected = (width*dpi/25.4, height*dpi/25.4)
            if any(abs(p-e) > 1.1 for p, e in zip(pixels, expected)):
                raise ValueError(f"Raster size mismatch: {pixels}")
            if not ImageChops.difference(rgb, Image.new("RGB", pixels, rgb.getpixel((0, 0)))).getbbox():
                raise ValueError("Uniform render")
            rgb.save(png.with_name("encoded.png"), dpi=(dpi, dpi))
        fonts = run("pdffonts", pdf)
        report = dict(svg_sha256=digest(source), renderer=backend, size_mm=[width,height],
                      pdf_points=points, png_pixels=pixels, dpi=dpi, png_mode="RGB",
                      pdf_fonts=fonts, pdf_text=run("pdftotext","-layout",pdf,"-"),
                      editable_text_nodes=sum(n.tag.endswith("}text") for n in root.iter()))
        png.with_name("encoded.png").replace(out / png.name)
        pdf.replace(out / pdf.name)
        report["pdf_sha256"] = digest(out / pdf.name)
        report["png_sha256"] = digest(out / png.name)
        write_json(out / (source.stem + ".export.json"), report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    patch = commands.add_parser("edit")
    for name in ("source", "plan", "target"):
        patch.add_argument(name, type=Path)
    render = commands.add_parser("export")
    render.add_argument("source", type=Path)
    render.add_argument("out", type=Path)
    render.add_argument("--dpi", type=int, default=300)
    args = parser.parse_args()
    if args.command == "edit":
        edit(args.source, args.plan, args.target)
    else:
        export(args.source, args.out, args.dpi)
