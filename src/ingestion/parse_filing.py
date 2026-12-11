# import json
# from pathlib import Path
# import pdfplumber

# RAW_DIR = Path("data/raw")
# OUTPUT_JSONL = Path("data/processed/parsed_pages.jsonl")

# DOC_CONFIG = [
#     {
#         "filename": "borrower_financial_statements.pdf",
#         "borrower": "CNRL", # <-- Keep your exact borrower name
#         "fiscal_year": "2025",
#         "doc_type": "financial_statements",
#     },
#     {
#         "filename": "borrower_mda.pdf",
#         "borrower": "CNRL", #-- Keep your exact borrower name
#         "fiscal_year": "2025",
#         "doc_type": "mda",
#     },
# ]

# def table_to_markdown(table: list[list[str | None]]) -> str:
#     """Convert a pdfplumber table grid into clean Markdown format."""
#     cleaned_rows = []
#     for row in table:
#         cleaned = [
#             (cell.replace("\n", " ").strip() if cell else "")
#             for cell in row
#         ]
#         if any(cleaned):
#             cleaned_rows.append(cleaned)

#     if len(cleaned_rows) < 2:
#         return ""

#     header_row = cleaned_rows.__getitem__(0)
#     header = "| " + " | ".join(header_row) + " |"
#     separator = "| " + " | ".join(["---"] * len(header_row)) + " |"
#     body = ["| " + " | ".join(r) + " |" for r in cleaned_rows[1:]]
#     return "\n".join([header, separator] + body)

# def words_to_lines(words: list[dict], y_tolerance: float = 4.0) -> str:
#     """Group extracted word dicts back into readable lines top-to-bottom."""
#     if not words:
#         return ""
#     sorted_words = sorted(words, key=lambda w: (round(w["top"] / y_tolerance), w["x0"]))
#     lines = []
#     current_line = []
#     current_y = None

#     for w in sorted_words:
#         wy = round(w["top"] / y_tolerance)
#         if current_y is None or wy == current_y:
#             current_line.append(w["text"])
#             current_y = wy
#         else:
#             lines.append(" ".join(current_line))
#             current_line = [w["text"]]
#             current_y = wy
#     if current_line:
#         lines.append(" ".join(current_line))
#     return "\n".join(lines)

# def parse_single_pdf(
#     pdf_path: Path,
#     borrower: str,
#     fiscal_year: str,
#     doc_type: str,
#     max_pages: int | None = None,
# ) -> list[dict]:
#     """Single-pass extraction avoiding pdfplumber crop/filter stream errors."""
#     records = []
#     with pdfplumber.open(pdf_path) as pdf:
#         total_pages = len(pdf.pages)
#         limit = min(total_pages, max_pages) if max_pages else total_pages
#         print(f"[{borrower} | {doc_type}] Parsing {limit} of {total_pages} pages...")

#         for idx in range(limit):
#             page = pdf.pages[idx]
#             page_num = idx + 1

#             # Single-pass extraction of tables and word coordinates
#             found_tables = page.find_tables() or []
#             found_tables.sort(key=lambda t: t.bbox.__getitem__(1))
#             all_words = page.extract_words() or []

#             table_bboxes = [t.bbox for t in found_tables]

#             # Helper to check if a word lies inside any table bounding box
#             def in_any_table(w: dict) -> bool:
#                 mid_x = (w["x0"] + w["x1"]) / 2
#                 mid_y = (w["top"] + w["bottom"]) / 2
#                 for (bx0, btop, bx1, bbottom) in table_bboxes:
#                     if (bx0 - 2) <= mid_x <= (bx1 + 2) and (btop - 2) <= mid_y <= (bbottom + 2):
#                         return True
#                 return False

#             non_table_words = [w for w in all_words if not in_any_table(w)]
#             narrative_text = words_to_lines(non_table_words)

#             structured_tables = []
#             #prev_table_bottom = 0.0 #Track where the previous table ended to avoid overlapping titles

#             for tbl_idx, tbl_obj in enumerate(found_tables, start=1):
#                 md_table = table_to_markdown(tbl_obj.extract())
#                 if not md_table:
#                     continue

#                 bx0, t_top, bx1, t_bottom = tbl_obj.bbox

#                 # Only look between the bottom of the previous table and the top of the current table for title words
#                 #search_ceiling = max (prev_table_bottom + 2, t_top-80)

#                 title_words = [
#                     w for w in non_table_words
#                     # if search_ceiling <= w["top"] and w["bottom"] <= (t_top + 2)
#                     if (t_top - 45) <= w["bottom"] <= (t_top +2)
#                     and (bx0 - 15 ) <= ((w["x0"] + w["x1"]) / 2) <= (bx1 + 15)
#                 ]
#                 local_title = words_to_lines(title_words).replace("\n", " | ")

#                 structured_tables.append({
#                     "table_index": tbl_idx,
#                     "title_context": local_title,
#                     "markdown": md_table,
#                 })

#                 #Update ceiling for the next table on this page
#                 prev_table_bottom = t_bottom

#             records.append({
#                 "chunk_id": f"{borrower}_{fiscal_year}_{doc_type}_p{page_num:03d}",
#                 "borrower": borrower,
#                 "fiscal_year": fiscal_year,
#                 "source_file": pdf_path.name,
#                 "doc_type": doc_type,
#                 "page_number": page_num,
#                 "has_table": len(structured_tables) > 0,
#                 "table_count": len(structured_tables),
#                 "narrative_text": narrative_text,
#                 "tables": structured_tables,
#             })

#     return records

# if __name__ == "__main__":
#     OUTPUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
#     all_records = []

#     for item in DOC_CONFIG:
#         pdf_path = RAW_DIR / item["filename"]
#         if not pdf_path.exists():
#             print(f"Warning: {pdf_path} not found. Skipping.")
#             continue

#         records = parse_single_pdf(
#             pdf_path=pdf_path,
#             borrower=item["borrower"],
#             fiscal_year=item["fiscal_year"],
#             doc_type=item["doc_type"],
#             max_pages=None,
#         )
#         all_records.extend(records)

#     with open(OUTPUT_JSONL, "w", encoding="utf-8") as f:
#         for rec in all_records:
#             f.write(json.dumps(rec, ensure_ascii=False) + "\n")

#     print(f"\nDone! Saved {len(all_records)} pages to {OUTPUT_JSONL}")

# import json
# from pathlib import Path
# from pydoc import doc
# from unittest import result
# from annotated_types import doc
# from docling.document_converter import DocumentConverter

# RAW_DIR = Path("data/raw")
# OUTPUT_JSONL = Path("data/processed/parsed_pages.jsonl")

# DOC_CONFIG = [
#     {
#         "filename": "borrower_financial_statements.pdf",
#         "borrower": "CNRL", # <-- Keep your exact borrower name
#         "fiscal_year": "2025",
#         "doc_type": "financial_statements",
#     },
#     {
#         "filename": "borrower_mda.pdf",
#         "borrower": "CNRL", # <-- Keep your exact borrower name
#         "fiscal_year": "2025",
#         "doc_type": "mda",
#     },
# ]

# def parse_single_pdf_docling(
#     converter: DocumentConverter,
#     pdf_path: Path,
#     borrower: str,
#     fiscal_year: str,
#     doc_type: str,
# ) -> list[dict]:
#     """Use Docling layout AI to extract pages in true reading order with uncut table titles."""
#     print(f"[{borrower} | {doc_type}] Running Docling layout extraction on {pdf_path.name}...")
#     result = converter.convert(str(pdf_path))
#     doc = result.document

#     records = []
#     # Export page-by-page Markdown in true reading order
#     for page_num in sorted(doc.pages.keys()):
#         page_md = doc.export_to_markdown(page_no=page_num).strip()
#         has_table = "|" in page_md and "---" in page_md

#         records.append({
#             "chunk_id": f"{borrower}_{fiscal_year}_{doc_type}_p{page_num:03d}",
#             "borrower": borrower,
#             "fiscal_year": fiscal_year,
#             "source_file": pdf_path.name,
#             "doc_type": doc_type,
#             "page_number": page_num,
#             "has_table": has_table,
#             "text": page_md,
#         })

#     return records

# if __name__ == "__main__":
#     OUTPUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
#     converter = DocumentConverter()
#     all_records = []

#     for item in DOC_CONFIG:
#         pdf_path = RAW_DIR / item["filename"]
#         if not pdf_path.exists():
#             print(f"Warning: {pdf_path} not found. Skipping.")
#             continue

#         records = parse_single_pdf_docling(
#         converter=converter,
#         pdf_path=pdf_path,
#         borrower=item["borrower"],
#         fiscal_year=item["fiscal_year"],
#         doc_type=item["doc_type"],
#         )
#         all_records.extend(records)

#     with open(OUTPUT_JSONL, "w", encoding="utf-8") as f:
#         for rec in all_records:
#             f.write(json.dumps(rec, ensure_ascii=False) + "\n")

#     print(f"\nDone! Saved {len(all_records)} layout-parsed pages to {OUTPUT_JSONL}")

import json
from pathlib import Path
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

RAW_DIR = Path("data/raw")
OUTPUT_JSONL = Path("data/processed/parsed_pages.jsonl")


def build_docling_converter() -> DocumentConverter:
    """Initialize Docling with do_ocr=False per MRM controls for native digital PDFs."""
    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = False
    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )


def discover_filings(raw_dir: Path) -> list[dict]:
    """Scan data/raw/<borrower>/<fiscal_year>_<doc_type>.pdf automatically."""
    filings = []
    for pdf_path in sorted(raw_dir.glob("*/*.pdf")):
        borrower = pdf_path.parent.name.upper()
        stem_parts = pdf_path.stem.split("_", 1)
        if len(stem_parts) != 2 or not stem_parts[0].isdigit():
            print(f"Skipping {pdf_path}: expected filename '<year>_<doc_type>.pdf'")
            continue
        fiscal_year, doc_type = stem_parts[0], stem_parts[1].lower()
        filings.append({
            "pdf_path": pdf_path,
            "borrower": borrower,
            "fiscal_year": fiscal_year,
            "doc_type": doc_type,
        })
    return filings


def parse_single_pdf_docling(
    converter: DocumentConverter,
    pdf_path: Path,
    borrower: str,
    fiscal_year: str,
    doc_type: str,
) -> list[dict]:
    """Use Docling layout AI to extract pages in true reading order with uncut table titles."""
    print(f"[{borrower} | {doc_type}] Running Docling layout extraction on {pdf_path.name}...")
    result = converter.convert(str(pdf_path))
    doc = result.document

    records = []
    for page_num in sorted(doc.pages.keys()):
        page_md = doc.export_to_markdown(page_no=page_num).strip()
        has_table = "|" in page_md and "---" in page_md

        records.append({
            "chunk_id": f"{borrower}_{fiscal_year}_{doc_type}_p{page_num:03d}",
            "borrower": borrower,
            "fiscal_year": fiscal_year,
            "source_file": pdf_path.name,
            "doc_type": doc_type,
            "page_number": page_num,
            "has_table": has_table,
            "text": page_md,
        })

    return records


if __name__ == "__main__":
    OUTPUT_JSONL.parent.mkdir(parents=True, exist_ok=True)

    # Load existing records so already-parsed PDFs are skipped
    existing_records: list[dict] = []
    parsed_keys: set[tuple[str, str, str]] = set()
    if OUTPUT_JSONL.exists():
        with open(OUTPUT_JSONL, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    existing_records.append(rec)
                    parsed_keys.add((rec["borrower"], rec["fiscal_year"], rec["doc_type"]))

    filings = discover_filings(RAW_DIR)
    if not filings:
        print(f"No filings found under {RAW_DIR}\\<BORROWER>\\<YEAR>_<DOC_TYPE>.pdf")

    converter = None
    new_count = 0
    for item in filings:
        key = (item["borrower"], item["fiscal_year"], item["doc_type"])
        if key in parsed_keys:
            print(f"[{item['borrower']} | {item['doc_type']}] Already parsed. Skipping.")
            continue

        if converter is None:
            converter = build_docling_converter()

        records = parse_single_pdf_docling(
            converter=converter,
            pdf_path=item["pdf_path"],
            borrower=item["borrower"],
            fiscal_year=item["fiscal_year"],
            doc_type=item["doc_type"],
        )
        existing_records.extend(records)
        new_count += len(records)

    with open(OUTPUT_JSONL, "w", encoding="utf-8") as f:
        for rec in existing_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\nDone! Added {new_count} new pages ({len(existing_records)} total) to {OUTPUT_JSONL}")
