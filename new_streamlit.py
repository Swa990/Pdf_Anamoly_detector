# # """
# # Web UI for the bank statement extractor.

# #     pip install streamlit pandas openpyxl
# #     streamlit run app.py

# # Keep this file in the same folder as extract_statement.py and your .env.
# # """
# # import io
# # import json
# # import os
# # import tempfile
# # from pathlib import Path

# # import fitz
# # import pandas as pd
# # import streamlit as st
# # from dotenv import load_dotenv
# # from openai import OpenAI

# # import extraction as ex

# # load_dotenv()
# # st.set_page_config(page_title="Bank Statement Extractor", layout="wide")
# # st.title("Bank Statement Extractor")


# # @st.cache_resource
# # def get_client():
# #     return OpenAI(base_url=os.environ["VLM_API_ENDPOINT"],
# #                   api_key=os.environ["VLM_API_TOKEN"], timeout=300)


# # def page_image(data: bytes, name: str, page_no: int) -> bytes:
# #     if name.lower().endswith(".pdf"):
# #         doc = fitz.open(stream=data, filetype="pdf")
# #         return doc.load_page(page_no - 1).get_pixmap(dpi=110).tobytes("png")
# #     return data


# # def unique(cols):
# #     seen, out = {}, []
# #     for c in cols:
# #         c = c or "col"
# #         seen[c] = seen.get(c, 0) + 1
# #         out.append(c if seen[c] == 1 else f"{c} ({seen[c]})")
# #     return out


# # def to_df(columns, rows):
# #     return pd.DataFrame(rows, columns=unique(columns))


# # # ------------------------------------------------------------------ upload
# # upload = st.file_uploader("Upload a bank statement (PDF or image)",
# #                           type=["pdf", "png", "jpg", "jpeg", "webp"])

# # if upload and st.button("Extract", type="primary"):
# #     work = Path(tempfile.mkdtemp())
# #     src = work / upload.name
# #     src.write_bytes(upload.getvalue())
# #     with st.spinner("Reading document... this can take a minute per page"):
# #         ex.process_file(get_client(), os.environ["VLM_MODEL_NAME"], src,
# #                         work / "out", ex.DPI, ex.USE_TEXT_HINT)
# #     st.session_state["result"] = json.loads(
# #         (work / "out" / src.stem / "result.json").read_text(encoding="utf-8"))
# #     st.session_state["bytes"] = upload.getvalue()
# #     st.session_state["name"] = upload.name

# # result = st.session_state.get("result")
# # if not result:
# #     st.info("Upload a file and click Extract.")
# #     st.stop()

# # raw, name = st.session_state["bytes"], st.session_state["name"]
# # tables = result["merged_tables"]
# # n_rows = sum(len(t["rows"]) for t in tables)

# # c1, c2, c3, c4 = st.columns(4)
# # c1.metric("Pages", len(result["pages"]))
# # c2.metric("Tables", len(tables))
# # c3.metric("Table rows", n_rows)
# # c4.metric("Balance warnings", len(result["validation"]))

# # tab_pages, tab_tables, tab_checks, tab_json = st.tabs(
# #     ["Page by page", "All tables", "Checks", "Raw JSON"])

# # # ------------------------------------------------- page by page (side by side)
# # with tab_pages:
# #     page_no = st.selectbox("Page", [p["page"] for p in result["pages"]])
# #     page = next(p for p in result["pages"] if p["page"] == page_no)
# #     left, right = st.columns([1, 1.3])
# #     left.image(page_image(raw, name, page_no), caption=f"Original, page {page_no}")
# #     with right:
# #         if page.get("error"):
# #             st.error(page["error"])
# #         if page["fields"]:
# #             st.subheader("Details")
# #             st.dataframe(pd.DataFrame(page["fields"]), hide_index=True,
# #                          use_container_width=True)
# #         for i, t in enumerate(page["tables"], start=1):
# #             st.subheader(t["title"] or f"Table {i}")
# #             st.dataframe(to_df(t["columns"], t["rows"]), hide_index=True,
# #                          use_container_width=True)
# #         if page.get("other_text"):
# #             with st.expander("Other text on this page"):
# #                 st.text(page["other_text"])

# # # ------------------------------------------- merged, editable tables + export
# # with tab_tables:
# #     st.caption("Cells are editable. Fix any mistake, then download.")
# #     edited = []
# #     for i, t in enumerate(tables, start=1):
# #         pages = ", ".join(map(str, sorted(set(t["pages"]))))
# #         st.subheader(f"{t['title'] or f'Table {i}'} (pages {pages})")
# #         edited.append(st.data_editor(to_df(t["columns"], t["rows"]),
# #                                      key=f"tbl_{i}", hide_index=True,
# #                                      use_container_width=True, num_rows="dynamic"))

# #     buf = io.BytesIO()
# #     with pd.ExcelWriter(buf, engine="openpyxl") as xw:
# #         for i, df in enumerate(edited, start=1):
# #             df.to_excel(xw, sheet_name=f"Table {i}"[:31], index=False)
# #     d1, d2 = st.columns(2)
# #     d1.download_button("Download Excel", buf.getvalue(),
# #                        file_name=f"{Path(name).stem}.xlsx",
# #                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
# #     d2.download_button("Download JSON", json.dumps(result, indent=2, ensure_ascii=False),
# #                        file_name=f"{Path(name).stem}.json", mime="application/json")

# # # ------------------------------------------------------------------- checks
# # with tab_checks:
# #     if result["validation"]:
# #         st.warning("These rows do not satisfy: previous balance + amount = balance. "
# #                    "Compare them with the original page.")
# #         st.dataframe(pd.DataFrame(result["validation"]), hide_index=True,
# #                      use_container_width=True)
# #     else:
# #         st.success("Running balance is consistent on every row.")

# # with tab_json:
# #     st.json(result, expanded=False)






# import hashlib
# import json
# import tempfile
# import traceback
# from pathlib import Path

# import fitz
# import pandas as pd
# import streamlit as st

# import orchestrator


# st.set_page_config(page_title="Bank Statement Extractor", layout="wide")
# st.title("Bank Statement Extractor")


# def page_image(data: bytes, name: str, page_no: int) -> bytes:
#     if name.lower().endswith(".pdf"):
#         doc = fitz.open(stream=data, filetype="pdf")
#         try:
#             return doc.load_page(page_no - 1).get_pixmap(dpi=110).tobytes("png")
#         finally:
#             doc.close()
#     return data


# def display_document_info(extraction):
#     document_info = extraction.get("document_information") or {}

#     st.subheader("Document Information")

#     field_labels = {
#         "customer_name": "Customer Name",
#         "customer_id": "Customer ID",
#         "address": "Address",
#         "branch": "Branch",
#         "account_number": "Account Number",
#         "account_currency": "Account Currency"
#     }

#     fields = list(field_labels.items())

#     for i in range(0, len(fields), 2):
#         col1, col2 = st.columns(2)

#         for col, (key, label) in zip([col1, col2], fields[i:i + 2]):
#             value = document_info.get(key)

#             with col:
#                 st.markdown(f"**{label}**")
#                 st.write(value if value not in (None, "") else "Not available")

#     additional_fields = {
#         key: value
#         for key, value in document_info.items()
#         if key not in field_labels and value not in (None, "")
#     }

#     if additional_fields:
#         with st.expander("Additional Document Information"):
#             for key, value in additional_fields.items():
#                 st.markdown(f"**{key.replace('_', ' ').title()}**")
#                 st.write(value)


# def display_full_text(extraction):
#     st.subheader("Full Extracted Text")

#     page_texts = extraction.get("full_text_by_page") or []
#     full_text = extraction.get("full_text") or ""

#     if page_texts:
#         full_text = "\n\n".join(
#             page.get("text", "")
#             for page in page_texts
#             if isinstance(page, dict) and page.get("text")
#         )

#     if full_text.strip():
#         st.text_area(
#             "All text extracted from this page",
#             value=full_text,
#             height=350,
#             disabled=True,
#             key=f"full_text_{id(extraction)}"
#         )
#     else:
#         st.info("No selectable text found on this page.")


# def display_transactions(extraction):
#     transactions = extraction.get("transactions") or []
#     st.subheader("Transactions")

#     if not transactions:
#         st.info("No transaction records available on this page.")
#         return

#     df = pd.DataFrame(transactions)

#     preferred_columns = [
#         "page_number",
#         "date",
#         "value_date",
#         "reference_number",
#         "description",
#         "amount",
#         "debit",
#         "credit",
#         "balance"
#     ]

#     columns = [col for col in preferred_columns if col in df.columns]
#     columns += [col for col in df.columns if col not in columns]

#     st.dataframe(
#         df[columns],
#         hide_index=True,
#         use_container_width=True
#     )


# def display_extraction(extraction):
#     if not isinstance(extraction, dict):
#         st.info("No extraction data available.")
#         return

#     display_document_info(extraction)

#     st.divider()

#     display_full_text(extraction)

#     st.divider()

#     display_transactions(extraction)


# def display_assessment(assessment):
#     if not isinstance(assessment, dict):
#         st.info("LLM assessment is not available for this page.")
#         return

#     status = assessment.get("status") or "unknown"

#     if status == "review_required":
#         st.warning("Review Required")
#     elif status == "no_significant_anomaly_detected":
#         st.success("No Significant Anomaly Detected")
#     else:
#         st.info(status.replace("_", " ").title())

#     st.subheader("Final Conclusion")
#     st.write(assessment.get("assessment") or "No conclusion available.")

#     recommendations = assessment.get("recommendations") or []

#     if recommendations:
#         st.subheader("Recommendations")
#         for item in recommendations:
#             st.write(f"- {item}")


# upload = st.file_uploader(
#     "Upload a bank statement (PDF or image)",
#     type=["pdf", "png", "jpg", "jpeg", "webp"],
#     key="statement_upload"
# )


# if upload is None:
#     st.session_state.pop("result", None)
#     st.session_state.pop("bytes", None)
#     st.session_state.pop("name", None)
#     st.session_state.pop("processed_fingerprint", None)

#     st.info("Upload a file and click Extract.")
#     st.stop()


# uploaded_bytes = upload.getvalue()
# current_fingerprint = hashlib.sha256(uploaded_bytes).hexdigest()


# # Invalidate the previous result when a different file is selected.
# if st.session_state.get("processed_fingerprint") != current_fingerprint:
#     st.session_state.pop("result", None)
#     st.session_state.pop("bytes", None)
#     st.session_state.pop("name", None)


# if st.button("Extract", type="primary"):
#     work = Path(tempfile.mkdtemp(prefix="bank_statement_"))
#     src = work / Path(upload.name).name
#     src.write_bytes(uploaded_bytes)

#     try:
#         with st.spinner("Extracting and validating document..."):
#             result = orchestrator.process_document(str(src))

#         st.session_state["result"] = result
#         st.session_state["bytes"] = uploaded_bytes
#         st.session_state["name"] = upload.name
#         st.session_state["processed_fingerprint"] = current_fingerprint

#         st.rerun()

#     except Exception:
#         st.error("Document processing failed.")
#         st.code(traceback.format_exc())
#         st.stop()


# result = st.session_state.get("result")


# # Never display a result belonging to a different uploaded file.
# if (
#     not isinstance(result, dict)
#     or st.session_state.get("processed_fingerprint") != current_fingerprint
# ):
#     st.info("Click Extract to process the currently selected document.")
#     st.stop()


# raw = st.session_state["bytes"]
# name = st.session_state["name"]
# pages = result.get("pages") or []


# total_transactions = sum(
#     len((page.get("extraction") or {}).get("transactions") or [])
#     for page in pages
#     if isinstance(page, dict)
#     and isinstance(page.get("extraction"), dict)
# )


# pages_requiring_review = sum(
#     (page.get("final_assessment") or {}).get("status") == "review_required"
#     for page in pages
#     if isinstance(page, dict)
#     and isinstance(page.get("final_assessment"), dict)
# )


# c1, c2, c3 = st.columns(3)

# c1.metric("Pages", len(pages))
# c2.metric("Transactions", total_transactions)
# c3.metric("Pages Requiring Review", pages_requiring_review)


# tab_pages, tab_checks = st.tabs(["Page by Page", "Final Assessment"])


# with tab_pages:
#     if not pages:
#         st.info(result.get("message", "No page results available."))

#     else:
#         page_numbers = [
#             page["page_number"]
#             for page in pages
#             if isinstance(page, dict) and "page_number" in page
#         ]

#         if page_numbers:
#             page_no = st.selectbox("Page", page_numbers)

#             page = next(
#                 p for p in pages
#                 if p.get("page_number") == page_no
#             )

#             left, right = st.columns([1, 1.3])

#             with left:
#                 st.image(
#                     page_image(raw, name, page_no),
#                     caption=f"Original, page {page_no}",
#                     use_container_width=True
#                 )

#             with right:
#                 st.subheader("Extracted Content")

#                 if page.get("error") or page.get("status") in {
#                     "failed", "extraction_failed"
#                 }:
#                     st.error(page.get("error", "Page processing failed."))

#                 else:
#                     display_extraction(page.get("extraction"))

#                 if page.get("validation_error"):
#                     st.warning(
#                         f"Validation error: {page['validation_error']}"
#                     )

#                 if page.get("llm_error"):
#                     st.warning(f"LLM error: {page['llm_error']}")

#                 st.divider()

#                 st.subheader("LLM Validation")
#                 display_assessment(page.get("final_assessment"))

#         else:
#             st.info("No valid page results available.")


# with tab_checks:
#     if not pages:
#         st.info("No page assessments available.")

#     else:
#         for page in pages:
#             if not isinstance(page, dict):
#                 continue

#             page_no = page.get("page_number", "Unknown")

#             with st.expander(f"Page {page_no}", expanded=True):
#                 display_assessment(page.get("final_assessment"))


# st.download_button(
#     "Download JSON",
#     json.dumps(result, indent=4, ensure_ascii=False, default=str),
#     file_name=f"{Path(name).stem}_result.json",
#     mime="application/json"
# )


"""Streamlit UI for bank-statement extraction and validation.

Run:
    streamlit run streamlit_app_updated.py

Keep this file in the same folder as orchestrator.py, extraction.py,
 document_classifier.py, digital_pdf_extraction.py, pdf_validation.py,
 llm_validator.py, and .env.
"""

import io
import json
import tempfile
from pathlib import Path

import fitz
import pandas as pd
import streamlit as st

import orchestrator


st.set_page_config(page_title="Bank Statement Extractor", layout="wide")
st.title("Bank Statement Extractor")

SUPPORTED_TYPES = ["pdf", "png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"]


def page_image(data: bytes, name: str, page_no: int) -> bytes:
    if Path(name).suffix.lower() == ".pdf":
        with fitz.open(stream=data, filetype="pdf") as doc:
            return doc.load_page(page_no - 1).get_pixmap(dpi=110).tobytes("png")
    return data


def unique(columns):
    seen = {}
    output = []
    for column in columns:
        column = str(column or "col")
        seen[column] = seen.get(column, 0) + 1
        output.append(column if seen[column] == 1 else f"{column} ({seen[column]})")
    return output


def to_df(columns, rows):
    return pd.DataFrame(rows or [], columns=unique(columns or []))


def page_extraction(page):
    return page.get("extraction") or {}


def render_assessment(assessment, heading="LLM Validation"):
    if not assessment:
        st.info("LLM validation is not available for this file/page.")
        return

    st.subheader(heading)
    status = assessment.get("status", "not_available")
    if status == "review_required":
        st.warning(f"Status: {status.replace('_', ' ').title()}")
    elif status in {"no_significant_anomaly_detected", "passed", "success"}:
        st.success(f"Status: {status.replace('_', ' ').title()}")
    else:
        st.info(f"Status: {status.replace('_', ' ').title()}")

    if assessment.get("assessment"):
        st.write(assessment["assessment"])

    recommendations = assessment.get("recommendations") or []
    if recommendations:
        st.markdown("**Recommendations**")
        for recommendation in recommendations:
            st.markdown(f"- {recommendation}")


def render_validation_summary(validation):
    if not validation:
        st.info("Rule-based PDF validation was not run for this image.")
        return
    st.subheader("Rule-based Validation")
    if isinstance(validation, dict):
        st.json(validation, expanded=False)
    else:
        st.write(validation)


uploaded_file = st.file_uploader(
    "Upload a bank statement (PDF or image)",
    type=SUPPORTED_TYPES,
)

if uploaded_file and st.button("Extract", type="primary"):
    file_bytes = uploaded_file.getvalue()
    suffix = Path(uploaded_file.name).suffix.lower()

    with st.spinner("Extracting document and running validation... this can take a few minutes"):
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                source_path = Path(temp_dir) / uploaded_file.name
                source_path.write_bytes(file_bytes)
                result = orchestrator.process_document(str(source_path))

            st.session_state["result"] = result
            st.session_state["bytes"] = file_bytes
            st.session_state["name"] = uploaded_file.name
        except Exception as exc:
            st.exception(exc)
            st.stop()

result = st.session_state.get("result")
if not result:
    st.info("Upload a PDF or image and click Extract.")
    st.stop()

raw = st.session_state["bytes"]
name = st.session_state["name"]
pages = result.get("pages") or []
merged_tables = result.get("merged_tables") or []
extraction_warnings = result.get("extraction_validation") or []

row_count = sum(len(table.get("rows") or []) for table in merged_tables)
llm_review_count = sum(
    1 for page in pages
    if (page.get("final_assessment") or {}).get("status") == "review_required"
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Pages", len(pages))
c2.metric("Tables", len(merged_tables))
c3.metric("Table rows", row_count)
c4.metric("Pages requiring LLM review", llm_review_count)

st.caption(result.get("message", "Processing completed."))

tab_pages, tab_tables, tab_checks, tab_json = st.tabs(
    ["Page by page", "All tables", "Checks & LLM assessment", "Raw JSON"]
)

# Page-level extraction remains in the same fields/tables/other_text format.
with tab_pages:
    if not pages:
        st.info("No page-level extraction results were returned.")
    else:
        page_numbers = [p.get("page_number", i + 1) for i, p in enumerate(pages)]
        selected_page_no = st.selectbox("Page", page_numbers)
        page_result = next(
            p for p in pages if p.get("page_number") == selected_page_no
        )
        extracted = page_extraction(page_result)

        left, right = st.columns([1, 1.3])
        with left:
            left.image(
                page_image(raw, name, selected_page_no),
                caption=f"Original, page {selected_page_no}",
                use_container_width=True,
            )

        with right:
            if extracted.get("error"):
                st.error(extracted["error"])

            fields = extracted.get("fields") or []
            if fields:
                st.subheader("Details")
                st.dataframe(
                    pd.DataFrame(fields),
                    hide_index=True,
                    use_container_width=True,
                )

            page_tables = extracted.get("tables") or []
            for index, table in enumerate(page_tables, start=1):
                st.subheader(table.get("title") or f"Table {index}")
                st.dataframe(
                    to_df(table.get("columns"), table.get("rows")),
                    hide_index=True,
                    use_container_width=True,
                )

            if extracted.get("other_text"):
                with st.expander("Other text on this page"):
                    st.text(extracted["other_text"])

            with st.expander("Page validation results", expanded=True):
                render_validation_summary(page_result.get("validation_summary"))
                render_assessment(page_result.get("final_assessment"))

# Merged extraction tables retain the existing editable/export workflow.
with tab_tables:
    if not merged_tables:
        st.info("No tables were extracted from this document.")
    else:
        st.caption("Cells are editable. Make corrections before downloading.")
        edited_tables = []
        for index, table in enumerate(merged_tables, start=1):
            table_pages = ", ".join(map(str, sorted(set(table.get("pages") or []))))
            title = table.get("title") or f"Table {index}"
            st.subheader(f"{title} (pages {table_pages or 'N/A'})")
            edited_tables.append(
                st.data_editor(
                    to_df(table.get("columns"), table.get("rows")),
                    key=f"table_{index}",
                    hide_index=True,
                    use_container_width=True,
                    num_rows="dynamic",
                )
            )

        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
            for index, dataframe in enumerate(edited_tables, start=1):
                dataframe.to_excel(
                    writer, sheet_name=f"Table {index}"[:31], index=False
                )

        download_col1, download_col2 = st.columns(2)
        download_col1.download_button(
            "Download Excel",
            excel_buffer.getvalue(),
            file_name=f"{Path(name).stem}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        download_col2.download_button(
            "Download extraction JSON",
            json.dumps(result, indent=2, ensure_ascii=False, default=str),
            file_name=f"{Path(name).stem}.json",
            mime="application/json",
        )

# Show rule-based checks and LLM recommendations together, per PDF page.
with tab_checks:
    if extraction_warnings:
        st.subheader("Extraction balance warnings")
        st.dataframe(
            pd.DataFrame(extraction_warnings),
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.success("No running-balance warnings were returned by extraction.py.")

    if pages:
        for page_result in pages:
            page_no = page_result.get("page_number", "?")
            with st.expander(f"Page {page_no} — validation and recommendations", expanded=True):
                render_validation_summary(page_result.get("validation_summary"))
                render_assessment(page_result.get("final_assessment"))

with tab_json:
    st.json(result, expanded=False)

