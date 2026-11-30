

# #!/usr/bin/env python3
# """
# Extract structured data (header fields, tables, free text) from bank-related
# PDFs / images using an OpenAI-compatible VLM endpoint (e.g. vLLM + Qwen).

# Setup:
#     pip install openai pymupdf beautifulsoup4 python-dotenv

#     # .env  (do NOT commit this file)
#     VLM_API_ENDPOINT=https://prod-vllm-2.kriyam.ai/v1
#     VLM_API_TOKEN=<your token>
#     VLM_MODEL_NAME=Qwen/Qwen3.5-4B

# Usage:
#     python extraction.py statement.pdf
#     python extract_statement.py scan.png
#     python extract_statement.py a.pdf b.png          # several files also work

# Output per input file (extracted/<name>/):
#     result.json   full structured output (pages, fields, tables, validation)
#     report.html   human-readable report, tables rendered as HTML
#     *.csv         one CSV per table (continuation tables merged across pages)
# """
# import argparse
# import base64
# import csv
# import html
# import json
# import os
# import re
# import sys
# from pathlib import Path

# import fitz  # PyMuPDF
# from bs4 import BeautifulSoup
# from dotenv import load_dotenv
# from openai import OpenAI

# OUT_DIR = Path("extracted")   # results are written here
# DPI = 170                     # PDF page render resolution
# USE_TEXT_HINT = True          # pass the PDF text layer to the model as a hint

# IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
# MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
#         ".webp": "image/webp", ".bmp": "image/bmp",
#         ".tif": "image/tiff", ".tiff": "image/tiff"}

# SYSTEM_PROMPT = (
#     "You are a precise document-extraction engine for bank documents. "
#     "You transcribe exactly what is printed. Never invent, correct, or "
#     "calculate values. Keep numbers, dates, signs (-) and commas exactly as "
#     "shown. Black boxes are redactions: write [REDACTED] for them. "
#     "Return ONLY one valid JSON object, no markdown fences, no commentary."
# )

# USER_PROMPT = """Extract everything from this page of a bank document.

# Return JSON with exactly this shape:
# {
#   "document_type": "bank_statement | cheque | invoice | other",
#   "language_notes": "",
#   "fields": [{"label": "ACCOUNT TYPE", "value": "Current"}],
#   "tables": [
#     {"title": "short title or empty string",
#      "html": "<table><thead><tr><th>..</th></tr></thead><tbody><tr><td>..</td></tr></tbody></table>"}
#   ],
#   "other_text": "headings, notes, disclaimers, footers not captured above (include non-English text as printed)"
# }

# Rules:
# - Every label/value pair (bank name, account holder, IBAN, period, opening/closing balance, currency, address, page number...) goes in "fields", in reading order.
# - Every table goes in "tables" as clean HTML with <thead>/<tbody>. One <tr> per row, every row has the same number of cells. Keep header text exactly (e.g. "Amount (Incl. VAT)"). Empty cell = empty <td></td>.
# - Include ALL rows. Do not summarise or skip rows.
# - Put anything else readable in "other_text"."""

# TEXT_HINT = """

# For reference, this is the raw text layer of the same page (may be in wrong
# order, use it to double-check digits and spelling, the image is the source
# of truth for layout):
# <<<
# {text}
# >>>"""


# # ----------------------------------------------------------------- rendering
# def load_pages(path: Path, dpi: int, use_text: bool):
#     """Yield (page_no, png/jpg bytes, mime, text_layer_or_None)."""
#     ext = path.suffix.lower()
#     if ext == ".pdf":
#         doc = fitz.open(path)
#         for i, page in enumerate(doc, start=1):
#             img = page.get_pixmap(dpi=dpi).tobytes("png")
#             text = page.get_text("text").strip() if use_text else None
#             if text is not None and len(text) < 30:
#                 text = None  # scanned page, no useful text layer
#             yield i, img, "image/png", text
#     elif ext in IMAGE_EXTS:
#         yield 1, path.read_bytes(), MIME[ext], None
#     else:
#         raise ValueError(f"Unsupported file type: {path}")


# # ----------------------------------------------------------------- VLM call
# def parse_json_loose(raw: str) -> dict:
#     raw = raw.strip()
#     raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
#     try:
#         return json.loads(raw)
#     except json.JSONDecodeError:
#         s, e = raw.find("{"), raw.rfind("}")
#         if s != -1 and e > s:
#             return json.loads(raw[s:e + 1])
#         raise


# def call_vlm(client, model, img: bytes, mime: str, text: str | None,
#              retries: int = 3) -> dict:
#     data_url = f"data:{mime};base64,{base64.b64encode(img).decode()}"
#     prompt = USER_PROMPT + (TEXT_HINT.format(text=text[:12000]) if text else "")
#     messages = [
#         {"role": "system", "content": SYSTEM_PROMPT},
#         {"role": "user", "content": [
#             {"type": "image_url", "image_url": {"url": data_url}},
#             {"type": "text", "text": prompt},
#         ]},
#     ]
#     last_err = None
#     for attempt in range(1, retries + 1):
#         try:
#             resp = client.chat.completions.create(
#                 model=model,
#                 messages=messages,
#                 temperature=0,
#                 max_tokens=8192,
#                 response_format={"type": "json_object"},
#                 # Qwen3.x: turn off thinking so output is pure JSON
#                 extra_body={"chat_template_kwargs": {"enable_thinking": False}},
#             )
#             return parse_json_loose(resp.choices[0].message.content)
#         except Exception as exc:  # network, JSON, server errors
#             last_err = exc
#             print(f"    attempt {attempt}/{retries} failed: {exc}", file=sys.stderr)
#     raise RuntimeError(f"VLM extraction failed: {last_err}")


# # ----------------------------------------------------------- table handling
# def html_table_to_rows(table_html: str):
#     soup = BeautifulSoup(table_html or "", "html.parser")
#     table = soup.find("table")
#     if not table:
#         return [], []
#     rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
#             for tr in table.find_all("tr")]
#     rows = [r for r in rows if any(r)]
#     if not rows:
#         return [], []
#     has_thead = table.find("thead") is not None
#     columns = rows[0] if has_thead or table.find("th") else [f"col{i+1}" for i in range(len(rows[0]))]
#     body = rows[1:] if (has_thead or table.find("th")) else rows
#     width = len(columns)
#     body = [(r + [""] * width)[:width] for r in body]  # normalise width
#     return columns, body


# def to_number(s: str):
#     s = re.sub(r"[^\d.\-]", "", s or "")
#     try:
#         return float(s)
#     except ValueError:
#         return None


# def validate_running_balance(columns, rows):
#     """For statement tables: previous balance + amount == balance."""
#     low = [c.lower() for c in columns]
#     amt_i = next((i for i, c in enumerate(low) if "amount" in c), None)
#     bal_i = next((i for i, c in enumerate(low) if "balance" in c), None)
#     if amt_i is None or bal_i is None:
#         return []
#     issues, prev = [], None
#     for n, r in enumerate(rows, start=1):
#         amt, bal = to_number(r[amt_i]), to_number(r[bal_i])
#         if prev is not None and amt is not None and bal is not None:
#             if abs(prev + amt - bal) > 0.011:
#                 issues.append({"row": n, "expected_balance": round(prev + amt, 2),
#                                "found_balance": bal, "row_data": r})
#         if bal is not None:
#             prev = bal
#     return issues


# def merge_continuations(tables):
#     """Merge tables with identical columns that appear on consecutive pages."""
#     merged = []
#     for t in tables:
#         if merged and merged[-1]["columns"] == t["columns"]:
#             merged[-1]["rows"].extend(t["rows"])
#             merged[-1]["pages"].append(t["page"])
#         else:
#             merged.append({"title": t["title"], "columns": t["columns"],
#                            "rows": list(t["rows"]), "pages": [t["page"]]})
#     return merged


# # ------------------------------------------------------------------ output
# def table_to_html(columns, rows):
#     head = "".join(f"<th>{html.escape(c)}</th>" for c in columns)
#     body = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
#                    for r in rows)
#     return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


# def write_report(out_dir: Path, name: str, result: dict):
#     css = ("body{font:14px system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem}"
#            "table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}"
#            "th,td{border:1px solid #ccc;padding:4px 8px;text-align:left}"
#            "th{background:#f3f0ff}dl{display:grid;grid-template-columns:220px 1fr;gap:2px 12px}"
#            "dt{color:#666}.warn{background:#fff4e5;padding:.5rem 1rem;border-left:4px solid #f90}")
#     parts = [f"<!doctype html><meta charset='utf-8'><title>{html.escape(name)}</title><style>{css}</style>",
#              f"<h1>{html.escape(name)}</h1>"]
#     for p in result["pages"]:
#         parts.append(f"<h2>Page {p['page']} <small>({html.escape(str(p.get('document_type','')))})</small></h2>")
#         if p.get("fields"):
#             parts.append("<dl>" + "".join(
#                 f"<dt>{html.escape(str(f.get('label','')))}</dt><dd>{html.escape(str(f.get('value','')))}</dd>"
#                 for f in p["fields"]) + "</dl>")
#         for t in p["tables"]:
#             if t["title"]:
#                 parts.append(f"<h3>{html.escape(t['title'])}</h3>")
#             parts.append(table_to_html(t["columns"], t["rows"]))
#         if p.get("other_text"):
#             parts.append(f"<pre>{html.escape(str(p['other_text']))}</pre>")
#     if result["validation"]:
#         parts.append("<h2>Validation warnings</h2><div class='warn'><pre>"
#                      + html.escape(json.dumps(result["validation"], indent=2)) + "</pre></div>")
#     (out_dir / "report.html").write_text("\n".join(parts), encoding="utf-8")


# def process_file(client, model, path: Path, out_root: Path, dpi: int, use_text: bool):
#     print(f"\n== {path.name}")
#     out_dir = out_root / path.stem
#     out_dir.mkdir(parents=True, exist_ok=True)

#     pages, all_tables, validation = [], [], []
#     for page_no, img, mime, text in load_pages(path, dpi, use_text):
#         print(f"  page {page_no} ({'image+text' if text else 'image only'}) ...")
#         try:
#             data = call_vlm(client, model, img, mime, text)
#         except RuntimeError as exc:
#             pages.append({"page": page_no, "error": str(exc), "fields": [],
#                           "tables": [], "other_text": ""})
#             continue

#         tables = []
#         for t in data.get("tables") or []:
#             columns, rows = html_table_to_rows(t.get("html", ""))
#             if not columns:
#                 continue
#             tables.append({"title": t.get("title", ""), "page": page_no,
#                            "columns": columns, "rows": rows})
#             for issue in validate_running_balance(columns, rows):
#                 validation.append({"page": page_no, **issue})
#         all_tables.extend(tables)
#         pages.append({"page": page_no,
#                       "document_type": data.get("document_type"),
#                       "fields": data.get("fields") or [],
#                       "tables": tables,
#                       "other_text": data.get("other_text", "")})

#     merged = merge_continuations(all_tables)
#     result = {"source_file": path.name, "pages": pages,
#               "merged_tables": merged, "validation": validation}
#     (out_dir / "result.json").write_text(
#         json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
#     for i, t in enumerate(merged, start=1):
#         with open(out_dir / f"table_{i}.csv", "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(t["columns"])
#             w.writerows(t["rows"])
#     write_report(out_dir, path.name, result)
#     print(f"  -> {out_dir}  ({len(merged)} tables, {len(validation)} balance warnings)")


# def main():
#     load_dotenv()
#     ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
#     ap.add_argument("files", nargs="+", type=Path, help="input PDF(s) or image(s)")
#     args = ap.parse_args()

#     endpoint = os.getenv("VLM_API_ENDPOINT")
#     token = os.getenv("VLM_API_TOKEN")
#     model = os.getenv("VLM_MODEL_NAME")
#     if not (endpoint and token and model):
#         sys.exit("Set VLM_API_ENDPOINT, VLM_API_TOKEN, VLM_MODEL_NAME in your .env")

#     client = OpenAI(base_url=endpoint, api_key=token, timeout=300)
#     for f in args.files:
#         process_file(client, model, f, OUT_DIR, DPI, USE_TEXT_HINT)


# if __name__ == "__main__":
#     main()


# masked informationw will not retruning above code 

#!/usr/bin/env python3
"""
Extract structured data (header fields, tables, free text) from bank-related
PDFs / images using an OpenAI-compatible VLM endpoint (e.g. vLLM + Qwen).

Setup:
    pip install openai pymupdf beautifulsoup4 python-dotenv

    # .env  (do NOT commit this file)
    VLM_API_ENDPOINT=https://prod-vllm-2.kriyam.ai/v1
    VLM_API_TOKEN=<your token>
    VLM_MODEL_NAME=Qwen/Qwen3.5-4B

Usage:
    python extract_statement.py statement.pdf
    python extract_statement.py scan.png
    python extract_statement.py a.pdf b.png          # several files also work

Output per input file (extracted/<name>/):
    result.json   full structured output (pages, fields, tables, validation)
    report.html   human-readable report, tables rendered as HTML
    *.csv         one CSV per table (continuation tables merged across pages)
"""
import argparse
import base64
import csv
import html
import json
import os
import re
import sys
from pathlib import Path

import fitz  # PyMuPDF
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

OUT_DIR = Path("extracted")   # results are written here
DPI = 170                     # PDF page render resolution
USE_TEXT_HINT = True          # pass the PDF text layer to the model as a hint

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".bmp": "image/bmp",
        ".tif": "image/tiff", ".tiff": "image/tiff"}

SYSTEM_PROMPT = (
    "You are a precise document-extraction engine for bank documents. "
    "You transcribe exactly what is printed. Never invent, correct, or "
    "calculate values. Keep numbers, dates, signs (-) and commas exactly as "
    "shown. Only extract what is visibly readable in the image. Black boxes "
    "are redactions: if a value is hidden, or only partly visible, behind a "
    "black box, set its value to an empty string \"\". Never guess it and never "
    "infer it from other text on the page. "
    "Return ONLY one valid JSON object, no markdown fences, no commentary."
)

USER_PROMPT = """Extract everything from this page of a bank document.

Return JSON with exactly this shape:
{
  "document_type": "bank_statement | cheque | invoice | other",
  "language_notes": "",
  "fields": [{"label": "ACCOUNT TYPE", "value": "Current"}],
  "tables": [
    {"title": "short title or empty string",
     "html": "<table><thead><tr><th>..</th></tr></thead><tbody><tr><td>..</td></tr></tbody></table>"}
  ],
  "other_text": "headings, notes, disclaimers, footers not captured above (include non-English text as printed)"
}

Rules:
- If a label is visible but its value is covered by a black box, keep the label and use "" as the value. Do not output labels or values that are not visible.
- Every label/value pair (bank name, account holder, IBAN, period, opening/closing balance, currency, address, page number...) goes in "fields", in reading order.
- Every table goes in "tables" as clean HTML with <thead>/<tbody>. One <tr> per row, every row has the same number of cells. Keep header text exactly (e.g. "Amount (Incl. VAT)"). Empty cell = empty <td></td>.
- Include ALL rows. Do not summarise or skip rows.
- Put anything else readable in "other_text"."""

TEXT_HINT = """

For reference, this is the raw text layer of the same page (may be in wrong
order, use it to double-check digits and spelling, the image is the source
of truth for layout):
<<<
{text}
>>>"""


# ----------------------------------------------------------------- rendering
def is_masked(pix, x0, y0, x1, y1) -> bool:
    """True if the word's box is (almost) entirely pure black in the render,
    i.e. a redaction bar drawn over it."""
    hits = total = 0
    for i in range(5):
        for j in range(3):
            x = int(x0 + (x1 - x0) * (i + 0.5) / 5)
            y = int(y0 + (y1 - y0) * (j + 0.5) / 3)
            if 0 <= x < pix.width and 0 <= y < pix.height:
                total += 1
                if max(pix.pixel(x, y)[:3]) < 20:
                    hits += 1
    return total > 0 and hits / total >= 0.9


def visible_text(page, pix, dpi: int) -> str:
    """Text layer minus any words hidden under black redaction boxes.
    Redacted PDFs often keep the hidden text underneath the box."""
    scale = dpi / 72
    lines = {}
    for x0, y0, x1, y1, word, block, line, _ in page.get_text("words"):
        if is_masked(pix, x0 * scale, y0 * scale, x1 * scale, y1 * scale):
            continue
        lines.setdefault((block, line), []).append(word)
    return "\n".join(" ".join(ws) for ws in lines.values())


def load_pages(path: Path, dpi: int, use_text: bool):
    """Yield (page_no, png/jpg bytes, mime, text_layer_or_None)."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        doc = fitz.open(path)
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=dpi)
            img = pix.tobytes("png")
            text = visible_text(page, pix, dpi).strip() if use_text else None
            if text is not None and len(text) < 30:
                text = None  # scanned page, no useful text layer
            yield i, img, "image/png", text
    elif ext in IMAGE_EXTS:
        yield 1, path.read_bytes(), MIME[ext], None
    else:
        raise ValueError(f"Unsupported file type: {path}")


# ----------------------------------------------------------------- VLM call
def parse_json_loose(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        s, e = raw.find("{"), raw.rfind("}")
        if s != -1 and e > s:
            return json.loads(raw[s:e + 1])
        raise


def call_vlm(client, model, img: bytes, mime: str, text: str | None,
             retries: int = 3) -> dict:
    data_url = f"data:{mime};base64,{base64.b64encode(img).decode()}"
    prompt = USER_PROMPT + (TEXT_HINT.format(text=text[:12000]) if text else "")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": data_url}},
            {"type": "text", "text": prompt},
        ]},
    ]
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0,
                max_tokens=8192,
                response_format={"type": "json_object"},
                # Qwen3.x: turn off thinking so output is pure JSON
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
            return parse_json_loose(resp.choices[0].message.content)
        except Exception as exc:  # network, JSON, server errors
            last_err = exc
            print(f"    attempt {attempt}/{retries} failed: {exc}", file=sys.stderr)
    raise RuntimeError(f"VLM extraction failed: {last_err}")


# ----------------------------------------------------------- table handling
def html_table_to_rows(table_html: str):
    soup = BeautifulSoup(table_html or "", "html.parser")
    table = soup.find("table")
    if not table:
        return [], []
    rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            for tr in table.find_all("tr")]
    rows = [r for r in rows if any(r)]
    if not rows:
        return [], []
    has_thead = table.find("thead") is not None
    columns = rows[0] if has_thead or table.find("th") else [f"col{i+1}" for i in range(len(rows[0]))]
    body = rows[1:] if (has_thead or table.find("th")) else rows
    width = len(columns)
    body = [(r + [""] * width)[:width] for r in body]  # normalise width
    return columns, body


def to_number(s: str):
    s = re.sub(r"[^\d.\-]", "", s or "")
    try:
        return float(s)
    except ValueError:
        return None


def validate_running_balance(columns, rows):
    """For statement tables: previous balance + amount == balance."""
    low = [c.lower() for c in columns]
    amt_i = next((i for i, c in enumerate(low) if "amount" in c), None)
    bal_i = next((i for i, c in enumerate(low) if "balance" in c), None)
    if amt_i is None or bal_i is None:
        return []
    issues, prev = [], None
    for n, r in enumerate(rows, start=1):
        amt, bal = to_number(r[amt_i]), to_number(r[bal_i])
        if prev is not None and amt is not None and bal is not None:
            if abs(prev + amt - bal) > 0.011:
                issues.append({"row": n, "expected_balance": round(prev + amt, 2),
                               "found_balance": bal, "row_data": r})
        if bal is not None:
            prev = bal
    return issues


def merge_continuations(tables):
    """Merge tables with identical columns that appear on consecutive pages."""
    merged = []
    for t in tables:
        if merged and merged[-1]["columns"] == t["columns"]:
            merged[-1]["rows"].extend(t["rows"])
            merged[-1]["pages"].append(t["page"])
        else:
            merged.append({"title": t["title"], "columns": t["columns"],
                           "rows": list(t["rows"]), "pages": [t["page"]]})
    return merged


# ------------------------------------------------------------------ output
def table_to_html(columns, rows):
    head = "".join(f"<th>{html.escape(c)}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
                   for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def write_report(out_dir: Path, name: str, result: dict):
    css = ("body{font:14px system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem}"
           "table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}"
           "th,td{border:1px solid #ccc;padding:4px 8px;text-align:left}"
           "th{background:#f3f0ff}dl{display:grid;grid-template-columns:220px 1fr;gap:2px 12px}"
           "dt{color:#666}.warn{background:#fff4e5;padding:.5rem 1rem;border-left:4px solid #f90}")
    parts = [f"<!doctype html><meta charset='utf-8'><title>{html.escape(name)}</title><style>{css}</style>",
             f"<h1>{html.escape(name)}</h1>"]
    for p in result["pages"]:
        parts.append(f"<h2>Page {p['page']} <small>({html.escape(str(p.get('document_type','')))})</small></h2>")
        if p.get("fields"):
            parts.append("<dl>" + "".join(
                f"<dt>{html.escape(str(f.get('label','')))}</dt><dd>{html.escape(str(f.get('value','')))}</dd>"
                for f in p["fields"]) + "</dl>")
        for t in p["tables"]:
            if t["title"]:
                parts.append(f"<h3>{html.escape(t['title'])}</h3>")
            parts.append(table_to_html(t["columns"], t["rows"]))
        if p.get("other_text"):
            parts.append(f"<pre>{html.escape(str(p['other_text']))}</pre>")
    if result["validation"]:
        parts.append("<h2>Validation warnings</h2><div class='warn'><pre>"
                     + html.escape(json.dumps(result["validation"], indent=2)) + "</pre></div>")
    (out_dir / "report.html").write_text("\n".join(parts), encoding="utf-8")


def process_file(client, model, path: Path, out_root: Path, dpi: int, use_text: bool):
    print(f"\n== {path.name}")
    out_dir = out_root / path.stem
    out_dir.mkdir(parents=True, exist_ok=True)

    pages, all_tables, validation = [], [], []
    for page_no, img, mime, text in load_pages(path, dpi, use_text):
        print(f"  page {page_no} ({'image+text' if text else 'image only'}) ...")
        try:
            data = call_vlm(client, model, img, mime, text)
        except RuntimeError as exc:
            pages.append({"page": page_no, "error": str(exc), "fields": [],
                          "tables": [], "other_text": ""})
            continue

        tables = []
        for t in data.get("tables") or []:
            columns, rows = html_table_to_rows(t.get("html", ""))
            if not columns:
                continue
            tables.append({"title": t.get("title", ""), "page": page_no,
                           "columns": columns, "rows": rows})
            for issue in validate_running_balance(columns, rows):
                validation.append({"page": page_no, **issue})
        all_tables.extend(tables)
        pages.append({"page": page_no,
                      "document_type": data.get("document_type"),
                      "fields": data.get("fields") or [],
                      "tables": tables,
                      "other_text": data.get("other_text", "")})

    merged = merge_continuations(all_tables)
    result = {"source_file": path.name, "pages": pages,
              "merged_tables": merged, "validation": validation}
    (out_dir / "result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    for i, t in enumerate(merged, start=1):
        with open(out_dir / f"table_{i}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(t["columns"])
            w.writerows(t["rows"])
    write_report(out_dir, path.name, result)
    print(f"  -> {out_dir}  ({len(merged)} tables, {len(validation)} balance warnings)")


def main():
    load_dotenv()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path, help="input PDF(s) or image(s)")
    args = ap.parse_args()

    endpoint = os.getenv("VLM_API_ENDPOINT")
    token = os.getenv("VLM_API_TOKEN")
    model = os.getenv("VLM_MODEL_NAME")
    if not (endpoint and token and model):
        sys.exit("Set VLM_API_ENDPOINT, VLM_API_TOKEN, VLM_MODEL_NAME in your .env")

    client = OpenAI(base_url=endpoint, api_key=token, timeout=300)
    for f in args.files:
        process_file(client, model, f, OUT_DIR, DPI, USE_TEXT_HINT)


if __name__ == "__main__":
    main()