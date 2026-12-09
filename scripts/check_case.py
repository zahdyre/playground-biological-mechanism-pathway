"""Audit the result contract, selected deliverables and source locators."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def within(root, name):
    root = root.resolve()
    p = (root / name).resolve()
    p.relative_to(root)
    if not p.is_file() or not p.stat().st_size:
        raise ValueError(f"Missing or empty file: {name}")
    return p


def check_contract(contract, result, errors, reviews):
    if not isinstance(contract, (dict, list)) or not contract:
        reviews.append("Read original task for output_contract: no structured declaration found.")
        return
    if isinstance(contract, dict) and ("$schema" in contract or
            isinstance(contract.get("properties"), dict) or contract.get("type") == "object"):
        import jsonschema
        validator = jsonschema.validators.validator_for(contract)
        validator.check_schema(contract)
        for issue in validator(contract).iter_errors(result):
            errors.append(f"{issue.json_path}: {issue.message}")
        return
    if isinstance(contract, dict) and set(contract) == {"fields"}:
        contract = contract["fields"]
    if isinstance(contract, dict) and set(contract) == {"required"}:
        contract = contract["required"]

    def compare(spec, value, path):
        if isinstance(spec, dict):
            if not isinstance(value, dict):
                errors.append(f"{path}: expected object from template")
                return
            for k, child in spec.items():
                if k not in value:
                    errors.append(f"{path}: missing {k}")
                elif isinstance(child, dict):
                    compare(child, value[k], f"{path}.{k}")
                elif isinstance(child, list) and child and isinstance(child[0], dict):
                    if not isinstance(value[k], list):
                        errors.append(f"{path}.{k}: expected array from template")
                    else:
                        for i, entry in enumerate(value[k]):
                            compare(child[0], entry, f"{path}.{k}[{i}]")
    if isinstance(contract, list):
        for item in contract:
            field = item.get("name", item.get("field")) if isinstance(item, dict) else item
            if isinstance(field, str) and field in result:
                continue
            if isinstance(field, str) and re.fullmatch(r"[\w.-]+", field):
                errors.append(f"result: missing {field}")
            else:
                reviews.append(f"Inspect unrecognized contract entry {item!r}")
    elif isinstance(contract, dict):
        compare(contract, result, "result")
    else:
        reviews.append("Inspect contract in original case.json")


def image_stats(path):
    from PIL import Image, ImageChops
    with Image.open(path) as im:
        if im.format != "PNG":
            raise ValueError("Unexpected image format")
        rgba = im.convert("RGBA")
        white = Image.new("RGBA", im.size, "white")
        white.alpha_composite(rgba)
        rgb = white.convert("RGB")
        if not ImageChops.difference(rgb, Image.new("RGB", rgb.size, rgb.getpixel((0, 0)))).getbbox():
            raise ValueError("Uniform raster")
        return dict(pixels=list(im.size), mode=im.mode, dpi=im.info.get("dpi"))


def cli(*args):
    env = dict(os.environ, LC_ALL="C")
    return subprocess.run(args, check=True, capture_output=True, timeout=50, env=env,
                          text=True, encoding="utf-8", errors="replace").stdout


def inspect_file(path):
    ext = path.suffix.lower()
    if ext == ".png":
        return image_stats(path)
    if ext == ".pdf":
        info = cli("pdfinfo", str(path))
        count = re.search(r"(?m)^Pages:\s+(\d+)", info)
        if not count or int(count[1]) < 1:
            raise ValueError("Cannot read PDF page count")
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "page"
            cli("pdftoppm", "-f", "1", "-l", "1", "-scale-to", "640", "-singlefile",
                "-png", str(path), str(base))
            preview = image_stats(base.with_suffix(".png"))
        return dict(pages=int(count[1]), first_page_pixels=preview["pixels"])
    if ext == ".svg":
        root = ET.parse(path).getroot()
        ns = "{http://www.w3.org/2000/svg}"
        if root.tag != ns + "svg":
            raise ValueError("Expected SVG root with SVG namespace")
        ids = [n.attrib["id"] for n in root.iter() if "id" in n.attrib]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate SVG IDs")
        refs = set()
        for n in root.iter():
            for attr, v in n.attrib.items():
                if (attr == "href" or attr.endswith("}href")) and v.startswith("#"):
                    refs.add(v[1:])
                refs.update(re.findall(r"""url\(\s*['"]?#([^\s'")]+)['"]?\s*\)""", v))
        if refs.difference(ids):
            raise ValueError(f"Dangling local links {sorted(refs.difference(ids))}")
        labels = [n for n in root.iter(ns+"text") if "".join(n.itertext()).strip()]
        shapes = sum(1 for n in root.iter() if n.tag in {ns+t for t in
                     ("circle","ellipse","rect","line","path","polyline","polygon","use")})
        groups = len(list(root.iter(ns+"g")))
        if not (groups and labels and shapes):
            raise ValueError("Missing editable groups, text, or vector objects")
        return dict(ids=len(ids), groups=groups, text_objects=len(labels), shapes=shapes)
    return {}


def check_sources(path, root, report):
    model = read(path)
    sources = model["sources"]
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources must be a nonempty array")
    known = set()
    versions = {}
    text_cache = {}
    for src in sources:
        k = src["id"]
        if not k or k in known or not str(src.get("locator", "")).strip():
            raise ValueError(f"Missing locator or duplicate/empty source id: {k}")
        known.add(k)
        f = within(root, src["file"])
        if f not in versions:
            versions[f] = sha(f)
        if "sha256" in src and src["sha256"].lower() != versions[f]:
            raise ValueError(f"{k}: stale source hash")
        quote = src.get("quote")
        if quote and f.suffix.lower() in {".txt",".md",".csv",".tsv"}:
            if f not in text_cache:
                text_cache[f] = " ".join(f.read_text(encoding="utf-8-sig").split())
            if " ".join(quote.split()) not in text_cache[f]:
                raise ValueError(f"{k}: quotation missing in {src['file']}")
        report["source_versions"].append(dict(id=k,file=src["file"],locator=src["locator"],
                                              sha256=versions[f]))
    for section in ("nodes", "edges", "compartments", "elements"):
        for record in model.get(section, []):
            ev = record.get("evidence")
            if not isinstance(ev,list) or not ev or set(ev)-known:
                raise ValueError(f"{section}/{record.get('id')}: missing or unknown evidence")


def main(args):
    report = dict(errors=[], review=[], files={}, source_versions=[])
    def check(where, fn):
        try:
            return fn()
        except Exception as exc:
            report["errors"].append(f"{where}: {type(exc).__name__}: {exc}")

    case = check("case", lambda: read(args.case))
    result = check("result", lambda: read(within(args.out, "result.json")))
    if isinstance(case, dict) and isinstance(result, dict):
        if case.get("case_id") is None or result.get("case_id") != case["case_id"]:
            report["errors"].append("case_id missing or mismatched")
        check("contract", lambda: check_contract(case.get("output_contract"), result,
                                                 report["errors"], report["review"]))
    else:
        report["errors"].append("Expected JSON objects for case and result")
    suffixes = set()
    for name in args.artifact:
        def inspect():
            path = within(args.out, name)
            stats = inspect_file(path)
            report["files"][name] = dict(sha256=sha(path), bytes=path.stat().st_size, **stats)
            suffixes.add(path.suffix.lower())
        check(name, inspect)
    for ext in sorted({".svg", ".pdf", ".png"} - suffixes):
        report["errors"].append(f"No verified final {ext} artifact")
    for model in args.model:
        check(str(model), lambda: check_sources(model, args.source_root or args.case.parent, report))
    report["status"] = ("failed" if report["errors"] else
                        "review" if report["review"] else "passed")
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(encoded, encoding="utf-8")
    print(encoded)
    return {"passed":0, "failed":1, "review":2}[report["status"]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--model","--ledger", dest="model", type=Path, action="append", required=True)
    parser.add_argument("--artifact", action="append", required=True,
                        help="An actual output path relative to out; repeat for every deliverable")
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--report", type=Path)
    sys.exit(main(parser.parse_args()))
