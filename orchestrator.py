# import os
# import json
# import tempfile
# import fitz

# import document_classifier
# import digital_pdf_extraction
# import pdf_validation
# import llm_validator

# OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
# RESULT_PATH = os.path.join(OUTPUT_DIR, "orchestrator_result.json")


# def process_document(file_path):
#     if not os.path.isfile(file_path):
#         raise FileNotFoundError(file_path)

#     classification = document_classifier.analyze_document(file_path)
#     result = {
#         "file_name": os.path.basename(file_path),
#         "document_type": classification.get("document_type"),
#         "status": classification.get("status"),
#         "pages": []
#     }

#     if classification.get("document_type") == "image":
#         result["message"] = classification.get("message")
#         return result

#     if classification.get("status") != "ready_for_extraction":
#         result["classification"] = classification.get("pages") or []
#         result["message"] = classification.get("message")
#         return result

#     page_output_dir = os.path.join(OUTPUT_DIR, "page_results")
#     os.makedirs(page_output_dir, exist_ok=True)

#     with tempfile.TemporaryDirectory() as temp_dir:
#         with fitz.open(file_path) as source_pdf:
#             for page_info in classification.get("pages") or []:
#                 page_number = page_info["page_number"]
#                 temp_pdf_path = os.path.join(temp_dir, f"page_{page_number}.pdf")
#                 page_pdf = fitz.open()
#                 try:
#                     page_pdf.insert_pdf(source_pdf, from_page=page_number - 1, to_page=page_number - 1)
#                     page_pdf.save(temp_pdf_path)
#                 finally:
#                     page_pdf.close()

#                 extraction = digital_pdf_extraction.analyze_digital_pdf(temp_pdf_path)
#                 pdf_validation.OUTPUT_PATH = os.path.join(page_output_dir, f"page_{page_number}_validation.json")
#                 pdf_validation.LLM_INPUT_PATH = os.path.join(page_output_dir, f"page_{page_number}_llm_input.json")

#                 # Pass the existing extraction result to avoid extracting each page twice.
#                 validation_report, _ = pdf_validation.validate_pdf(temp_pdf_path, extraction=extraction)
#                 final_assessment = llm_validator.analyze_document(pdf_validation.LLM_INPUT_PATH)

#                 assessment_path = os.path.join(page_output_dir, f"page_{page_number}_final_assessment.json")
#                 with open(assessment_path, "w", encoding="utf-8") as file:
#                     json.dump(final_assessment, file, indent=4, ensure_ascii=False, default=str)

#                 result["pages"].append({
#                     "page_number": page_number,
#                     "page_type": page_info.get("page_type"),
#                     "extraction": extraction,
#                     "validation_summary": validation_report,
#                     "final_assessment": final_assessment
#                 })

#     result["status"] = "processed"
#     result["message"] = "All digital PDF pages processed successfully."
#     with open(RESULT_PATH, "w", encoding="utf-8") as file:
#         json.dump(result, file, indent=4, default=str, ensure_ascii=False)
#     return result


# if __name__ == "__main__":
#     file_path = os.path.join(OUTPUT_DIR, "statement.pdf")
#     output = process_document(file_path)
#     print(json.dumps(output, indent=4, default=str, ensure_ascii=False))
#     print(f"\nFinal result saved to: {RESULT_PATH}")


import os
import json
import tempfile
from pathlib import Path

import fitz
from dotenv import load_dotenv
from openai import OpenAI

import document_classifier
import extraction
import digital_pdf_extraction
import pdf_validation
import llm_validator

OUTPUT_DIR = Path(__file__).resolve().parent
RESULT_PATH = OUTPUT_DIR / "orchestrator_result.json"
EXTRACTION_OUTPUT_DIR = OUTPUT_DIR / "extracted"
PAGE_OUTPUT_DIR = OUTPUT_DIR / "page_results"


def _load_extraction_result(file_path):
    result_path = EXTRACTION_OUTPUT_DIR / Path(file_path).stem / "result.json"
    if not result_path.is_file():
        raise FileNotFoundError(
            f"extraction.py did not create its result file: {result_path}"
        )
    with result_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _run_vlm_extraction(file_path):
    """Run extraction.py for either an image or a PDF and return its JSON result."""
    load_dotenv()
    endpoint = os.getenv("VLM_API_ENDPOINT")
    token = os.getenv("VLM_API_TOKEN")
    model = os.getenv("VLM_MODEL_NAME")

    if not all((endpoint, token, model)):
        raise RuntimeError(
            "Set VLM_API_ENDPOINT, VLM_API_TOKEN and VLM_MODEL_NAME in .env"
        )

    client = OpenAI(base_url=endpoint, api_key=token, timeout=300)
    extraction.OUT_DIR = EXTRACTION_OUTPUT_DIR
    extraction.process_file(
        client,
        model,
        Path(file_path),
        EXTRACTION_OUTPUT_DIR,
        getattr(extraction, "DPI", 170),
        getattr(extraction, "USE_TEXT_HINT", True),
    )
    return _load_extraction_result(file_path)


def _run_pdf_validation(page_pdf_path, page_number):
    """Run the existing PDF checks; this result is validation-only, not extraction output."""
    validation_extraction = digital_pdf_extraction.analyze_digital_pdf(
        str(page_pdf_path)
    )

    PAGE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_validation.OUTPUT_PATH = str(
        PAGE_OUTPUT_DIR / f"page_{page_number}_validation.json"
    )
    pdf_validation.LLM_INPUT_PATH = str(
        PAGE_OUTPUT_DIR / f"page_{page_number}_llm_input.json"
    )

    validation_report, _ = pdf_validation.validate_pdf(
        str(page_pdf_path), extraction=validation_extraction
    )
    final_assessment = llm_validator.analyze_document(
        pdf_validation.LLM_INPUT_PATH
    )

    assessment_path = PAGE_OUTPUT_DIR / f"page_{page_number}_final_assessment.json"
    with assessment_path.open("w", encoding="utf-8") as file:
        json.dump(final_assessment, file, indent=4, ensure_ascii=False, default=str)

    return validation_report, final_assessment


def process_document(file_path):
    file_path = Path(file_path).resolve()
    if not file_path.is_file():
        raise FileNotFoundError(str(file_path))

    supported_image_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
    suffix = file_path.suffix.lower()
    if suffix != ".pdf" and suffix not in supported_image_exts:
        raise ValueError(f"Unsupported file type: {suffix or 'no extension'}")

    classification = document_classifier.analyze_document(str(file_path))
    extracted_result = _run_vlm_extraction(file_path)

    result = {
        "file_name": file_path.name,
        "document_type": classification.get("document_type"),
        "classification_status": classification.get("status"),
        "status": "processed",
        "pages": [],
        "merged_tables": extracted_result.get("merged_tables", []),
        "extraction_validation": extracted_result.get("validation", []),
    }

    extracted_pages = extracted_result.get("pages") or []

    # Images are extracted by extraction.py. PDF-only forensic validation is skipped.
    if suffix in supported_image_exts:
        for page in extracted_pages:
            result["pages"].append({
                "page_number": page.get("page", 1),
                "page_type": "image",
                "extraction": page,
                "validation_summary": None,
                "final_assessment": None,
            })
        result["message"] = "Image extraction completed using extraction.py."

    else:
        page_by_number = {page.get("page"): page for page in extracted_pages}
        with tempfile.TemporaryDirectory() as temp_dir:
            with fitz.open(file_path) as source_pdf:
                for page_number in range(1, len(source_pdf) + 1):
                    temp_pdf_path = Path(temp_dir) / f"page_{page_number}.pdf"
                    page_pdf = fitz.open()
                    try:
                        page_pdf.insert_pdf(
                            source_pdf,
                            from_page=page_number - 1,
                            to_page=page_number - 1,
                        )
                        page_pdf.save(str(temp_pdf_path))
                    finally:
                        page_pdf.close()

                    validation_report, final_assessment = _run_pdf_validation(
                        temp_pdf_path, page_number
                    )
                    page_extraction = page_by_number.get(page_number, {
                        "page": page_number,
                        "error": "No extraction result was returned for this page.",
                        "fields": [],
                        "tables": [],
                        "other_text": "",
                    })

                    result["pages"].append({
                        "page_number": page_number,
                        "page_type": "pdf_page",
                        "extraction": page_extraction,
                        "validation_summary": validation_report,
                        "final_assessment": final_assessment,
                    })

        result["message"] = (
            "PDF extraction completed using extraction.py; "
            "digital_pdf_extraction.py was used only for validation."
        )

    with RESULT_PATH.open("w", encoding="utf-8") as file:
        json.dump(result, file, indent=4, ensure_ascii=False, default=str)

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Extract and validate a PDF or image.")
    parser.add_argument("file", nargs="?", default=str(OUTPUT_DIR / "statement.pdf"))
    args = parser.parse_args()

    output = process_document(args.file)
    print(json.dumps(output, indent=4, ensure_ascii=False, default=str))
    print(f"\nFinal result saved to: {RESULT_PATH}")
