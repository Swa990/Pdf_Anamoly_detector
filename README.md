# Bank Statement Extraction and PDF Validation

## 1. Project Overview

This project extracts information from bank statements and performs financial and PDF forensic validation to identify potential inconsistencies or suspicious document characteristics.

It supports PDF and image inputs. A Vision-Language Model (VLM) extracts visible document information, while a separate PDF validation pipeline performs financial checks and analyzes the internal properties of digital PDFs.

The final findings are interpreted by an LLM and presented through a Streamlit interface.


### Architecture

The system consists of four main layers:

1. **Input and Classification:** Accepts a PDF or image and classifies the document.
2. **Extraction:** Uses a VLM to extract document fields, transaction tables, and other readable text.
3. **Validation:** For PDFs, performs financial validation and forensic analysis, followed by rule-based checks.
4. **Assessment and Presentation:** Uses an LLM to interpret validation findings and displays the results in Streamlit.


**Important:** VLM extraction and PDF validation have separate responsibilities. `extraction.py` extracts information for presentation, whereas `digital_pdf_extraction.py` supplies data used by the PDF validation pipeline.

## 2. Low-Level Design (LLD)

### Processing Workflow

1. The user uploads a PDF or image through Streamlit.
2. The orchestrator validates the input path and calls the document classifier.
3. The VLM extraction module processes the document page by page and extracts fields, tables, and other text.
4. For image inputs, the extracted information is displayed without PDF forensic validation.
5. For PDF inputs, the orchestrator processes individual pages for validation.
6. The digital PDF extraction module extracts selectable text, account information, and transaction data.
7. The forensic module analyzes PDF metadata, fonts, text, images, annotations, page structure, embedded files, and signature fields.
8. The rule-based validation module combines financial and forensic findings.
9. The LLM validator interprets the findings and generates an assessment with recommendations.
10. Streamlit displays the extracted information, validation results, and final assessment.

## 3. Python File Responsibilities

| File | Purpose and analysis performed |
|---|---|
| `streamlit_app_updated.py` | Provides the user interface for uploading documents, viewing extracted fields and tables, reviewing assessments, and downloading JSON results. |
| `orchestrator.py` | Coordinates classification, VLM extraction, page-wise PDF processing, rule-based validation, and LLM assessment. |
| `document_classifier.py` | Classifies the input document and provides its document type, processing status, and page-level classification information. |
| `extraction.py` | Uses a VLM to extract visible bank details, account information, transaction tables, and other text. It also merges continued tables and checks extracted running-balance consistency. |
| `digital_pdf_extraction.py` | Extracts selectable PDF text, account information, and transaction rows. Parses dates and amounts, calculates credit/debit totals, infers opening balance, and checks running and closing balances. |
| `pdf_forensic_analysis.py` | Inspects PDF metadata, font resources, text properties, overlapping text spans, image dimensions and coverage, annotations, page structure, embedded files, and signature fields. |
| `pdf_validation.py` | Applies rule-based checks to financial and forensic results. Evaluates font consistency, metadata, annotations, images, text overlaps, and document structure. Produces findings with severity and supporting evidence. |
| `llm_validator.py` | Reads the structured validation input, interprets the findings, and generates a final assessment and recommendations. |

## 4. Validation Checks

### A. Financial Validation

Performed using `digital_pdf_extraction.py` and evaluated by `pdf_validation.py`.

- Transaction date parsing and normalization.
- Credit and debit amount extraction.
- Total credit and debit calculation.
- Opening balance inference from the first transaction.
- Running balance reconciliation.
- Expected versus actual closing balance comparison.
- Extraction issues and unrecognized transaction rows.

Running balance calculation:

`Expected Balance = Previous Balance + Credit - Debit`

A tolerance of `0.01` is used for balance comparison.

### B. PDF Forensic Analysis

Performed by `pdf_forensic_analysis.py`.

| Analysis | What is inspected |
|---|---|
| Metadata | Creator, producer, creation date, modification date, and date consistency. |
| Font analysis | Font names, font types, embedding information, and subset-font information. |
| Text analysis | Text font, size, color, position, and overlapping text spans. |
| Image analysis | Image dimensions, position, and page coverage. |
| Annotation analysis | Annotation type, content, author, dates, position, and properties. |
| Page structure | Page dimensions, rotation, image count, text count, annotations, and links. |
| Embedded files | Embedded file names, sizes, checksums, and descriptions. |
| Signature fields | Presence and details of PDF signature form fields. |

### C. Rule-Based Validation

Performed by `pdf_validation.py`.

- Checks financial validation results.
- Compares font consistency across similar text fields.
- Reviews PDF metadata findings.
- Checks annotations and their relationship to financial text regions.
- Checks image placement and overlap with financial text regions.
- Evaluates overlapping text spans.
- Reviews unusual font findings.
- Evaluates document structure.

Findings are categorized by severity, with evidence included in the validation report. A medium- or high-severity finding results in `review_required`.

## 5. Transaction Table Handling

Bank statements do not always have the same layout. The extraction pipeline identifies transaction columns dynamically instead of depending on fixed column positions.

The transaction table is handled according to its detected status:

- `transactions_found`: Transaction rows were successfully extracted.
- `not_present`: No transaction table was detected.
- `empty`: A transaction table was detected, but it contained no transaction rows.
- `rows_unrecognized`: Rows were present but could not be parsed.

Financial balance validation is not applicable when the table is absent or empty. Unrecognized rows are recorded as extraction issues rather than automatically treated as valid transactions.


## 6. Technologies Used

- **Python** – Core implementation.
- **Streamlit** – User interface.
- **Vision-Language Model (VLM)** – Document information and table extraction.
- **LLM** – Interpretation of validation findings.
- **PyMuPDF (fitz)** – PDF page handling and forensic inspection.
- **pdfplumber** – PDF text and table extraction.
- **Pandas** – Tabular data processing.
- **Decimal** – Accurate financial amount calculations.
- **JSON / CSV** – Structured output and reporting.

## 7. Important Limitations

The system identifies potential anomalies and inconsistencies; it does not conclusively prove that a document is fake or authentic.

- Metadata can be modified and does not establish document provenance.
- Font differences and text overlaps may occur naturally in PDF layouts.
- Large image coverage does not independently prove manipulation.
- Signature field detection does not verify cryptographic signature validity.
- Balanced transactions do not prove that individual transaction values are authentic.
- Final findings may require manual inspection against the original bank statement.

## 10. Summary

The project combines VLM-based bank statement extraction, financial reconciliation, PDF forensic inspection, rule-based validation, and LLM-based interpretation into a single document-processing workflow. It produces structured extraction results and evidence-backed validation findings to support further document review.
