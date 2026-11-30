



# import json
# import re
# from collections import Counter, defaultdict

# from digital_pdf_extraction import analyze_digital_pdf

# PDF_PATH = "/home/geogo/swati_workspace/Document_classifier/text_quality/EXTRACTION_CODE/statement.pdf"
# OUTPUT_PATH = "validation_report.json"
# LLM_INPUT_PATH = "llm_input.json"

# MIN_FONT_SAMPLES = 5
# FONT_DOMINANCE_THRESHOLD = 0.80
# COLUMN_TOLERANCE = 20
# ROW_Y_TOLERANCE = 4


# def as_dict(value):
#     return value if isinstance(value, dict) else {}


# def as_list(value):
#     return value if isinstance(value, (list, tuple)) else []


# def add_finding(findings, category, severity, message, evidence=None):
#     findings.append({
#         "category": category,
#         "severity": severity,
#         "message": message,
#         "evidence": evidence if evidence is not None else {}
#     })


# def get_rect(position):
#     if not position or len(position) != 4:
#         return None
#     try:
#         import fitz
#         return fitz.Rect(position)
#     except Exception:
#         return None


# def rectangles_overlap(first, second):
#     rect1 = get_rect(first)
#     rect2 = get_rect(second)
#     return bool(rect1 and rect2 and rect1.intersects(rect2))


# def is_amount(text):
#     text = str(text).strip().replace(",", "").replace(" ", "")
#     return bool(re.fullmatch(r"[-+]?\d+\.\d{2}", text))


# def get_financial_spans(font_details):
#     return [
#         span for span in as_list(font_details)
#         if isinstance(span, dict)
#         and is_amount(span.get("text", ""))
#         and isinstance(span.get("position"), (list, tuple))
#         and len(span["position"]) == 4
#     ]


# def normalize_font_name(name):
#     return re.sub(r"^[A-Z]{6}\+", "", str(name or "")).strip().lower()


# def font_signature(span):
#     flags = span.get("flags", 0) or 0
#     return (
#         normalize_font_name(span.get("font")),
#         round(float(span.get("size", 0) or 0), 2),
#         span.get("color"),
#         bool(span.get("bold", bool(flags & 16))),
#         bool(span.get("italic", bool(flags & 2)))
#     )


# def get_span_y_center(span):
#     position = span.get("position", [])
#     if not isinstance(position, (list, tuple)) or len(position) != 4:
#         return None
#     try:
#         return (float(position[1]) + float(position[3])) / 2
#     except (TypeError, ValueError):
#         return None


# def get_font_resource_status(span, font_resources):
#     target_font = normalize_font_name(span.get("font"))
#     matching_resources = [
#         resource for resource in font_resources
#         if resource.get("page") == span.get("page")
#         and normalize_font_name(
#             resource.get("font_name") or resource.get("basefont")
#         ) == target_font
#     ]

#     if not matching_resources:
#         return {
#             "resource_found": False,
#             "embedded": None,
#             "subset_font": None,
#             "font_type": None
#         }

#     resource = matching_resources[0]
#     return {
#         "resource_found": True,
#         "embedded": resource.get("embedded"),
#         "subset_font": resource.get("subset_font"),
#         "font_type": resource.get("font_type"),
#         "xref": resource.get("xref")
#     }


# def validate_font_consistency(font_details, forensic, findings):
#     financial_spans = get_financial_spans(font_details)
#     font_resources = as_list(
#         as_dict(as_dict(forensic).get("font_and_text_analysis")).get(
#             "font_resources"
#         )
#     )

#     groups = defaultdict(list)

#     for span in financial_spans:
#         position = span.get("position", [])
#         try:
#             right_edge = float(position[2])
#         except (TypeError, ValueError, IndexError):
#             continue
#         column = round(right_edge / COLUMN_TOLERANCE) * COLUMN_TOLERANCE
#         groups[(span.get("page"), column)].append(span)

#     results = []

#     for (page, column), group in groups.items():
#         if len(group) < MIN_FONT_SAMPLES:
#             continue

#         signatures = Counter(font_signature(span) for span in group)
#         dominant_signature, dominant_count = signatures.most_common(1)[0]
#         dominance = dominant_count / len(group)
#         unusual_spans = []

#         if dominance >= FONT_DOMINANCE_THRESHOLD:
#             for span in group:
#                 signature = font_signature(span)
#                 if signature == dominant_signature:
#                     continue

#                 y_center = get_span_y_center(span)
#                 nearby_spans = [
#                     item for item in font_details
#                     if item.get("page") == page
#                     and item is not span
#                     and get_span_y_center(item) is not None
#                     and y_center is not None
#                     and abs(get_span_y_center(item) - y_center) <= ROW_Y_TOLERANCE
#                     and str(item.get("text", "")).strip()
#                     and not is_amount(item.get("text", ""))
#                 ]

#                 nearby_signatures = [font_signature(item) for item in nearby_spans]
#                 nearby_signature_counts = Counter(nearby_signatures)
#                 nearby_dominant = (
#                     nearby_signature_counts.most_common(1)[0][0]
#                     if nearby_signature_counts else None
#                 )

#                 font_status = get_font_resource_status(span, font_resources)
#                 differences = {
#                     "font_family_differs": signature[0] != dominant_signature[0],
#                     "font_size_differs": signature[1] != dominant_signature[1],
#                     "font_color_differs": signature[2] != dominant_signature[2],
#                     "bold_differs": signature[3] != dominant_signature[3],
#                     "italic_differs": signature[4] != dominant_signature[4]
#                 }

#                 unusual_spans.append({
#                     "text": span.get("text"),
#                     "font": span.get("font"),
#                     "size": span.get("size"),
#                     "color": span.get("color"),
#                     "bold": span.get("bold", bool((span.get("flags", 0) or 0) & 16)),
#                     "italic": span.get("italic", bool((span.get("flags", 0) or 0) & 2)),
#                     "position": span.get("position"),
#                     "column_font_differences": differences,
#                     "same_row_span_count": len(nearby_spans),
#                     "same_row_dominant_font_signature": nearby_dominant,
#                     "same_row_font_mismatch": (
#                         nearby_dominant is not None and signature != nearby_dominant
#                     ),
#                     "font_resource": font_status
#                 })

#         group_result = {
#             "page": page,
#             "column_anchor": column,
#             "sample_count": len(group),
#             "dominant_font": dominant_signature[0],
#             "dominant_size": dominant_signature[1],
#             "dominant_color": dominant_signature[2],
#             "dominant_bold": dominant_signature[3],
#             "dominant_italic": dominant_signature[4],
#             "dominance_ratio": round(dominance, 3),
#             "unusual_spans": unusual_spans
#         }

#         if unusual_spans:
#             add_finding(
#                 findings,
#                 "font_consistency",
#                 "medium",
#                 "A financial amount differs from the dominant font style in its approximate column. Same-row font context and PDF font-resource details are included as supporting evidence; visual review is required.",
#                 group_result
#             )

#         results.append(group_result)

#     return results


# def validate_financial_data(extraction, findings):
#     extraction = as_dict(extraction)
#     extraction_validation = as_dict(extraction.get("extraction_validation"))
#     balance_validation = as_dict(extraction.get("balance_validation"))
#     aggregation = as_dict(extraction.get("aggregation"))

#     extraction_issues = as_list(extraction_validation.get("issues"))
#     if extraction_issues:
#         add_finding(findings, "transaction_extraction", "high",
#                     "Some transaction rows or numeric values could not be extracted correctly.",
#                     {"issue_count": len(extraction_issues), "issues": extraction_issues})

#     skipped_rows = extraction_validation.get("skipped_rows", 0) or 0
#     if isinstance(skipped_rows, (int, float)) and skipped_rows > 0:
#         skipped_row_details = (
#             extraction_validation.get("skipped_row_details")
#             or extraction_validation.get("skipped_rows_details")
#             or []
#         )
#         add_finding(
#             findings,
#             "transaction_extraction",
#             "info",
#             f"{int(skipped_rows)} table row(s) could not be parsed as transactions. The row contents were not available for classification.",
#             {"skipped_rows": int(skipped_rows), "skipped_row_details": skipped_row_details}
#         )

#     balance_issues = as_list(balance_validation.get("issues"))
#     mismatches = [issue for issue in balance_issues
#                   if isinstance(issue, dict) and issue.get("status") == "balance_mismatch"]
#     if mismatches:
#         add_finding(findings, "balance_validation", "high",
#                     "One or more transaction balances do not match the calculated balances.",
#                     {"mismatch_count": len(mismatches), "mismatches": mismatches})

#     closing_validation = as_dict(balance_validation.get("closing_balance_validation"))
#     if closing_validation.get("status") == "failed":
#         add_finding(findings, "closing_balance_validation", "high",
#                     "The calculated closing balance does not match the extracted closing balance.",
#                     closing_validation)

#     inferred_opening = aggregation.get("opening_balance_inferred")
#     if inferred_opening is not None:
#         add_finding(findings, "balance_validation", "info",
#                     "The opening balance was inferred from the first transaction because it was not explicitly provided.",
#                     {"inferred_opening_balance": inferred_opening})

#     if not as_list(extraction.get("transactions")):
#         add_finding(findings, "transaction_extraction", "info",
#                     "No transaction records were available for financial validation on this page.",
#                     {"transaction_count": 0})


# def validate_metadata(forensic, findings):
#     forensic = as_dict(forensic)
#     metadata = as_dict(forensic.get("metadata_analysis"))
#     metadata_values = as_dict(metadata.get("metadata"))

#     metadata_evidence = {
#         "producer": metadata_values.get("producer"),
#         "creator": metadata_values.get("creator"),
#         "creation_date": metadata.get("creation_date"),
#         "modification_date": metadata.get("modification_date")
#     }

#     for item in as_list(metadata.get("findings")):
#         if isinstance(item, dict):
#             message = str(item.get("message") or item.get("finding") or item)
#             evidence = {**metadata_evidence, **as_dict(item.get("evidence"))}
#         else:
#             message = str(item)
#             evidence = metadata_evidence

#         severity = "medium" if "earlier than creation date" in message.lower() else "info"
#         add_finding(findings, "metadata", severity, message, evidence)



# def summarize_annotation(annotation):
#     annotation = as_dict(annotation)
#     keys = (
#         "page", "type", "author", "content", "date", "modification_date",
#         "position", "flags", "opacity", "stroke", "fill", "appearance_available"
#     )
#     return {key: annotation.get(key) for key in keys if key in annotation}


# def validate_annotations(forensic, financial_spans, findings):
#     forensic = as_dict(forensic)
#     annotation_data = as_dict(forensic.get("annotation_analysis"))
#     annotations = as_list(annotation_data.get("annotations"))
#     annotations_without_overlap = []

#     for annotation in annotations:
#         overlapping_spans = []
#         for span in financial_spans:
#             if span.get("page") != annotation.get("page"):
#                 continue
#             if rectangles_overlap(annotation.get("position"), span.get("position")):
#                 overlapping_spans.append({
#                     "text": span.get("text"),
#                     "font": span.get("font"),
#                     "position": span.get("position")
#                 })

#         if overlapping_spans:
#             add_finding(
#                 findings, "annotation_overlap", "medium",
#                 "A PDF annotation overlaps one or more financial amount fields. Visual review is required.",
#                 {
#                     "annotation": summarize_annotation(annotation),
#                     "overlapping_financial_text": overlapping_spans
#                 }
#             )
#         else:
#             annotations_without_overlap.append(annotation)

#     if annotations_without_overlap:
#         add_finding(
#             findings, "annotations", "info",
#             "PDF annotations were detected. Their actual appearance should be reviewed.",
#             {
#                 "count": len(annotations_without_overlap),
#                 "annotations": [summarize_annotation(item) for item in annotations_without_overlap]
#             }
#         )


# def validate_images(forensic, financial_spans, findings):
#     forensic = as_dict(forensic)
#     image_data = as_dict(forensic.get("image_analysis"))
#     for image in as_list(image_data.get("images")):
#         overlapping_spans = []
#         for span in financial_spans:
#             if span.get("page") != image.get("page"):
#                 continue
#             if rectangles_overlap(image.get("position"), span.get("position")):
#                 overlapping_spans.append({
#                     "text": span.get("text"),
#                     "position": span.get("position")
#                 })

#         if overlapping_spans:
#             add_finding(
#                 findings, "image_overlap", "medium",
#                 "An embedded image overlaps financial amount text. Visual review is required.",
#                 {"image": image, "overlapping_financial_text": overlapping_spans}
#             )

#     for image_finding in as_list(image_data.get("findings")):
#         add_finding(
#             findings, "image_coverage", "info",
#             "A large image coverage area was detected on a PDF page.",
#             image_finding
#         )


# def validate_text_overlaps(forensic, findings):
#     forensic = as_dict(forensic)
#     font_data = as_dict(forensic.get("font_and_text_analysis"))
#     overlapping_text = as_list(font_data.get("overlapping_text"))
#     if overlapping_text:
#         add_finding(
#             findings, "text_overlap", "info",
#             "Overlapping text spans were detected. These may be caused by normal PDF text layout and require visual review.",
#             {"overlap_count": len(overlapping_text), "overlapping_text": overlapping_text}
#         )


# def validate_font_findings(forensic, findings):
#     forensic = as_dict(forensic)
#     font_data = as_dict(forensic.get("font_and_text_analysis"))
#     rare_fonts = as_dict(font_data.get("rare_fonts"))
#     if rare_fonts:
#         add_finding(
#             findings, "rare_fonts", "info",
#             "Uncommon font usage was detected. This is not by itself evidence of tampering.",
#             rare_fonts
#         )


# def validate_document_structure(forensic, findings):
#     forensic = as_dict(forensic)
#     embedded_data = as_dict(forensic.get("embedded_file_analysis"))
#     signature_data = as_dict(forensic.get("signature_analysis"))
#     embedded_files = as_list(embedded_data.get("files"))
#     if embedded_files:
#         add_finding(
#             findings, "embedded_files", "info",
#             "The PDF contains embedded files that may need inspection.",
#             {"files": embedded_files}
#         )

#     signature_fields = as_list(signature_data.get("signatures"))
#     if signature_fields:
#         add_finding(
#             findings, "signature_fields", "info",
#             "Signature form fields were found. Their cryptographic validity has not been verified.",
#             {"signatures": signature_fields}
#         )

#     pages = as_list(forensic.get("page_structure_analysis"))
#     if pages:
#         dimensions = {(page.get("width"), page.get("height")) for page in pages}
#         if len(dimensions) > 1:
#             add_finding(
#                 findings, "page_structure", "info",
#                 "The PDF contains pages with different dimensions.",
#                 {
#                     "page_count": len(pages),
#                     "page_dimensions": [
#                         {"page": p.get("page"), "width": p.get("width"), "height": p.get("height")}
#                         for p in pages
#                     ]
#                 }
#             )


# def compact_value(value, max_items=5, max_string_length=300, depth=0):
#     if depth >= 4:
#         return str(value)[:max_string_length]
#     if isinstance(value, dict):
#         result = {}
#         for index, (key, item) in enumerate(value.items()):
#             if index >= 12:
#                 result["_remaining_fields"] = len(value) - 12
#                 break
#             result[key] = compact_value(item, max_items, max_string_length, depth + 1)
#         return result
#     if isinstance(value, (list, tuple)):
#         result = [
#             compact_value(item, max_items, max_string_length, depth + 1)
#             for item in value[:max_items]
#         ]
#         if len(value) > max_items:
#             result.append({"_remaining_items": len(value) - max_items})
#         return result
#     if isinstance(value, str):
#         return value[:max_string_length]
#     return value


# def finding_status(category_findings):
#     if any(item.get("severity") in ("high", "medium") for item in category_findings):
#         return "review_required"
#     if category_findings:
#         return "informational_findings"
#     return "no_significant_findings"


# def category_summary(findings, categories, checks_performed, metrics=None):
#     selected = [item for item in findings if item.get("category") in categories]
#     result = {
#         "checks_performed": checks_performed,
#         "status": finding_status(selected),
#         "finding_count": len(selected),
#         "observations": [
#             {
#                 "severity": item.get("severity"),
#                 "message": item.get("message"),
#                 "evidence": compact_value(item.get("evidence", {}))
#             }
#             for item in selected
#         ]
#     }
#     if metrics is not None:
#         result["metrics"] = metrics
#     return result


# def create_llm_input(extraction, findings, font_analysis, validation_status):
#     extraction = as_dict(extraction)
#     forensic = as_dict(extraction.get("forensic_analysis"))
#     aggregation = as_dict(extraction.get("aggregation"))
#     extraction_validation = as_dict(extraction.get("extraction_validation"))
#     balance_validation = as_dict(extraction.get("balance_validation"))
#     metadata = as_dict(forensic.get("metadata_analysis"))
#     metadata_values = as_dict(metadata.get("metadata"))
#     font_data = as_dict(forensic.get("font_and_text_analysis"))
#     image_data = as_dict(forensic.get("image_analysis"))
#     annotation_data = as_dict(forensic.get("annotation_analysis"))
#     embedded_data = as_dict(forensic.get("embedded_file_analysis"))
#     signature_data = as_dict(forensic.get("signature_analysis"))
#     pages = as_list(forensic.get("page_structure_analysis"))
#     annotation_list = as_list(annotation_data.get("annotations"))
#     annotation_types = Counter(str(as_dict(item).get("type", "unknown")) for item in annotation_list)
#     font_summary = as_dict(font_data.get("font_summary"))
#     font_size_summary = as_dict(font_data.get("font_size_summary"))
#     color_summary = as_dict(font_data.get("text_color_summary"))
#     rare_fonts = as_dict(font_data.get("rare_fonts"))
#     font_resources = as_list(font_data.get("font_resources"))
#     embedded_font_count = sum(1 for item in font_resources if item.get("embedded") is True)
#     unembedded_font_count = sum(1 for item in font_resources if item.get("embedded") is False)
#     subset_font_count = sum(1 for item in font_resources if item.get("subset_font") is True)
#     row_context_mismatch_count = sum(
#         1 for group in font_analysis
#         for span in group.get("unusual_spans", [])
#         if span.get("same_row_font_mismatch")
#     )
#     overlapping_text = as_list(font_data.get("overlapping_text"))
#     images = as_list(image_data.get("images"))
#     embedded_files = as_list(embedded_data.get("files"))
#     signature_fields = as_list(signature_data.get("signatures"))
#     severity_counts = Counter(as_dict(item).get("severity", "unknown") for item in findings)

#     analysis_summary = {
#         "transaction_validation": category_summary(
#             findings,
#             ["transaction_extraction", "balance_validation", "closing_balance_validation"],
#             [
#                 "Transaction row extraction",
#                 "Missing or invalid transaction values",
#                 "Credit and debit aggregation",
#                 "Running balance reconciliation",
#                 "Inferred opening balance",
#                 "Closing balance reconciliation"
#             ],
#             {
#                 "total_transactions": aggregation.get("total_transactions"),
#                 "total_credit": aggregation.get("total_credit"),
#                 "total_debit": aggregation.get("total_debit"),
#                 "inferred_opening_balance": aggregation.get("opening_balance_inferred"),
#                 "closing_balance": aggregation.get("closing_balance"),
#                 "net_movement": aggregation.get("net_movement"),
#                 "extraction_status": extraction_validation.get("status"),
#                 "balance_status": balance_validation.get("status"),
#                 "skipped_rows": extraction_validation.get("skipped_rows", 0)
#             }
#         ),
#         "metadata_validation": category_summary(
#             findings,
#             ["metadata"],
#             [
#                 "PDF producer information",
#                 "PDF creator information",
#                 "Creation date",
#                 "Modification date",
#                 "Creation and modification date consistency"
#             ],
#             {
#                 "producer": metadata_values.get("producer"),
#                 "creator": metadata_values.get("creator"),
#                 "creation_date": metadata.get("creation_date"),
#                 "modification_date": metadata.get("modification_date"),
#                 "metadata_fields_available": sorted(metadata_values.keys())
#             }
#         ),
#         "font_validation": category_summary(
#             findings,
#             ["font_consistency", "rare_fonts"],
#             [
#                 "Font usage and font frequency",
#                 "Font size distribution",
#                 "Text color distribution",
#                 "Rare or uncommon fonts",
#                 "Financial amount font consistency by approximate column",
#                 "Financial amount font comparison with same-row surrounding text",
#                 "PDF font resource embedding and subset inspection"
#             ],
#             {
#                 "font_count": len(font_summary),
#                 "font_size_count": len(font_size_summary),
#                 "text_color_count": len(color_summary),
#                 "rare_font_count": len(rare_fonts),
#                 "financial_column_groups_checked": len(font_analysis),
#                 "financial_amounts_with_same_row_font_mismatch": row_context_mismatch_count,
#                 "font_resource_count": len(font_resources),
#                 "embedded_font_resource_count": embedded_font_count,
#                 "unembedded_font_resource_count": unembedded_font_count,
#                 "subset_font_resource_count": subset_font_count
#             }
#         ),
#         "text_validation": category_summary(
#             findings,
#             ["text_overlap"],
#             ["Overlapping text span detection"],
#             {"overlapping_text_count": len(overlapping_text)}
#         ),
#         "annotation_validation": category_summary(
#             findings,
#             ["annotations", "annotation_overlap"],
#             [
#                 "PDF annotation detection",
#                 "Annotation type and position inspection",
#                 "Annotation overlap with financial amount text"
#             ],
#             {
#                 "annotation_count": len(annotation_list),
#                 "annotation_types": dict(annotation_types)
#             }
#         ),
#         "image_validation": category_summary(
#             findings,
#             ["image_overlap", "image_coverage"],
#             [
#                 "Embedded image detection",
#                 "Image dimensions and page position",
#                 "Image page coverage",
#                 "Image overlap with financial amount text"
#             ],
#             {
#                 "image_count": len(images),
#                 "large_image_coverage_findings": len(as_list(image_data.get("findings")))
#             }
#         ),
#         "document_structure_validation": category_summary(
#             findings,
#             ["page_structure"],
#             [
#                 "Page count and page dimensions",
#                 "Page rotation and page structure",
#                 "Text presence and character count",
#                 "Links and annotation counts"
#             ],
#             {
#                 "page_count": len(pages),
#                 "page_dimensions": [
#                     {
#                         "page": page.get("page"),
#                         "width": page.get("width"),
#                         "height": page.get("height"),
#                         "rotation": page.get("rotation")
#                     }
#                     for page in pages
#                 ]
#             }
#         ),
#         "embedded_file_validation": category_summary(
#             findings,
#             ["embedded_files"],
#             ["Embedded file presence", "Embedded file name, size and checksum"],
#             {"embedded_file_count": len(embedded_files)}
#         ),
#         "signature_validation": category_summary(
#             findings,
#             ["signature_fields"],
#             ["PDF signature form-field detection"],
#             {
#                 "signature_field_count": len(signature_fields),
#                 "cryptographic_validation_performed": False
#             }
#         )
#     }

#     return {
#         "document_information": {
#             "document_type": extraction.get("document_type"),
#             "file": forensic.get("file"),
#             "total_pages": forensic.get("total_pages"),
#             "pdf_version": forensic.get("pdf_version"),
#             "is_encrypted": forensic.get("is_encrypted")
#         },
#         "overall_rule_based_status": validation_status,
#         "transaction_summary": {
#             "total_transactions": aggregation.get("total_transactions"),
#             "total_credit": aggregation.get("total_credit"),
#             "total_debit": aggregation.get("total_debit"),
#             "opening_balance_inferred": aggregation.get("opening_balance_inferred"),
#             "closing_balance": aggregation.get("closing_balance"),
#             "net_movement": aggregation.get("net_movement")
#         },
#         "analysis_summary": analysis_summary,
#         "validation_summary": {
#             "total_findings": len(findings),
#             "severity_counts": dict(severity_counts)
#         },
#         "validation_findings": [
#             {
#                 "category": item.get("category"),
#                 "severity": item.get("severity"),
#                 "message": item.get("message"),
#                 "evidence": compact_value(item.get("evidence", {}))
#             }
#             for item in findings
#         ],
#         "limitations": [
#             "Rule-based findings are indicators and do not independently prove tampering.",
#             "Metadata can be modified and cannot establish document provenance.",
#             "Font differences, embedded-font status, subset-font names and text overlaps are indicators only; they require interpretation in the context of document layout and do not independently prove tampering.",
#             "Annotation or image overlap requires visual inspection.",
#             "A balanced transaction sequence does not prove that individual transaction values are authentic.",
#             "Signature field detection does not verify cryptographic signature validity.",
#             "This analysis does not establish whether the PDF was issued by the bank."
#         ]
#     }


# def validate_pdf(pdf_path, extraction=None):
#     if extraction is None:
#         extraction = analyze_digital_pdf(pdf_path)
#     extraction = as_dict(extraction)
#     forensic = as_dict(extraction.get("forensic_analysis"))
#     font_data = as_dict(forensic.get("font_and_text_analysis"))
#     font_details = as_list(font_data.get("font_details"))

#     findings = []
#     validate_financial_data(extraction, findings)
#     font_analysis = validate_font_consistency(font_details, forensic, findings)
#     validate_metadata(forensic, findings)

#     financial_spans = get_financial_spans(font_details)
#     validate_annotations(forensic, financial_spans, findings)
#     validate_images(forensic, financial_spans, findings)
#     validate_text_overlaps(forensic, findings)
#     validate_font_findings(forensic, findings)
#     validate_document_structure(forensic, findings)

#     severity_counts = Counter(item["severity"] for item in findings)
#     validation_status = (
#         "review_required"
#         if any(item["severity"] in ("high", "medium") for item in findings)
#         else "no_significant_rule_findings"
#     )

#     validation_report = {
#         "file": pdf_path,
#         "validation_status": validation_status,
#         "total_findings": len(findings),
#         "severity_counts": dict(severity_counts),
#         "findings": [
#             {
#                 "category": item["category"],
#                 "severity": item["severity"],
#                 "message": item["message"],
#                 "evidence": compact_value(
#                     item.get("evidence", {}),
#                     max_items=10,
#                     max_string_length=500
#                 )
#             }
#             for item in findings
#         ]
#     }

#     llm_input = create_llm_input(extraction, findings, font_analysis, validation_status)

#     with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
#         json.dump(validation_report, file, indent=2, ensure_ascii=False, default=str)

#     with open(LLM_INPUT_PATH, "w", encoding="utf-8") as file:
#         json.dump(llm_input, file, indent=2, ensure_ascii=False, default=str)

#     return validation_report, llm_input


# if __name__ == "__main__":
#     report, llm_input = validate_pdf(PDF_PATH)
#     print("Validation completed.")
#     print("Validation report:", OUTPUT_PATH)
#     print("LLM input:", LLM_INPUT_PATH)
#     print("Total findings:", report["total_findings"])
#     print("Status:", report["validation_status"])





import json
import re
from collections import Counter, defaultdict

from digital_pdf_extraction import analyze_digital_pdf

PDF_PATH = "/home/geogo/swati_workspace/Document_classifier/text_quality/EXTRACTION_CODE/statement.pdf"
OUTPUT_PATH = "validation_report.json"
LLM_INPUT_PATH = "llm_input.json"

MIN_FONT_SAMPLES = 5
FONT_DOMINANCE_THRESHOLD = 0.80
COLUMN_TOLERANCE = 20
ROW_Y_TOLERANCE = 4


def as_dict(value):
    return value if isinstance(value, dict) else {}


def as_list(value):
    return value if isinstance(value, (list, tuple)) else []


def add_finding(findings, category, severity, message, evidence=None):
    findings.append({
        "category": category,
        "severity": severity,
        "message": message,
        "evidence": evidence if evidence is not None else {}
    })


def get_rect(position):
    if not position or len(position) != 4:
        return None
    try:
        import fitz
        return fitz.Rect(position)
    except Exception:
        return None


def rectangles_overlap(first, second):
    rect1 = get_rect(first)
    rect2 = get_rect(second)
    return bool(rect1 and rect2 and rect1.intersects(rect2))


def is_amount(text):
    text = str(text).strip().replace(",", "").replace(" ", "")
    return bool(re.fullmatch(r"[-+]?\d+\.\d{2}", text))


def get_financial_spans(font_details):
    return [
        span for span in as_list(font_details)
        if isinstance(span, dict)
        and is_amount(span.get("text", ""))
        and isinstance(span.get("position"), (list, tuple))
        and len(span["position"]) == 4
    ]


def normalize_font_name(name):
    return re.sub(r"^[A-Z]{6}\+", "", str(name or "")).strip().lower()


def font_signature(span):
    flags = span.get("flags", 0) or 0
    return (
        normalize_font_name(span.get("font")),
        round(float(span.get("size", 0) or 0), 2),
        span.get("color"),
        bool(span.get("bold", bool(flags & 16))),
        bool(span.get("italic", bool(flags & 2)))
    )


def get_span_y_center(span):
    position = span.get("position", [])
    if not isinstance(position, (list, tuple)) or len(position) != 4:
        return None
    try:
        return (float(position[1]) + float(position[3])) / 2
    except (TypeError, ValueError):
        return None


def get_font_resource_status(span, font_resources):
    target_font = normalize_font_name(span.get("font"))
    matching_resources = [
        resource for resource in font_resources
        if resource.get("page") == span.get("page")
        and normalize_font_name(
            resource.get("font_name") or resource.get("basefont")
        ) == target_font
    ]

    if not matching_resources:
        return {
            "resource_found": False,
            "embedded": None,
            "subset_font": None,
            "font_type": None
        }

    resource = matching_resources[0]
    return {
        "resource_found": True,
        "embedded": resource.get("embedded"),
        "subset_font": resource.get("subset_font"),
        "font_type": resource.get("font_type"),
        "xref": resource.get("xref")
    }


def validate_font_consistency(font_details, forensic, findings):
    financial_spans = get_financial_spans(font_details)
    font_resources = as_list(
        as_dict(as_dict(forensic).get("font_and_text_analysis")).get(
            "font_resources"
        )
    )

    groups = defaultdict(list)

    for span in financial_spans:
        position = span.get("position", [])
        try:
            right_edge = float(position[2])
        except (TypeError, ValueError, IndexError):
            continue
        column = round(right_edge / COLUMN_TOLERANCE) * COLUMN_TOLERANCE
        groups[(span.get("page"), column)].append(span)

    results = []

    for (page, column), group in groups.items():
        if len(group) < MIN_FONT_SAMPLES:
            continue

        signatures = Counter(font_signature(span) for span in group)
        dominant_signature, dominant_count = signatures.most_common(1)[0]
        dominance = dominant_count / len(group)
        unusual_spans = []

        if dominance >= FONT_DOMINANCE_THRESHOLD:
            for span in group:
                signature = font_signature(span)
                if signature == dominant_signature:
                    continue

                y_center = get_span_y_center(span)
                nearby_spans = [
                    item for item in font_details
                    if item.get("page") == page
                    and item is not span
                    and get_span_y_center(item) is not None
                    and y_center is not None
                    and abs(get_span_y_center(item) - y_center) <= ROW_Y_TOLERANCE
                    and str(item.get("text", "")).strip()
                    and not is_amount(item.get("text", ""))
                ]

                nearby_signatures = [font_signature(item) for item in nearby_spans]
                nearby_signature_counts = Counter(nearby_signatures)
                nearby_dominant = (
                    nearby_signature_counts.most_common(1)[0][0]
                    if nearby_signature_counts else None
                )

                font_status = get_font_resource_status(span, font_resources)
                differences = {
                    "font_family_differs": signature[0] != dominant_signature[0],
                    "font_size_differs": signature[1] != dominant_signature[1],
                    "font_color_differs": signature[2] != dominant_signature[2],
                    "bold_differs": signature[3] != dominant_signature[3],
                    "italic_differs": signature[4] != dominant_signature[4]
                }

                unusual_spans.append({
                    "text": span.get("text"),
                    "font": span.get("font"),
                    "size": span.get("size"),
                    "color": span.get("color"),
                    "bold": span.get("bold", bool((span.get("flags", 0) or 0) & 16)),
                    "italic": span.get("italic", bool((span.get("flags", 0) or 0) & 2)),
                    "position": span.get("position"),
                    "column_font_differences": differences,
                    "same_row_span_count": len(nearby_spans),
                    "same_row_dominant_font_signature": nearby_dominant,
                    "same_row_font_mismatch": (
                        nearby_dominant is not None and signature != nearby_dominant
                    ),
                    "font_resource": font_status
                })

        group_result = {
            "page": page,
            "column_anchor": column,
            "sample_count": len(group),
            "dominant_font": dominant_signature[0],
            "dominant_size": dominant_signature[1],
            "dominant_color": dominant_signature[2],
            "dominant_bold": dominant_signature[3],
            "dominant_italic": dominant_signature[4],
            "dominance_ratio": round(dominance, 3),
            "unusual_spans": unusual_spans
        }

        if unusual_spans:
            add_finding(
                findings,
                "font_consistency",
                "medium",
                "A financial amount differs from the dominant font style in its approximate column. Same-row font context and PDF font-resource details are included as supporting evidence; visual review is required.",
                group_result
            )

        results.append(group_result)

    return results


def validate_financial_data(extraction, findings):
    extraction = as_dict(extraction)
    extraction_validation = as_dict(extraction.get("extraction_validation"))
    balance_validation = as_dict(extraction.get("balance_validation"))
    aggregation = as_dict(extraction.get("aggregation"))
    table_analysis = as_dict(extraction.get("transaction_table_analysis"))

    table_status = str(table_analysis.get("status") or "unknown").lower()
    transactions = as_list(extraction.get("transactions"))
    extraction_issues = as_list(extraction_validation.get("issues"))
    skipped_rows = extraction_validation.get("skipped_rows", 0) or 0

    # Transaction extraction issues are meaningful only when a transaction
    # table or transaction-like rows were actually detected.
    if table_status == "rows_unrecognized":
        if extraction_issues:
            add_finding(
                findings,
                "transaction_extraction",
                "high",
                "Transaction-like table rows were detected, but one or more rows could not be parsed into complete transaction records.",
                {
                    "issue_count": len(extraction_issues),
                    "issues": extraction_issues,
                    "table_analysis": table_analysis
                }
            )
        if isinstance(skipped_rows, (int, float)) and skipped_rows > 0:
            skipped_row_details = (
                extraction_validation.get("skipped_row_details")
                or extraction_validation.get("skipped_rows_details")
                or []
            )
            add_finding(
                findings,
                "transaction_extraction",
                "info",
                f"{int(skipped_rows)} row(s) in the detected transaction table were not parsed as transactions. Their contents must be reviewed before classifying them.",
                {
                    "skipped_rows": int(skipped_rows),
                    "skipped_row_details": skipped_row_details,
                    "table_analysis": table_analysis
                }
            )
    elif table_status == "transactions_found":
        if extraction_issues:
            add_finding(
                findings,
                "transaction_extraction",
                "medium",
                "Some rows or transaction values could not be parsed even though transaction records were extracted.",
                {"issue_count": len(extraction_issues), "issues": extraction_issues}
            )
        if isinstance(skipped_rows, (int, float)) and skipped_rows > 0:
            add_finding(
                findings,
                "transaction_extraction",
                "info",
                f"{int(skipped_rows)} additional row(s) were not parsed as transactions. Their contents have not been classified.",
                {"skipped_rows": int(skipped_rows)}
            )
    elif table_status == "not_present":
        # A statement is not required to contain transaction tables.
        pass
    elif table_status == "empty":
        # Header-only transaction tables are valid; there are no rows to reconcile.
        pass
    else:
        # Backward-compatible handling for older extraction outputs that do not
        # contain transaction_table_analysis. Do not infer that data is absent.
        if extraction_issues:
            add_finding(
                findings,
                "transaction_extraction",
                "medium",
                "The transaction parser reported extraction issues, but the transaction-table structure was not identified.",
                {"issue_count": len(extraction_issues), "issues": extraction_issues}
            )

    balance_issues = as_list(balance_validation.get("issues"))
    mismatches = [
        issue for issue in balance_issues
        if isinstance(issue, dict) and issue.get("status") == "balance_mismatch"
    ]
    if mismatches:
        add_finding(
            findings,
            "balance_validation",
            "high",
            "One or more transaction running balances do not match the calculated balances.",
            {"mismatch_count": len(mismatches), "mismatches": mismatches}
        )

    closing_validation = as_dict(balance_validation.get("closing_balance_validation"))
    if closing_validation.get("status") == "failed":
        add_finding(
            findings,
            "closing_balance_validation",
            "high",
            "The calculated closing balance does not match the extracted closing balance.",
            closing_validation
        )

    inferred_opening = aggregation.get("opening_balance_inferred")
    if inferred_opening is not None:
        add_finding(
            findings,
            "balance_validation",
            "info",
            "The opening balance was inferred from the first transaction because it was not explicitly provided.",
            {"inferred_opening_balance": inferred_opening}
        )


def validate_metadata(forensic, findings):
    forensic = as_dict(forensic)
    metadata = as_dict(forensic.get("metadata_analysis"))
    metadata_values = as_dict(metadata.get("metadata"))

    metadata_evidence = {
        "producer": metadata_values.get("producer"),
        "creator": metadata_values.get("creator"),
        "creation_date": metadata.get("creation_date"),
        "modification_date": metadata.get("modification_date")
    }

    for item in as_list(metadata.get("findings")):
        if isinstance(item, dict):
            message = str(item.get("message") or item.get("finding") or item)
            evidence = {**metadata_evidence, **as_dict(item.get("evidence"))}
        else:
            message = str(item)
            evidence = metadata_evidence

        severity = "medium" if "earlier than creation date" in message.lower() else "info"
        add_finding(findings, "metadata", severity, message, evidence)



def summarize_annotation(annotation):
    annotation = as_dict(annotation)
    keys = (
        "page", "type", "author", "content", "date", "modification_date",
        "position", "flags", "opacity", "stroke", "fill", "appearance_available"
    )
    return {key: annotation.get(key) for key in keys if key in annotation}


def validate_annotations(forensic, financial_spans, findings):
    forensic = as_dict(forensic)
    annotation_data = as_dict(forensic.get("annotation_analysis"))
    annotations = as_list(annotation_data.get("annotations"))
    annotations_without_overlap = []

    for annotation in annotations:
        overlapping_spans = []
        for span in financial_spans:
            if span.get("page") != annotation.get("page"):
                continue
            if rectangles_overlap(annotation.get("position"), span.get("position")):
                overlapping_spans.append({
                    "text": span.get("text"),
                    "font": span.get("font"),
                    "position": span.get("position")
                })

        if overlapping_spans:
            add_finding(
                findings, "annotation_overlap", "medium",
                "A PDF annotation overlaps one or more financial amount fields. Visual review is required.",
                {
                    "annotation": summarize_annotation(annotation),
                    "overlapping_financial_text": overlapping_spans
                }
            )
        else:
            annotations_without_overlap.append(annotation)

    if annotations_without_overlap:
        add_finding(
            findings, "annotations", "info",
            "PDF annotations were detected. Their actual appearance should be reviewed.",
            {
                "count": len(annotations_without_overlap),
                "annotations": [summarize_annotation(item) for item in annotations_without_overlap]
            }
        )


def validate_images(forensic, financial_spans, findings):
    forensic = as_dict(forensic)
    image_data = as_dict(forensic.get("image_analysis"))
    for image in as_list(image_data.get("images")):
        overlapping_spans = []
        for span in financial_spans:
            if span.get("page") != image.get("page"):
                continue
            if rectangles_overlap(image.get("position"), span.get("position")):
                overlapping_spans.append({
                    "text": span.get("text"),
                    "position": span.get("position")
                })

        if overlapping_spans:
            add_finding(
                findings, "image_overlap", "medium",
                "An embedded image overlaps financial amount text. Visual review is required.",
                {"image": image, "overlapping_financial_text": overlapping_spans}
            )

    for image_finding in as_list(image_data.get("findings")):
        add_finding(
            findings, "image_coverage", "info",
            "A large image coverage area was detected on a PDF page.",
            image_finding
        )


def validate_text_overlaps(forensic, findings):
    forensic = as_dict(forensic)
    font_data = as_dict(forensic.get("font_and_text_analysis"))
    overlapping_text = as_list(font_data.get("overlapping_text"))
    if overlapping_text:
        add_finding(
            findings, "text_overlap", "info",
            "Overlapping text spans were detected. These may be caused by normal PDF text layout and require visual review.",
            {"overlap_count": len(overlapping_text), "overlapping_text": overlapping_text}
        )


def validate_font_findings(forensic, findings):
    forensic = as_dict(forensic)
    font_data = as_dict(forensic.get("font_and_text_analysis"))
    rare_fonts = as_dict(font_data.get("rare_fonts"))
    if rare_fonts:
        add_finding(
            findings, "rare_fonts", "info",
            "Uncommon font usage was detected. This is not by itself evidence of tampering.",
            rare_fonts
        )


def validate_document_structure(forensic, findings):
    forensic = as_dict(forensic)
    embedded_data = as_dict(forensic.get("embedded_file_analysis"))
    signature_data = as_dict(forensic.get("signature_analysis"))
    embedded_files = as_list(embedded_data.get("files"))
    if embedded_files:
        add_finding(
            findings, "embedded_files", "info",
            "The PDF contains embedded files that may need inspection.",
            {"files": embedded_files}
        )

    signature_fields = as_list(signature_data.get("signatures"))
    if signature_fields:
        add_finding(
            findings, "signature_fields", "info",
            "Signature form fields were found. Their cryptographic validity has not been verified.",
            {"signatures": signature_fields}
        )

    pages = as_list(forensic.get("page_structure_analysis"))
    if pages:
        dimensions = {(page.get("width"), page.get("height")) for page in pages}
        if len(dimensions) > 1:
            add_finding(
                findings, "page_structure", "info",
                "The PDF contains pages with different dimensions.",
                {
                    "page_count": len(pages),
                    "page_dimensions": [
                        {"page": p.get("page"), "width": p.get("width"), "height": p.get("height")}
                        for p in pages
                    ]
                }
            )


def compact_value(value, max_items=5, max_string_length=300, depth=0):
    if depth >= 4:
        return str(value)[:max_string_length]
    if isinstance(value, dict):
        result = {}
        for index, (key, item) in enumerate(value.items()):
            if index >= 12:
                result["_remaining_fields"] = len(value) - 12
                break
            result[key] = compact_value(item, max_items, max_string_length, depth + 1)
        return result
    if isinstance(value, (list, tuple)):
        result = [
            compact_value(item, max_items, max_string_length, depth + 1)
            for item in value[:max_items]
        ]
        if len(value) > max_items:
            result.append({"_remaining_items": len(value) - max_items})
        return result
    if isinstance(value, str):
        return value[:max_string_length]
    return value


def finding_status(category_findings):
    if any(item.get("severity") in ("high", "medium") for item in category_findings):
        return "review_required"
    if category_findings:
        return "informational_findings"
    return "no_significant_findings"


def category_summary(findings, categories, checks_performed, metrics=None):
    selected = [item for item in findings if item.get("category") in categories]
    result = {
        "checks_performed": checks_performed,
        "status": finding_status(selected),
        "finding_count": len(selected),
        "observations": [
            {
                "severity": item.get("severity"),
                "message": item.get("message"),
                "evidence": compact_value(item.get("evidence", {}))
            }
            for item in selected
        ]
    }
    if metrics is not None:
        result["metrics"] = metrics
    return result


def create_llm_input(extraction, findings, font_analysis, validation_status):
    extraction = as_dict(extraction)
    forensic = as_dict(extraction.get("forensic_analysis"))
    aggregation = as_dict(extraction.get("aggregation"))
    extraction_validation = as_dict(extraction.get("extraction_validation"))
    table_analysis = as_dict(extraction.get("transaction_table_analysis"))
    balance_validation = as_dict(extraction.get("balance_validation"))
    metadata = as_dict(forensic.get("metadata_analysis"))
    metadata_values = as_dict(metadata.get("metadata"))
    font_data = as_dict(forensic.get("font_and_text_analysis"))
    image_data = as_dict(forensic.get("image_analysis"))
    annotation_data = as_dict(forensic.get("annotation_analysis"))
    embedded_data = as_dict(forensic.get("embedded_file_analysis"))
    signature_data = as_dict(forensic.get("signature_analysis"))
    pages = as_list(forensic.get("page_structure_analysis"))
    annotation_list = as_list(annotation_data.get("annotations"))
    annotation_types = Counter(str(as_dict(item).get("type", "unknown")) for item in annotation_list)
    font_summary = as_dict(font_data.get("font_summary"))
    font_size_summary = as_dict(font_data.get("font_size_summary"))
    color_summary = as_dict(font_data.get("text_color_summary"))
    rare_fonts = as_dict(font_data.get("rare_fonts"))
    font_resources = as_list(font_data.get("font_resources"))
    embedded_font_count = sum(1 for item in font_resources if item.get("embedded") is True)
    unembedded_font_count = sum(1 for item in font_resources if item.get("embedded") is False)
    subset_font_count = sum(1 for item in font_resources if item.get("subset_font") is True)
    row_context_mismatch_count = sum(
        1 for group in font_analysis
        for span in group.get("unusual_spans", [])
        if span.get("same_row_font_mismatch")
    )
    overlapping_text = as_list(font_data.get("overlapping_text"))
    images = as_list(image_data.get("images"))
    embedded_files = as_list(embedded_data.get("files"))
    signature_fields = as_list(signature_data.get("signatures"))
    severity_counts = Counter(as_dict(item).get("severity", "unknown") for item in findings)

    analysis_summary = {
        "transaction_validation": category_summary(
            findings,
            ["transaction_extraction", "balance_validation", "closing_balance_validation"],
            [
                "Transaction-table detection",
                "Transaction row extraction when transaction rows are present",
                "Missing or invalid transaction values when applicable",
                "Credit and debit aggregation when applicable",
                "Running balance reconciliation when applicable",
                "Inferred opening balance when applicable",
                "Closing balance reconciliation when applicable"
            ],
            {
                "total_transactions": aggregation.get("total_transactions"),
                "total_credit": aggregation.get("total_credit"),
                "total_debit": aggregation.get("total_debit"),
                "inferred_opening_balance": aggregation.get("opening_balance_inferred"),
                "closing_balance": aggregation.get("closing_balance"),
                "net_movement": aggregation.get("net_movement"),
                "extraction_status": extraction_validation.get("status"),
                "balance_status": balance_validation.get("status"),
                "skipped_rows": extraction_validation.get("skipped_rows", 0),
                "transaction_table_status": table_analysis.get("status", "unknown"),
                "transaction_table_detected": table_analysis.get("transaction_table_detected"),
                "pages_with_transaction_tables": table_analysis.get("pages_with_transaction_tables"),
                "detected_tables": table_analysis.get("detected_tables"),
                "parsed_transaction_count": table_analysis.get("parsed_transaction_count"),
                "unparsed_transaction_row_count": table_analysis.get("unparsed_transaction_row_count")
            }
        ),
        "metadata_validation": category_summary(
            findings,
            ["metadata"],
            [
                "PDF producer information",
                "PDF creator information",
                "Creation date",
                "Modification date",
                "Creation and modification date consistency"
            ],
            {
                "producer": metadata_values.get("producer"),
                "creator": metadata_values.get("creator"),
                "creation_date": metadata.get("creation_date"),
                "modification_date": metadata.get("modification_date"),
                "metadata_fields_available": sorted(metadata_values.keys())
            }
        ),
        "font_validation": category_summary(
            findings,
            ["font_consistency", "rare_fonts"],
            [
                "Font usage and font frequency",
                "Font size distribution",
                "Text color distribution",
                "Rare or uncommon fonts",
                "Financial amount font consistency by approximate column",
                "Financial amount font comparison with same-row surrounding text",
                "PDF font resource embedding and subset inspection"
            ],
            {
                "font_count": len(font_summary),
                "font_size_count": len(font_size_summary),
                "text_color_count": len(color_summary),
                "rare_font_count": len(rare_fonts),
                "financial_column_groups_checked": len(font_analysis),
                "financial_amounts_with_same_row_font_mismatch": row_context_mismatch_count,
                "font_resource_count": len(font_resources),
                "embedded_font_resource_count": embedded_font_count,
                "unembedded_font_resource_count": unembedded_font_count,
                "subset_font_resource_count": subset_font_count
            }
        ),
        "text_validation": category_summary(
            findings,
            ["text_overlap"],
            ["Overlapping text span detection"],
            {"overlapping_text_count": len(overlapping_text)}
        ),
        "annotation_validation": category_summary(
            findings,
            ["annotations", "annotation_overlap"],
            [
                "PDF annotation detection",
                "Annotation type and position inspection",
                "Annotation overlap with financial amount text"
            ],
            {
                "annotation_count": len(annotation_list),
                "annotation_types": dict(annotation_types)
            }
        ),
        "image_validation": category_summary(
            findings,
            ["image_overlap", "image_coverage"],
            [
                "Embedded image detection",
                "Image dimensions and page position",
                "Image page coverage",
                "Image overlap with financial amount text"
            ],
            {
                "image_count": len(images),
                "large_image_coverage_findings": len(as_list(image_data.get("findings")))
            }
        ),
        "document_structure_validation": category_summary(
            findings,
            ["page_structure"],
            [
                "Page count and page dimensions",
                "Page rotation and page structure",
                "Text presence and character count",
                "Links and annotation counts"
            ],
            {
                "page_count": len(pages),
                "page_dimensions": [
                    {
                        "page": page.get("page"),
                        "width": page.get("width"),
                        "height": page.get("height"),
                        "rotation": page.get("rotation")
                    }
                    for page in pages
                ]
            }
        ),
        "embedded_file_validation": category_summary(
            findings,
            ["embedded_files"],
            ["Embedded file presence", "Embedded file name, size and checksum"],
            {"embedded_file_count": len(embedded_files)}
        ),
        "signature_validation": category_summary(
            findings,
            ["signature_fields"],
            ["PDF signature form-field detection"],
            {
                "signature_field_count": len(signature_fields),
                "cryptographic_validation_performed": False
            }
        )
    }

    return {
        "document_information": {
            "document_type": extraction.get("document_type"),
            "file": forensic.get("file"),
            "total_pages": forensic.get("total_pages"),
            "pdf_version": forensic.get("pdf_version"),
            "is_encrypted": forensic.get("is_encrypted")
        },
        "overall_rule_based_status": validation_status,
        "transaction_summary": {
            "transaction_table_status": table_analysis.get("status", "unknown"),
            "transaction_table_detected": table_analysis.get("transaction_table_detected"),
            "total_transactions": aggregation.get("total_transactions"),
            "total_credit": aggregation.get("total_credit"),
            "total_debit": aggregation.get("total_debit"),
            "opening_balance_inferred": aggregation.get("opening_balance_inferred"),
            "closing_balance": aggregation.get("closing_balance"),
            "net_movement": aggregation.get("net_movement")
        },
        "analysis_summary": analysis_summary,
        "validation_summary": {
            "total_findings": len(findings),
            "severity_counts": dict(severity_counts)
        },
        "validation_findings": [
            {
                "category": item.get("category"),
                "severity": item.get("severity"),
                "message": item.get("message"),
                "evidence": compact_value(item.get("evidence", {}))
            }
            for item in findings
        ],
        "limitations": [
            "Rule-based findings are indicators and do not independently prove tampering.",
            "Metadata can be modified and cannot establish document provenance.",
            "Font differences, embedded-font status, subset-font names and text overlaps are indicators only; they require interpretation in the context of document layout and do not independently prove tampering.",
            "Annotation or image overlap requires visual inspection.",
            "A balanced transaction sequence does not prove that individual transaction values are authentic.",
            "Signature field detection does not verify cryptographic signature validity.",
            "This analysis does not establish whether the PDF was issued by the bank."
        ]
    }


def validate_pdf(pdf_path, extraction=None):
    if extraction is None:
        extraction = analyze_digital_pdf(pdf_path)
    extraction = as_dict(extraction)
    forensic = as_dict(extraction.get("forensic_analysis"))
    font_data = as_dict(forensic.get("font_and_text_analysis"))
    font_details = as_list(font_data.get("font_details"))

    findings = []
    validate_financial_data(extraction, findings)
    font_analysis = validate_font_consistency(font_details, forensic, findings)
    validate_metadata(forensic, findings)

    financial_spans = get_financial_spans(font_details)
    validate_annotations(forensic, financial_spans, findings)
    validate_images(forensic, financial_spans, findings)
    validate_text_overlaps(forensic, findings)
    validate_font_findings(forensic, findings)
    validate_document_structure(forensic, findings)

    severity_counts = Counter(item["severity"] for item in findings)
    validation_status = (
        "review_required"
        if any(item["severity"] in ("high", "medium") for item in findings)
        else "no_significant_rule_findings"
    )

    validation_report = {
        "file": pdf_path,
        "validation_status": validation_status,
        "total_findings": len(findings),
        "severity_counts": dict(severity_counts),
        "findings": [
            {
                "category": item["category"],
                "severity": item["severity"],
                "message": item["message"],
                "evidence": compact_value(
                    item.get("evidence", {}),
                    max_items=10,
                    max_string_length=500
                )
            }
            for item in findings
        ]
    }

    llm_input = create_llm_input(extraction, findings, font_analysis, validation_status)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(validation_report, file, indent=2, ensure_ascii=False, default=str)

    with open(LLM_INPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(llm_input, file, indent=2, ensure_ascii=False, default=str)

    return validation_report, llm_input


if __name__ == "__main__":
    PDF_PATH = "/home/geogo/swati_workspace/Document_classifier/text_quality/EXTRACTION_CODE/statement.pdf"
    report, llm_input = validate_pdf(PDF_PATH)
    print("Validation completed.")
    print("Validation report:", OUTPUT_PATH)
    print("LLM input:", LLM_INPUT_PATH)
    print("Total findings:", report["total_findings"])
    print("Status:", report["validation_status"])
