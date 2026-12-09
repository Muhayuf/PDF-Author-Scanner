# PDF Author Scanner

Checks the document properties of online PDFs for exposed employee names, such as:

    Author: SURNAME Given/Role-Department/Unit/Company

Use it to audit files that you or your organisation publish, or that you are authorised to assess.

## Install

Requires Python 3.

    pip install requests pypdf cryptography

## Usage

Pass URLs directly (keep the quotes):

    python pdf_author_scan.py "https://example.com/file.pdf" "https://example.com/page.html"

Or list them in a text file, one per line (bullets are ignored):

    python pdf_author_scan.py -f urls.txt -o results.csv

| Option | Description | Default |
|---|---|---|
| `-f`, `--file` | Text file of URLs | none |
| `-o`, `--output` | CSV report path (overwritten on each run) | `results.csv` |
| `--delay` | Seconds to wait before each request | `1.0` |

## Output

CSV columns: `url`, `status`, `flag`, `author`, `xmp_creator`, `title`, `creator_app`, `producer`.

| Flag | Meaning |
|---|---|
| `NAME+ROLE` | Three or more slash-separated parts, likely a name with job title |
| `REVIEW` | Other text, check whether it identifies a person |
| `EMPTY` | No author in the properties or XMP metadata |

The flag is a pattern match only, so confirm findings by hand.

## Limitations

- For an HTML page, only PDFs linked directly on it are scanned. Links added by JavaScript are missed.
- Only links whose path ends in `.pdf` are picked up from a page.
- Files over 50 MB are skipped.
- PDFs that need a password to open cannot be read.
- Names inside the page text, comments or attachments are not checked.

## Fixing findings

Remove the metadata before publishing (in Acrobat, use **Sanitize Document**), then replace the published file and scan it again.

The CSV report contains personal data, so store and share it carefully.
