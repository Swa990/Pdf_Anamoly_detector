


import fitz
import json
import os
from PIL import Image

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tiff", ".bmp", ".webp"}
IMAGE_COVERAGE_THRESHOLD = 0.50
MIN_TEXT_LENGTH = 30


def calculate_image_coverage(page):
    page_rect = page.rect
    page_area = page_rect.width * page_rect.height

    if page_area <= 0:
        return 0.0

    image_rects = []

    for image in page.get_image_info():
        bbox = fitz.Rect(image["bbox"]) & page_rect

        if not bbox.is_empty:
            image_rects.append(bbox)

    if not image_rects:
        return 0.0

    image_area = 0.0
    x_coordinates = sorted({x for rect in image_rects for x in (rect.x0, rect.x1)})

    for x0, x1 in zip(x_coordinates, x_coordinates[1:]):
        if x1 <= x0:
            continue

        intervals = []

        for rect in image_rects:
            if rect.x0 < x1 and rect.x1 > x0:
                intervals.append((rect.y0, rect.y1))

        intervals.sort()

        covered_height = 0.0

        if intervals:
            start, end = intervals[0]

            for current_start, current_end in intervals[1:]:
                if current_start <= end:
                    end = max(end, current_end)
                else:
                    covered_height += end - start
                    start, end = current_start, current_end

            covered_height += end - start

        image_area += (x1 - x0) * covered_height

    return min(image_area / page_area, 1.0)


def classify_pdf_page(page):
    text = page.get_text("text").strip()
    image_coverage = calculate_image_coverage(page)

    has_text = len(text) > MIN_TEXT_LENGTH

    if image_coverage >= IMAGE_COVERAGE_THRESHOLD:
        page_type = "scanned_pdf"
    elif has_text:
        page_type = "digital_pdf"
    else:
        page_type = "unknown"

    return {
        "page_type": page_type,
        "has_text": has_text,
        "text_length": len(text),
        "image_coverage": round(image_coverage, 4)
    }


def analyze_document(file_path):
    extension = os.path.splitext(file_path)[1].lower()

    if not os.path.isfile(file_path):
        raise FileNotFoundError(file_path)

    if extension in IMAGE_EXTENSIONS:
        with Image.open(file_path) as img:
            return {
                "document_type": "image",
                "format": img.format,
                "status": "stopped",
                "message": "Image detected. No further processing performed."
            }

    if extension != ".pdf":
        raise ValueError(f"Unsupported file format: {extension}")

    pages = []

    with fitz.open(file_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            classification = classify_pdf_page(page)

            pages.append({
                "page_number": page_number,
                **classification
            })

        result = {
            "document_type": "pdf",
            "total_pages": len(doc),
            "pages": pages
        }

    page_types = {page["page_type"] for page in pages}

    if "scanned_pdf" in page_types or "unknown" in page_types:
        result["status"] = "stopped"
        result["message"] = (
            "Scanned or unclassified page detected. "
            "PDF processing stopped."
        )
    else:
        result["status"] = "ready_for_extraction"
        result["message"] = "All PDF pages are digital."

    return result


if __name__ == "__main__":
    file_path = (
        "/home/geogo/swati_workspace/Document_classifier/"
        "text_quality/EXTRACTION_CODE/multiple_page.pdf"
    )

    result = analyze_document(file_path)

    print(json.dumps(result, indent=4))
