"""Render an evidence-indexed model as editable SVG. Python 3.9+, standard library."""

import argparse
import hashlib
import json
import math
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
INK, SUBTLE, LIGHT = "#223646", "#475e6f", "#e9f1f5"
KINDS = {"protein", "gene", "complex", "cell", "metabolite", "process", "other",
         "rna", "family", "ligand", "receptor", "organelle", "phenotype"}
RELATIONS = {
    "activate": "Activation", "inhibit": "Inhibition", "bind": "Binding",
    "modify": "Modification", "transport": "Transport", "recruit": "Recruitment",
    "associate": "Association", "sequence": "Precedes",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def n(value):
    return f"{value:.3f}".rstrip("0").rstrip(".")


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


def element(parent, tag, **attrs):
    attrs = {key.replace("_", "-"): str(value) for key, value in attrs.items()}
    return ET.SubElement(parent, f"{{{SVG}}}{tag}", attrs)


def text(parent, x, y, value, size=13, color=INK, anchor="start", **attrs):
    obj = element(parent, "text", x=n(x), y=n(y), font_size=size, fill=color,
                  text_anchor=anchor, **attrs)
    obj.text = value
    return obj


def units(value):
    return sum(1 if unicodedata.east_asian_width(c) in ("F", "W") else .62 for c in value)


def wrapped(value, max_em):
    """Preserve original characters, including names with no breakable whitespace."""
    lines = []
    for paragraph in value.splitlines():
        remaining = paragraph.strip()
        while units(remaining) > max_em:
            end = 1
            while end < len(remaining) and units(remaining[:end+1]) <= max_em:
                end += 1
            split = remaining.rfind(" ", 0, end+1)
            if split <= 0:
                split = end
            lines.append(remaining[:split])
            remaining = remaining[split:].lstrip()
        lines.append(remaining)
    return lines


def validate(model, source_root):
    width, height = model["width"], model["height"]
    check(all(numeric(x) and x >= 120 for x in (width, height)), "Canvas must be at least 120 × 120")
    check(isinstance(model.get("title"), str) and model["title"].strip(), "Missing title")
    check(numeric(model.get("width_mm", 160)) and model.get("width_mm", 160) > 0, "Invalid width_mm")
    seen = set()
    indexes = {}
    for section in ("sources", "compartments", "nodes", "edges"):
        rows = model.get(section, [])
        check(isinstance(rows, list), f"{section} must be a list")
        indexes[section] = {}
        for row in rows:
            ident = row["id"]
            check(isinstance(ident, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", ident)
                  and not ident.startswith("ui-") and ident not in seen, f"Invalid/duplicate id: {ident}")
            seen.add(ident)
            indexes[section][ident] = row
    sources = indexes["sources"]
    check(sources and indexes["nodes"], "Provide evidence and at least one entity")
    for source in sources.values():
        for field in ("file", "locator", "quote"):
            check(isinstance(source.get(field), str) and source[field].strip(),
                  f"{source['id']}: missing {field}")
        if source_root:
            source_path = (source_root / source["file"]).resolve()
            check(source_root.resolve() in source_path.parents and source_path.is_file(),
                  f"{source['id']}: missing or external source file")
            if "sha256" in source:
                check(hashlib.sha256(source_path.read_bytes()).hexdigest() == source["sha256"],
                      f"{source['id']}: source hash differs")
    for section in ("compartments", "nodes", "edges"):
        for row in indexes[section].values():
            refs = row.get("evidence")
            check(isinstance(refs, list) and refs and all(r in sources for r in refs),
                  f"{row['id']}: missing or unknown evidence reference")
            if section == "edges":
                continue
            check(isinstance(row.get("label"), str) and row["label"].strip(), f"{row['id']}: missing label")
            x, y, w, h = (row[k] for k in ("x","y","w","h"))
            check(all(numeric(v) for v in (x,y,w,h)) and min(x,y) >= 0 and min(w,h)>0
                  and x+w <= width and y+h <= height, f"{row['id']}: rectangle outside canvas")
    palette = model.get("encoding", {}).get("categories", {})
    used = set()
    for node in indexes["nodes"].values():
        ident = node["id"]
        check(node.get("kind") in KINDS, f"{ident}: unknown entity kind")
        if node.get("compartment"):
            comp = indexes["compartments"].get(node["compartment"])
            check(comp is not None, f"{ident}: unknown compartment")
            # Only enforce containment when the source specifies an internal location.
            if node.get("placement", "inside") == "inside":
                check(node["x"] >= comp["x"] and node["y"] >= comp["y"]
                      and node["x"]+node["w"] <= comp["x"]+comp["w"]
                      and node["y"]+node["h"] <= comp["y"]+comp["h"], f"{ident}: outside compartment")
            else:
                check(node["placement"] == "boundary", f"{ident}: unknown placement")
                a,b,c,d = bounds(node)
                l,t,r,s = bounds(comp)
                touches = ((a <= l <= c or a <= r <= c) and b <= s and d >= t
                           or (b <= t <= d or b <= s <= d) and a <= r and c >= l)
                check(touches, f"{ident}: boundary entity does not touch its compartment border")
        check(node["w"] >= 40 and node["h"] >= 30, f"{ident}: increase size")
        if "category" in node:
            used.add(node["category"])
    check(used == set(palette), f"Observed categories {sorted(used)} differ from legend {sorted(palette)}")
    for key, color in palette.items():
        check(re.fullmatch(r"#[0-9A-Fa-f]{6}", color), f"{key}: expected #RRGGBB")
    check(len({v.lower() for v in palette.values()}) == len(palette), "Duplicate category fill")
    if palette:
        check(model["encoding"].get("title"), "Name the encoded variable")
    for edge in indexes["edges"].values():
        ident = edge["id"]
        check(edge.get("kind") in RELATIONS, f"{ident}: unrecognized relation")
        check(all(edge.get(k) in indexes["nodes"] for k in ("source","target")), f"{ident}: dangling edge")
        via = edge.get("via", [])
        check(isinstance(via, list) and all(isinstance(p,list) and len(p)==2 and all(map(numeric,p))
              and 0 <= p[0] <= width and 0 <= p[1] <= height for p in via), f"{ident}: invalid via")
        check(edge["source"] != edge["target"] or len(via)>=2, f"{ident}: self-loop needs two bend points")
        check(type(edge.get("uncertain", False)) is bool, f"{ident}: uncertain must be boolean")
    return indexes


def bounds(rect):
    return rect["x"], rect["y"], rect["x"]+rect["w"], rect["y"]+rect["h"]


def center(node):
    return node["x"]+node["w"]/2, node["y"]+node["h"]/2


def port(node, towards):
    x,y = center(node)
    dx,dy = towards[0]-x,towards[1]-y
    scale = max(abs(dx)*2/node["w"],abs(dy)*2/node["h"])
    check(scale > 1, f"{node['id']}: next route point is inside node; specify external via points")
    return x+dx/scale,y+dy/scale


def draw_edge(parent, points, kind, uncertain=False):
    # Separate the inhibitory bar from a parallel compartment or node border.
    if kind == "inhibit":
        a, b = points[-2:]
        length = math.dist(a, b)
        check(length > 0, "Inhibitory edge needs a nonzero terminal segment")
        offset = min(4, length / 3)
        points = [*points[:-1], (b[0] - (b[0]-a[0])*offset/length,
                                 b[1] - (b[1]-a[1])*offset/length)]
    path = " ".join(("M" if i==0 else "L")+n(x)+" "+n(y) for i,(x,y) in enumerate(points))
    dash = {"stroke_dasharray":"5 4"} if uncertain else {}
    element(parent,"path",d=path,fill="none",stroke=INK,stroke_width=1.8,**dash)
    x,y = points[-1]
    dx,dy = x-points[-2][0], y-points[-2][1]
    terminal = element(parent,"g",transform=f"translate({n(x)} {n(y)}) rotate({n(math.degrees(math.atan2(dy,dx)))})")
    shapes = {
        "activate": ("M0 0 L-9 -4.5 L-9 4.5 Z", INK),
        "inhibit": ("M0 -6 L0 6","none"),
        "modify": ("M0 0 L-6 -4 L-12 0 L-6 4 Z","white"),
        "transport": ("M-12 -5 L-6 0 L-12 5 M-6 -5 L0 0 L-6 5","none"),
        "recruit": ("M-10 -5 L-10 5 M-7 -4 L0 0 L-7 4","none"),
        "sequence": ("M-8 -5 L0 0 L-8 5","none"),
    }
    if kind in shapes:
        d,fill = shapes[kind]
        element(terminal,"path",d=d,fill=fill,stroke=INK,stroke_width=1.8)
    elif kind=="bind":
        for end,other in [(points[0],points[1]),(points[-1],points[-2])]:
            dist = math.dist(end,other)
            check(dist>4, "Binding needs a longer terminal segment")
            cx = end[0]+3*(other[0]-end[0])/dist
            cy = end[1]+3*(other[1]-end[1])/dist
            element(parent,"circle",cx=n(cx),cy=n(cy),r=3,fill="white",stroke=INK,stroke_width=1.6)


def group(parent,row):
    g=element(parent,"g",id=row["id"], data_evidence=" ".join(row["evidence"]))
    element(g,"title").text=row.get("label",row.get("kind",""))+" ["+", ".join(row["evidence"])+"]"
    return g


def render(model, indexes):
    width,height = model["width"],model["height"]
    kinds = list(dict.fromkeys(e["kind"] for e in indexes["edges"].values()))
    legends = [(k,RELATIONS[k]) for k in kinds]
    if any(e.get("uncertain") for e in indexes["edges"].values()):
        legends.append(("uncertain","Proposed / uncertain"))
    enc=model.get("encoding",{})
    legends.extend(("color",f"{enc['title']} · {c}",v) for c,v in enc.get("categories",{}).items())
    cols=max(1,int(width//215))
    header_lines=wrapped(model["title"],(width-20)/17)
    header=12+21*len(header_lines)
    col_width=width/cols
    legend_rows=[]
    for i in range(0,len(legends),cols):
        cells=[(item,wrapped(item[1],(col_width-60)/12)) for item in legends[i:i+cols]]
        legend_rows.append((cells, max(len(lines) for _,lines in cells)*15+8))
    total=header+height+(30 if legends else 0)+sum(h for _,h in legend_rows)+8
    width_mm=model.get("width_mm",160)
    root=ET.Element(f"{{{SVG}}}svg", {"width":n(width_mm)+"mm","height":n(total*width_mm/width)+"mm",
        "viewBox":f"0 0 {n(width)} {n(total)}","font-family":model.get("font","DejaVu Sans, sans-serif")})
    element(root,"title").text=model["title"]
    element(root,"metadata",id="ui-evidence").text=json.dumps(model,ensure_ascii=False)
    for i,line in enumerate(header_lines):
        text(root,8,20+21*i,line,17,font_weight="bold")
    canvas=element(root,"g",id="ui-canvas",transform=f"translate(0 {header})")
    regions=element(canvas,"g",id="ui-compartments")
    for row in indexes["compartments"].values():
        g=group(regions,row)
        element(g,"rect",x=row["x"],y=row["y"],width=row["w"],height=row["h"],
                fill="none",stroke="#879ba7",stroke_width=1.5)
        text(g,row["x"]+7,row["y"]+17,row["label"],12,SUBTLE,font_weight="bold")
    links=element(canvas,"g",id="ui-relations")
    labels=[]
    for row in indexes["edges"].values():
        g=group(links,row)
        start=indexes["nodes"][row["source"]]
        end=indexes["nodes"][row["target"]]
        mid=row.get("via",[])
        pts=[port(start,mid[0] if mid else center(end)),*mid,port(end,mid[-1] if mid else center(start))]
        check(all(math.dist(a,b)>0.1 for a,b in zip(pts,pts[1:])),f"{row['id']}: zero-length route segment")
        draw_edge(g,pts,row["kind"],row.get("uncertain",False))
        if row.get("label"):
            a,b=max(zip(pts,pts[1:]),key=lambda p:math.dist(*p))
            pos=row.get("label_at",[(a[0]+b[0])/2,(a[1]+b[1])/2-5])
            check(len(pos)==2 and all(map(numeric,pos)),f"{row['id']}: invalid label position")
            labels.append((row,pos))
    entities=element(canvas,"g",id="ui-entities")
    for row in indexes["nodes"].values():
        g=group(entities,row)
        x,y,w,h=(row[k] for k in ("x","y","w","h"))
        fill=enc.get("categories",{}).get(row.get("category"),LIGHT)
        element(g,"rect",x=x,y=y,width=w,height=h,rx=5,fill=fill,stroke=INK,stroke_width=1.5)
        # Choose a legible foreground even when data categories use saturated fills.
        rgb=[int(fill[i:i+2],16)/255 for i in (1,3,5)]
        lum=sum(k*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
                for v,k in zip(rgb,(.2126,.7152,.0722)))
        fg="#ffffff" if lum<.179 else "#101820"
        lines=wrapped(row["label"],(w-12)/14)
        check(17*len(lines)+15<=h, f"{row['id']}: expand node to fit label")
        baseline=y+(h-(17*len(lines)+13))/2+14
        for i,line in enumerate(lines):
            text(g,x+w/2,baseline+17*i,line,14,fg,"middle",font_weight="bold")
        text(g,x+w/2,baseline+17*(len(lines)-1)+14,row["kind"],10,fg,"middle")
    annotations=element(canvas,"g",id="ui-edge-labels")
    for row,pos in labels:
        text(annotations,*pos,row["label"],11,INK,"middle",data_edge=row["id"],
             data_evidence=" ".join(row["evidence"]))
    legend=element(root,"g",id="ui-legend")
    yy=header+height+17
    if legends:
        text(legend,8,yy,"Legend",12,SUBTLE,font_weight="bold")
    yy+=19
    for cells,row_h in legend_rows:
        for j,(item,lines) in enumerate(cells):
            x=8+j*col_width
            if item[0]=="color":
                element(legend,"rect",x=x+4,y=yy-7,width=18,height=12,fill=item[2],stroke=INK)
            else:
                k=item[0]
                draw_edge(legend,[(x+1,yy),(x+30,yy)],"associate" if k=="uncertain" else k,k=="uncertain")
            for i,line in enumerate(lines):
                text(legend,x+39,yy+4+15*i,line,12)
        yy+=row_h
    return ET.ElementTree(root)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",type=Path)
    cli.add_argument("svg",type=Path)
    cli.add_argument("--source-root",type=Path,help="Verify that referenced files and optional hashes match")
    args=cli.parse_args()
    model=json.loads(args.model.read_text(encoding="utf-8-sig"))
    tree=render(model,validate(model,args.source_root))
    args.svg.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=args.svg.parent,delete=False) as f:
        tmp=Path(f.name)
    try:
        tree.write(tmp,encoding="utf-8",xml_declaration=True)
        tmp.replace(args.svg)
    finally:
        tmp.unlink(missing_ok=True)


if __name__=="__main__":
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError) as exc:
        sys.exit(f"Cannot render model: {exc}")
