#!/usr/bin/env python3
"""Audit PDF properties (Author etc.) of online PDFs for exposed employee names.

Usage:
  python pdf_author_scan.py URL [URL ...]
  python pdf_author_scan.py -f urls.txt -o results.csv

An HTML page URL is also accepted: PDFs linked on that page are scanned (one level only).
Requires: pip install requests pypdf cryptography
"""
import argparse
import csv
import io
import re
import sys
import time
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse

import requests
from pypdf import PdfReader

MAX_BYTES = 50 * 1024 * 1024
HEADERS = {"User-Agent": "Mozilla/5.0 (PDF metadata audit)"}
FIELDS = ["url", "status", "flag", "author", "xmp_creator", "title", "creator_app", "producer"]


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.links.append(href.strip())


def fetch(session, url):
    with session.get(url, timeout=30, stream=True) as r:
        r.raise_for_status()
        data = bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("file larger than 50 MB")
        return bytes(data), r.headers.get("Content-Type", ""), r.url


def classify(author):
    if not author:
        return "EMPTY"
    # e.g. "SURNAME Given/Role-Dept/Unit/Company/SG"
    if re.match(r"^[^/]+(/[^/]+){2,}$", author):
        return "NAME+ROLE"
    return "REVIEW"  # may be a person, a username or a company name


def read_metadata(data):
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        reader.decrypt("")  # many PDFs only restrict editing
    info = reader.metadata or {}
    out = {
        "author": str(info.get("/Author", "") or "").strip(),
        "title": str(info.get("/Title", "") or "").strip(),
        "creator_app": str(info.get("/Creator", "") or "").strip(),
        "producer": str(info.get("/Producer", "") or "").strip(),
        "xmp_creator": "",
    }
    try:
        xmp = reader.xmp_metadata
        if xmp and xmp.dc_creator:
            out["xmp_creator"] = "; ".join(str(c) for c in xmp.dc_creator if c)
    except Exception:
        pass  # broken XMP should not hide the normal properties
    return out


def scan(session, url, seen, delay, follow=True):
    url = urldefrag(url)[0]
    if url in seen:
        return
    seen.add(url)
    time.sleep(delay)
    try:
        data, ctype, final_url = fetch(session, url)
        if b"%PDF-" in data[:1024]:
            meta = read_metadata(data)
            yield {"url": url, "status": "OK",
                   "flag": classify(meta["author"] or meta["xmp_creator"]), **meta}
        elif "html" in ctype.lower() and follow:
            parser = LinkParser()
            parser.feed(data.decode("utf-8", errors="replace"))
            pdfs = [urljoin(final_url, h) for h in parser.links]
            pdfs = [p for p in pdfs if urlparse(p).path.lower().endswith(".pdf")]
            if not pdfs:
                yield {"url": url, "status": "HTML page, no PDF links found"}
            for pdf in pdfs:
                yield from scan(session, pdf, seen, delay, follow=False)
        else:
            yield {"url": url, "status": "not a PDF"}
    except Exception as e:
        yield {"url": url, "status": f"ERROR: {e}"}


def safe_cell(value):
    # stop spreadsheet formula injection from untrusted metadata
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def load_urls(args):
    lines = list(args.urls)
    if args.file:
        with open(args.file, encoding="utf-8-sig") as f:
            lines += f.readlines()
    urls = []
    for line in lines:
        line = line.strip().lstrip("*-• ").strip()  # tolerate bullet lists
        if line.startswith(("http://", "https://")):
            urls.append(line.replace(" ", "%20"))
    return urls


def main():
    ap = argparse.ArgumentParser(description="Scan online PDF properties")
    ap.add_argument("urls", nargs="*", help="PDF or page URLs")
    ap.add_argument("-f", "--file", help="txt file, one URL per line")
    ap.add_argument("-o", "--output", default="results.csv")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    args = ap.parse_args()

    urls = load_urls(args)
    if not urls:
        sys.exit("No URLs given. Pass them directly or use -f urls.txt")

    session = requests.Session()
    session.headers.update(HEADERS)
    seen, count = set(), 0
    with open(args.output, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for url in urls:
            for row in scan(session, url, seen, args.delay):
                writer.writerow({k: safe_cell(row.get(k, "")) for k in FIELDS})
                f.flush()
                count += 1
                print(f"\n{row['url']}\n  status: {row['status']}")
                if row["status"] == "OK":
                    shown = row["author"] or row["xmp_creator"] or "-"
                    print(f"  Author: {ascii(shown)[1:-1]}  [{row['flag']}]")
    print(f"\n{count} result(s) saved to {args.output}")


if __name__ == "__main__":
    main()
