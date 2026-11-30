
# # import fitz
# # import re
# # import json
# # from collections import Counter
# # from datetime import datetime


# # def parse_pdf_date(value):
# #     if not value:
# #         return None

# #     match = re.search(r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?", str(value))

# #     if not match:
# #         return None

# #     parts = [int(x) if x else 0 for x in match.groups()]
    
# #     try:
# #         return datetime(*parts).isoformat()
# #     except ValueError:
# #         return None


# # def analyze_metadata(doc):
# #     metadata = doc.metadata or {}

# #     creation_date = parse_pdf_date(metadata.get("creationDate"))
# #     modification_date = parse_pdf_date(metadata.get("modDate"))

# #     findings = []

# #     if not metadata.get("producer"):
# #         findings.append("PDF producer information is missing")

# #     if not creation_date:
# #         findings.append("PDF creation date is missing or unreadable")

# #     if not modification_date:
# #         findings.append("PDF modification date is missing or unreadable")

# #     if creation_date and modification_date:
# #         if modification_date < creation_date:
# #             findings.append("Modification date is earlier than creation date")

# #     return {
# #         "metadata": metadata,
# #         "creation_date": creation_date,
# #         "modification_date": modification_date,
# #         "findings": findings
# #     }


# # def analyze_fonts_and_text(doc):
# #     all_fonts = Counter()
# #     all_sizes = Counter()
# #     all_colors = Counter()
# #     font_details = []
# #     text_details = []

# #     for page_number, page in enumerate(doc, 1):

# #         page_data = page.get_text("dict")

# #         for block in page_data["blocks"]:

# #             if "lines" not in block:
# #                 continue

# #             for line in block["lines"]:

# #                 for span in line["spans"]:

# #                     text = span["text"].strip()

# #                     if not text:
# #                         continue

# #                     font = span["font"]
# #                     size = round(span["size"], 2)
# #                     color = "#{:06x}".format(span["color"])
# #                     bbox = [round(x, 2) for x in span["bbox"]]

# #                     all_fonts[font] += len(text)
# #                     all_sizes[size] += len(text)
# #                     all_colors[color] += len(text)

# #                     font_details.append({
# #                         "page": page_number,
# #                         "font": font,
# #                         "size": size,
# #                         "color": color,
# #                         "text": text,
# #                         "position": bbox,
# #                         "flags": span["flags"]
# #                     })

# #                     text_details.append({
# #                         "page": page_number,
# #                         "text": text,
# #                         "position": bbox
# #                     })

# #     findings = []

# #     total_chars = sum(all_fonts.values())

# #     rare_fonts = {
# #         font: count
# #         for font, count in all_fonts.items()
# #         if total_chars and count / total_chars < 0.01
# #     }

# #     if rare_fonts:
# #         findings.append("Uncommon font styles detected")

# #     return {
# #         "font_summary": dict(all_fonts),
# #         "font_size_summary": dict(all_sizes),
# #         "text_color_summary": dict(all_colors),
# #         "rare_fonts": rare_fonts,
# #         "font_details": font_details,
# #         "text_details": text_details,
# #         "findings": findings
# #     }


# # def analyze_images(doc):
# #     image_results = []
# #     findings = []

# #     for page_number, page in enumerate(doc, 1):

# #         page_area = page.rect.width * page.rect.height
# #         image_area = 0
# #         images = page.get_image_info(xrefs=True)

# #         for image in images:

# #             bbox = fitz.Rect(image["bbox"]) & page.rect

# #             if bbox.is_empty:
# #                 continue

# #             image_area += bbox.width * bbox.height

# #             image_results.append({
# #                 "page": page_number,
# #                 "xref": image.get("xref"),
# #                 "width": image.get("width"),
# #                 "height": image.get("height"),
# #                 "position": [round(x, 2) for x in bbox],
# #                 "colorspace": image.get("cs-name")
# #             })

# #         coverage = min(image_area / page_area, 1.0) if page_area else 0

# #         if coverage > 0.50:
# #             findings.append({
# #                 "page": page_number,
# #                 "image_coverage": round(coverage, 4),
# #                 "observation": "Large image coverage"
# #             })

# #     return {
# #         "total_images": len(image_results),
# #         "images": image_results,
# #         "findings": findings
# #     }


# # def analyze_annotations(doc):
# #     annotations = []

# #     for page_number, page in enumerate(doc, 1):
# #         for annot in page.annots() or []:
# #             annotations.append({
# #                 "page": page_number,
# #                 "type": annot.type[1],
# #                 "content": annot.info.get("content"),
# #                 "author": annot.info.get("title"),
# #                 "date": annot.info.get("creationDate"),
# #                 "position": [round(x, 2) for x in annot.rect]
# #             })

# #     return {
# #         "total_annotations": len(annotations),
# #         "annotations": annotations
# #     }


# # def analyze_page_structure(doc):
# #     pages = []

# #     for page_number, page in enumerate(doc, 1):

# #         pages.append({
# #             "page": page_number,
# #             "width": round(page.rect.width, 2),
# #             "height": round(page.rect.height, 2),
# #             "rotation": page.rotation,
# #             "embedded_images": len(page.get_images(full=True)),
# #             "text_characters": len(page.get_text("text").strip()),
# #             "annotations": len(list(page.annots() or []))
# #         })

# #     return pages


# # def analyze_embedded_files(doc):
# #     count = doc.embfile_count()
# #     files = []

# #     for index in range(count):
# #         info = doc.embfile_info(index)

# #         files.append({
# #             "filename": info.get("filename"),
# #             "size": info.get("size"),
# #             "checksum": info.get("checksum")
# #         })

# #     return {
# #         "total_embedded_files": count,
# #         "files": files
# #     }


# # def analyze_signatures(doc):
# #     signatures = []

# #     for page_number, page in enumerate(doc, 1):

# #         for widget in page.widgets() or []:

# #             if widget.field_type_string == "Signature":
# #                 signatures.append({
# #                     "page": page_number,
# #                     "field_name": widget.field_name,
# #                     "field_value": str(widget.field_value)
# #                 })

# #     return {
# #         "signature_fields_found": len(signatures),
# #         "signatures": signatures,
# #         "note": "Presence of a signature field does not establish signature validity."
# #     }


# # def analyze_pdf_forensics(pdf_path):

# #     doc = fitz.open(pdf_path)

# #     result = {
# #         "file": pdf_path,
# #         "total_pages": len(doc),
# #         "metadata_analysis": analyze_metadata(doc),
# #         "font_and_text_analysis": analyze_fonts_and_text(doc),
# #         "image_analysis": analyze_images(doc),
# #         "annotation_analysis": analyze_annotations(doc),
# #         "page_structure_analysis": analyze_page_structure(doc),
# #         "embedded_file_analysis": analyze_embedded_files(doc),
# #         "signature_analysis": analyze_signatures(doc)
# #     }

# #     doc.close()

# #     with open("forensic_report.json", "w") as file:
# #         json.dump(result, file, indent=4, default=str)

# #     return result



# #     pdf_path = "statement.pdf"

# #     result = analyze_pdf_forensics(pdf_path)

# #     print(json.dumps(result, indent=4, default=str))





# import fitz
# import re
# import json
# from collections import Counter
# from datetime import datetime


# def parse_pdf_date(value):
#     if not value:
#         return None

#     match = re.search(
#         r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?",
#         str(value)
#     )

#     if not match:
#         return None

#     parts = [int(x) if x else 0 for x in match.groups()]

#     try:
#         return datetime(*parts).isoformat()
#     except ValueError:
#         return None


# def analyze_metadata(doc):
#     metadata = doc.metadata or {}

#     creation_date = parse_pdf_date(metadata.get("creationDate"))
#     modification_date = parse_pdf_date(metadata.get("modDate"))

#     findings = []

#     if not metadata.get("producer"):
#         findings.append("PDF producer information is missing")

#     if not creation_date:
#         findings.append("PDF creation date is missing or unreadable")

#     if not modification_date:
#         findings.append("PDF modification date is missing or unreadable")

#     if creation_date and modification_date:
#         if modification_date < creation_date:
#             findings.append("Modification date is earlier than creation date")

#     return {
#         "metadata": metadata,
#         "creation_date": creation_date,
#         "modification_date": modification_date,
#         "findings": findings
#     }


# def analyze_fonts_and_text(doc):
#     all_fonts = Counter()
#     all_sizes = Counter()
#     all_colors = Counter()
#     font_details = []
#     overlapping_text = []

#     for page_number, page in enumerate(doc, 1):
#         page_data = page.get_text("dict")
#         page_spans = []

#         for block in page_data["blocks"]:
#             if "lines" not in block:
#                 continue

#             for line in block["lines"]:
#                 for span in line["spans"]:
#                     text = span["text"].strip()

#                     if not text:
#                         continue

#                     font = span["font"]
#                     size = round(span["size"], 2)
#                     color = "#{:06x}".format(span["color"])
#                     bbox = [round(x, 2) for x in span["bbox"]]

#                     all_fonts[font] += len(text)
#                     all_sizes[size] += len(text)
#                     all_colors[color] += len(text)

#                     font_details.append({
#                         "page": page_number,
#                         "font": font,
#                         "size": size,
#                         "color": color,
#                         "text": text,
#                         "position": bbox,
#                         "flags": span["flags"]
#                     })

#                     page_spans.append({
#                         "text": text,
#                         "position": fitz.Rect(span["bbox"])
#                     })

#         for i, first in enumerate(page_spans):
#             for second in page_spans[i + 1:]:
#                 intersection = first["position"] & second["position"]

#                 if intersection.is_empty:
#                     continue

#                 smaller_area = min(
#                     first["position"].get_area(),
#                     second["position"].get_area()
#                 )

#                 if smaller_area and intersection.get_area() / smaller_area > 0.5:
#                     overlapping_text.append({
#                         "page": page_number,
#                         "text_1": first["text"],
#                         "text_2": second["text"],
#                         "position_1": [round(x, 2) for x in first["position"]],
#                         "position_2": [round(x, 2) for x in second["position"]],
#                         "overlap_ratio": round(
#                             intersection.get_area() / smaller_area, 3
#                         )
#                     })

#     total_chars = sum(all_fonts.values())

#     rare_fonts = {
#         font: count
#         for font, count in all_fonts.items()
#         if total_chars and count / total_chars < 0.01
#     }

#     findings = []

#     if rare_fonts:
#         findings.append("Uncommon font styles detected")

#     if overlapping_text:
#         findings.append("Overlapping text spans detected")

#     return {
#         "font_summary": dict(all_fonts),
#         "font_size_summary": dict(all_sizes),
#         "text_color_summary": dict(all_colors),
#         "rare_fonts": rare_fonts,
#         "font_details": font_details,
#         "overlapping_text": overlapping_text,
#         "findings": findings
#     }


# def normalize_vertex(point):
#     if hasattr(point, "x") and hasattr(point, "y"):
#         return [round(float(point.x), 2), round(float(point.y), 2)]

#     if isinstance(point, (list, tuple)):
#         if len(point) == 2 and all(isinstance(v, (int, float)) for v in point):
#             return [round(float(point[0]), 2), round(float(point[1]), 2)]

#         return [normalize_vertex(p) for p in point]

#     return None

# def analyze_images(doc):
#     image_results = []
#     findings = []

#     for page_number, page in enumerate(doc, 1):
#         page_area = page.rect.get_area()
#         image_area = 0

#         for image in page.get_image_info(xrefs=True):
#             bbox = fitz.Rect(image["bbox"]) & page.rect

#             if bbox.is_empty:
#                 continue

#             current_area = bbox.get_area()
#             image_area += current_area

#             image_results.append({
#                 "page": page_number,
#                 "xref": image.get("xref"),
#                 "width": image.get("width"),
#                 "height": image.get("height"),
#                 "position": [round(x, 2) for x in bbox],
#                 "area": round(current_area, 2),
#                 "colorspace": image.get("cs-name"),
#                 "has_mask": image.get("has-mask", False)
#             })

#         coverage = min(image_area / page_area, 1.0) if page_area else 0

#         if coverage > 0.50:
#             findings.append({
#                 "page": page_number,
#                 "image_coverage": round(coverage, 4),
#                 "observation": "Large image coverage"
#             })

#     return {
#         "total_images": len(image_results),
#         "images": image_results,
#         "findings": findings
#     }


# def analyze_annotations(doc):
#     annotations = []

#     for page_number, page in enumerate(doc, 1):
#         for annot in page.annots() or []:
#             rect = annot.rect

#             annotations.append({
#                 "page": page_number,
#                 "type": annot.type[1],
#                 "content": annot.info.get("content"),
#                 "author": annot.info.get("title"),
#                 "date": annot.info.get("creationDate"),
#                 "modification_date": annot.info.get("modDate"),
#                 "position": [round(x, 2) for x in rect],
#                 "flags": annot.flags,
#                 "colors": annot.colors,
#                 "opacity": annot.opacity,
#                 # "vertices": [
#                 #     [round(point.x, 2), round(point.y, 2)]
#                 #     for point in (annot.vertices or [])
#                 # ],
#                 "vertices": [
#                     normalize_vertex(point)
#                     for point in (annot.vertices or [])
#                 ],
                        
#                 # "appearance_available": annot.apn is not None
#                 "appearance_available": None
#             })

#     return {
#         "total_annotations": len(annotations),
#         "annotations": annotations
#     }


# def analyze_page_structure(doc):
#     pages = []

#     for page_number, page in enumerate(doc, 1):
#         pages.append({
#             "page": page_number,
#             "width": round(page.rect.width, 2),
#             "height": round(page.rect.height, 2),
#             "rotation": page.rotation,
#             "embedded_images": len(page.get_images(full=True)),
#             "text_characters": len(page.get_text("text").strip()),
#             "annotations": len(list(page.annots() or [])),
#             "links": len(page.get_links()),
#             "has_text": bool(page.get_text("text").strip())
#         })

#     return pages


# def analyze_embedded_files(doc):
#     count = doc.embfile_count()
#     files = []

#     for index in range(count):
#         info = doc.embfile_info(index)

#         files.append({
#             "filename": info.get("filename"),
#             "size": info.get("size"),
#             "checksum": info.get("checksum"),
#             "description": info.get("desc")
#         })

#     return {
#         "total_embedded_files": count,
#         "files": files
#     }


# def analyze_signatures(doc):
#     signatures = []

#     for page_number, page in enumerate(doc, 1):
#         for widget in page.widgets() or []:
#             if widget.field_type_string == "Signature":
#                 signatures.append({
#                     "page": page_number,
#                     "field_name": widget.field_name,
#                     "field_value": str(widget.field_value)
#                 })

#     return {
#         "signature_fields_found": len(signatures),
#         "signatures": signatures,
#         "note": "Signature field presence does not establish cryptographic validity."
#     }


# def analyze_pdf_forensics(pdf_path):
#     doc = fitz.open(pdf_path)

#     try:
#         result = {
#             "file": pdf_path,
#             "total_pages": len(doc),
#             "pdf_version": doc.metadata.get("format"),
#             "is_encrypted": doc.is_encrypted,
#             "metadata_analysis": analyze_metadata(doc),
#             "font_and_text_analysis": analyze_fonts_and_text(doc),
#             "image_analysis": analyze_images(doc),
#             "annotation_analysis": analyze_annotations(doc),
#             "page_structure_analysis": analyze_page_structure(doc),
#             "embedded_file_analysis": analyze_embedded_files(doc),
#             "signature_analysis": analyze_signatures(doc)
#         }

#         with open("forensic_report.json", "w") as file:
#             json.dump(result, file, indent=4, default=str)

#         return result

#     finally:
#         doc.close()


# if __name__ == "__main__":
#     pdf_path = "statement.pdf"
#     result = analyze_pdf_forensics(pdf_path)
#     print(json.dumps(result, indent=4, default=str))




import fitz
import re
import json
from collections import Counter
from datetime import datetime


def parse_pdf_date(value):
    if not value:
        return None

    match = re.search(
        r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?",
        str(value)
    )

    if not match:
        return None

    parts = [int(x) if x else 0 for x in match.groups()]

    try:
        return datetime(*parts).isoformat()
    except ValueError:
        return None


def analyze_metadata(doc):
    metadata = doc.metadata or {}

    creation_date = parse_pdf_date(metadata.get("creationDate"))
    modification_date = parse_pdf_date(metadata.get("modDate"))

    findings = []

    if not metadata.get("producer"):
        findings.append("PDF producer information is missing")

    if not creation_date:
        findings.append("PDF creation date is missing or unreadable")

    if not modification_date:
        findings.append("PDF modification date is missing or unreadable")

    if creation_date and modification_date:
        if modification_date < creation_date:
            findings.append("Modification date is earlier than creation date")

    return {
        "metadata": metadata,
        "creation_date": creation_date,
        "modification_date": modification_date,
        "findings": findings
    }


def analyze_page_fonts(page, page_number, doc):
    font_resources = []

    for font in page.get_fonts(full=True):
        xref = font[0]
        basefont = font[3]
        font_data = None

        if xref:
            try:
                extracted = doc.extract_font(xref)
                font_data = extracted[3] if extracted else None
            except Exception:
                pass

        subset_match = re.match(r"^[A-Z]{6}\+", basefont or "")

        font_resources.append({
            "page": page_number,
            "xref": xref,
            "basefont": basefont,
            "font_type": font[2],
            "font_name": re.sub(
                r"^[A-Z]{6}\+",
                "",
                basefont or ""
            ),
            "embedded": bool(font_data),
            "subset_font": bool(subset_match)
        })

    return font_resources


def analyze_fonts_and_text(doc):
    all_fonts = Counter()
    all_sizes = Counter()
    all_colors = Counter()

    font_details = []
    font_resources = []
    overlapping_text = []

    for page_number, page in enumerate(doc, 1):
        page_data = page.get_text("dict")
        page_spans = []

        font_resources.extend(
            analyze_page_fonts(page, page_number, doc)
        )

        for block in page_data["blocks"]:
            if "lines" not in block:
                continue

            for line in block["lines"]:
                for span in line["spans"]:
                    text = span["text"].strip()

                    if not text:
                        continue

                    font = span["font"]
                    size = round(span["size"], 2)
                    color = "#{:06x}".format(span["color"])
                    bbox = [round(x, 2) for x in span["bbox"]]
                    flags = span["flags"]

                    is_bold = bool(flags & 16)
                    is_italic = bool(flags & 2)

                    all_fonts[font] += len(text)
                    all_sizes[size] += len(text)
                    all_colors[color] += len(text)

                    font_details.append({
                        "page": page_number,
                        "font": font,
                        "size": size,
                        "color": color,
                        "bold": is_bold,
                        "italic": is_italic,
                        "flags": flags,
                        "text": text,
                        "position": bbox,
                        "origin": [
                            round(float(span["origin"][0]), 2),
                            round(float(span["origin"][1]), 2)
                        ]
                    })

                    page_spans.append({
                        "text": text,
                        "position": fitz.Rect(span["bbox"])
                    })

        for i, first in enumerate(page_spans):
            for second in page_spans[i + 1:]:
                intersection = first["position"] & second["position"]

                if intersection.is_empty:
                    continue

                smaller_area = min(
                    first["position"].get_area(),
                    second["position"].get_area()
                )

                if smaller_area and intersection.get_area() / smaller_area > 0.5:
                    overlapping_text.append({
                        "page": page_number,
                        "text_1": first["text"],
                        "text_2": second["text"],
                        "position_1": [
                            round(x, 2) for x in first["position"]
                        ],
                        "position_2": [
                            round(x, 2) for x in second["position"]
                        ],
                        "overlap_ratio": round(
                            intersection.get_area() / smaller_area,
                            3
                        )
                    })

    total_chars = sum(all_fonts.values())

    rare_fonts = {
        font: count
        for font, count in all_fonts.items()
        if total_chars and count / total_chars < 0.01
    }

    findings = []

    if rare_fonts:
        findings.append("Uncommon font styles detected")

    if overlapping_text:
        findings.append("Overlapping text spans detected")

    return {
        "font_summary": dict(all_fonts),
        "font_size_summary": dict(all_sizes),
        "text_color_summary": dict(all_colors),
        "rare_fonts": rare_fonts,
        "font_details": font_details,
        "font_resources": font_resources,
        "overlapping_text": overlapping_text,
        "findings": findings
    }


def normalize_vertex(point):
    if hasattr(point, "x") and hasattr(point, "y"):
        return [
            round(float(point.x), 2),
            round(float(point.y), 2)
        ]

    if isinstance(point, (list, tuple)):
        if len(point) == 2 and all(
            isinstance(v, (int, float)) for v in point
        ):
            return [
                round(float(point[0]), 2),
                round(float(point[1]), 2)
            ]

        return [normalize_vertex(p) for p in point]

    return None


def analyze_images(doc):
    image_results = []
    findings = []

    for page_number, page in enumerate(doc, 1):
        page_area = page.rect.get_area()
        image_area = 0

        for image in page.get_image_info(xrefs=True):
            bbox = fitz.Rect(image["bbox"]) & page.rect

            if bbox.is_empty:
                continue

            current_area = bbox.get_area()
            image_area += current_area

            image_results.append({
                "page": page_number,
                "xref": image.get("xref"),
                "width": image.get("width"),
                "height": image.get("height"),
                "position": [
                    round(x, 2) for x in bbox
                ],
                "area": round(current_area, 2),
                "colorspace": image.get("cs-name"),
                "has_mask": image.get("has-mask", False)
            })

        coverage = (
            min(image_area / page_area, 1.0)
            if page_area else 0
        )

        if coverage > 0.50:
            findings.append({
                "page": page_number,
                "image_coverage": round(coverage, 4),
                "observation": "Large image coverage"
            })

    return {
        "total_images": len(image_results),
        "images": image_results,
        "findings": findings
    }


def analyze_annotations(doc):
    annotations = []

    for page_number, page in enumerate(doc, 1):
        for annot in page.annots() or []:
            rect = annot.rect

            annotations.append({
                "page": page_number,
                "type": annot.type[1],
                "content": annot.info.get("content"),
                "author": annot.info.get("title"),
                "date": annot.info.get("creationDate"),
                "modification_date": annot.info.get("modDate"),
                "position": [
                    round(x, 2) for x in rect
                ],
                "flags": annot.flags,
                "colors": annot.colors,
                "opacity": annot.opacity,
                "vertices": [
                    normalize_vertex(point)
                    for point in (annot.vertices or [])
                ],
                "appearance_available": None
            })

    return {
        "total_annotations": len(annotations),
        "annotations": annotations
    }


def analyze_page_structure(doc):
    pages = []

    for page_number, page in enumerate(doc, 1):
        pages.append({
            "page": page_number,
            "width": round(page.rect.width, 2),
            "height": round(page.rect.height, 2),
            "rotation": page.rotation,
            "embedded_images": len(page.get_images(full=True)),
            "text_characters": len(page.get_text("text").strip()),
            "annotations": len(list(page.annots() or [])),
            "links": len(page.get_links()),
            "has_text": bool(page.get_text("text").strip())
        })

    return pages


def analyze_embedded_files(doc):
    count = doc.embfile_count()
    files = []

    for index in range(count):
        info = doc.embfile_info(index)

        files.append({
            "filename": info.get("filename"),
            "size": info.get("size"),
            "checksum": info.get("checksum"),
            "description": info.get("desc")
        })

    return {
        "total_embedded_files": count,
        "files": files
    }


def analyze_signatures(doc):
    signatures = []

    for page_number, page in enumerate(doc, 1):
        for widget in page.widgets() or []:
            if widget.field_type_string == "Signature":
                signatures.append({
                    "page": page_number,
                    "field_name": widget.field_name,
                    "field_value": str(widget.field_value)
                })

    return {
        "signature_fields_found": len(signatures),
        "signatures": signatures,
        "note": "Signature field presence does not establish cryptographic validity."
    }


def analyze_pdf_forensics(pdf_path):
    doc = fitz.open(pdf_path)

    try:
        result = {
            "file": pdf_path,
            "total_pages": len(doc),
            "pdf_version": doc.metadata.get("format"),
            "is_encrypted": doc.is_encrypted,
            "metadata_analysis": analyze_metadata(doc),
            "font_and_text_analysis": analyze_fonts_and_text(doc),
            "image_analysis": analyze_images(doc),
            "annotation_analysis": analyze_annotations(doc),
            "page_structure_analysis": analyze_page_structure(doc),
            "embedded_file_analysis": analyze_embedded_files(doc),
            "signature_analysis": analyze_signatures(doc)
        }

        with open("forensic_report.json", "w") as file:
            json.dump(result, file, indent=4, default=str)

        return result

    finally:
        doc.close()


if __name__ == "__main__":
    pdf_path = "statement.pdf"
    result = analyze_pdf_forensics(pdf_path)
    print(json.dumps(result, indent=4, default=str))
