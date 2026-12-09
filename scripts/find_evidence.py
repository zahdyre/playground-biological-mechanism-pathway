"""Locate literal phrases in a PDF or UTF-8 source and report versioned candidates."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


def normalize(text):
    return " ".join(text.split())


def candidates(path, phrases, limit):
    if path.suffix.lower() == ".pdf":
        raw = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(path), "-"],
                             capture_output=True, check=True).stdout.decode("utf-8")
        pages = raw.split("\f")
        if pages and not pages[-1].strip():
            pages.pop()
    else:
        pages = [path.read_text(encoding="utf-8-sig")]
    findings = []
    for phrase in phrases:
        term = normalize(phrase)
        if not term:
            raise ValueError("Empty phrase")
        hits = []
        count = 0
        for number, page in enumerate(pages, 1):
            body = normalize(page)
            for match in re.finditer(re.escape(term), body, re.IGNORECASE):
                count += 1
                if len(hits) < limit:
                    hits.append({"page":number, "normalized_character":match.start(),
                                 "context":body[max(0,match.start()-100):match.end()+140]})
        findings.append({"phrase":phrase, "total":count, "candidates":hits})
    return {"source":path.name, "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "page_count":len(pages), "empty_text_pages":[i for i,v in enumerate(pages,1) if not v.strip()],
            "queries":findings}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("phrases", nargs="+")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.limit < 1:
        p.error("--limit must be positive")
    data = candidates(args.file, args.phrases, args.limit)
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
