
# import pdfplumber
# import pandas as pd
# import json
# import re

# from decimal import Decimal, InvalidOperation
# from datetime import datetime
# from pdf_forensic_analysis import analyze_pdf_forensics


# def parse_amount(value):
#     if value is None or not str(value).strip():
#         return None

#     value = str(value).strip().replace(",", "").replace(" ", "")

#     try:
#         return Decimal(value)
#     except InvalidOperation:
#         return None


# def is_valid_date(value):
#     try:
#         datetime.strptime(str(value).strip(), "%d/%m/%Y")
#         return True
#     except (ValueError, TypeError):
#         return False


# def extract_document_information(pdf_path):
#     document_information = {
#         "customer_name": None,
#         "customer_id": None,
#         "address": None,
#         "branch": None,
#         "account_number": None,
#         "account_currency": None
#     }

#     labels = {
#         "customer_name": r"Customer\s+Name",
#         "customer_id": r"Customer\s+(?:ID|Id)",
#         "address": r"Address",
#         "branch": r"Branch",
#         "account_number": r"Account\s+Number",
#         "account_currency": r"Account\s+Currency"
#     }

#     all_labels = "|".join(
#         f"(?:{pattern})" for pattern in labels.values()
#     )

#     label_pattern = re.compile(
#         rf"(?P<label>{all_labels})\s*:?\s*",
#         re.IGNORECASE
#     )

#     with pdfplumber.open(pdf_path) as pdf:
#         for page in pdf.pages:
#             text = page.extract_text()

#             if not text:
#                 continue

#             matches = list(label_pattern.finditer(text))

#             for index, match in enumerate(matches):
#                 matched_label = match.group("label")

#                 field_name = next(
#                     (
#                         key for key, pattern in labels.items()
#                         if re.fullmatch(pattern, matched_label, re.IGNORECASE)
#                     ),
#                     None
#                 )

#                 if not field_name or document_information[field_name]:
#                     continue

#                 start = match.end()

#                 end = (
#                     matches[index + 1].start()
#                     if index + 1 < len(matches)
#                     else len(text)
#                 )

#                 value_text = text[start:end].strip()

#                 # Remove empty lines and use the first value line.
#                 value_lines = [
#                     line.strip(" :\t")
#                     for line in value_text.splitlines()
#                     if line.strip(" :\t")
#                 ]

#                 if value_lines:
#                     document_information[field_name] = value_lines[0]

#             if all(document_information.values()):
#                 break

#     return document_information


# def extract_transactions(pdf_path):
#     transactions = []
#     extraction_issues = []
#     skipped_rows = 0

#     with pdfplumber.open(pdf_path) as pdf:
#         for page_number, page in enumerate(pdf.pages, 1):
#             tables = page.extract_tables()

#             for table in tables:
#                 for row_number, row in enumerate(table, 1):

#                     if not row or len(row) < 6:
#                         skipped_rows += 1
#                         continue

#                     transaction_date = str(row[5] or "").strip()

#                     if not is_valid_date(transaction_date):
#                         if any(str(value or "").strip() for value in row):
#                             skipped_rows += 1
#                         continue

#                     balance = parse_amount(row[0])
#                     credit = (
#                         parse_amount(row[1])
#                         if str(row[1] or "").strip()
#                         else Decimal("0")
#                     )
#                     debit = (
#                         parse_amount(row[2])
#                         if str(row[2] or "").strip()
#                         else Decimal("0")
#                     )

#                     if balance is None or credit is None or debit is None:
#                         extraction_issues.append({
#                             "page_number": page_number,
#                             "row_number": row_number,
#                             "row": row,
#                             "status": "missing_or_invalid_numeric_value"
#                         })
#                         continue

#                     transactions.append({
#                         "page_number": page_number,
#                         "balance": balance,
#                         "credit": credit,
#                         "debit": debit,
#                         "value_date": str(row[3] or "").strip(),
#                         "description": str(row[4] or "").strip().replace("\n", " "),
#                         "date": transaction_date
#                     })

#     return transactions, extraction_issues, skipped_rows


# def aggregate_transactions(transactions):
#     if not transactions:
#         return None

#     total_credit = sum(
#         (t["credit"] for t in transactions), Decimal("0")
#     )

#     total_debit = sum(
#         (t["debit"] for t in transactions), Decimal("0")
#     )

#     opening_balance = (
#         transactions[0]["balance"]
#         - transactions[0]["credit"]
#         + transactions[0]["debit"]
#     )

#     closing_balance = transactions[-1]["balance"]
#     net_movement = total_credit - total_debit

#     expected_closing_balance = opening_balance + net_movement
#     closing_difference = closing_balance - expected_closing_balance

#     return {
#         "total_transactions": len(transactions),
#         "total_credit": total_credit,
#         "total_debit": total_debit,
#         "opening_balance_inferred": opening_balance,
#         "closing_balance": closing_balance,
#         "net_movement": net_movement,
#         "expected_closing_balance": expected_closing_balance,
#         "closing_balance_difference": closing_difference
#     }


# def validate_balances(transactions, opening_balance, tolerance=Decimal("0.01")):
#     issues = []
#     previous_balance = opening_balance

#     for index, transaction in enumerate(transactions):
#         expected_balance = (
#             previous_balance
#             + transaction["credit"]
#             - transaction["debit"]
#         )

#         actual_balance = transaction["balance"]
#         difference = actual_balance - expected_balance

#         if abs(difference) > tolerance:
#             issues.append({
#                 "transaction": index + 1,
#                 "page_number": transaction["page_number"],
#                 "date": transaction["date"],
#                 "description": transaction["description"],
#                 "expected_balance": str(expected_balance),
#                 "actual_balance": str(actual_balance),
#                 "difference": str(difference),
#                 "status": "balance_mismatch"
#             })

#         previous_balance = actual_balance

#     return issues


# def analyze_digital_pdf(pdf_path):
#     # Extract document header information
#     document_information = extract_document_information(pdf_path)

#     # Extract transaction table
#     transactions, extraction_issues, skipped_rows = extract_transactions(pdf_path)

#     # Aggregation
#     aggregation = aggregate_transactions(transactions)

#     # Balance validation
#     if transactions:
#         opening_balance = aggregation["opening_balance_inferred"]

#         balance_issues = validate_balances(
#             transactions,
#             opening_balance
#         )

#         closing_difference = aggregation["closing_balance_difference"]

#         closing_validation = {
#             "status": (
#                 "passed"
#                 if abs(closing_difference) <= Decimal("0.01")
#                 else "failed"
#             ),
#             "expected_closing_balance": str(
#                 aggregation["expected_closing_balance"]
#             ),
#             "actual_closing_balance": str(
#                 aggregation["closing_balance"]
#             ),
#             "difference": str(closing_difference)
#         }

#         balance_validation = {
#             "status": "passed" if not balance_issues else "failed",
#             "total_mismatches": len(balance_issues),
#             "issues": balance_issues,
#             "closing_balance_validation": closing_validation
#         }

#     else:
#         balance_validation = {
#             "status": "not_applicable",
#             "total_mismatches": 0,
#             "issues": [],
#             "closing_balance_validation": None
#         }

#     # Forensic analysis
#     forensic_result = analyze_pdf_forensics(pdf_path) or {}

#     # Final structured extraction
#     result = {
#         "document_type": "digital_pdf",
#         "document_information": document_information,
#         "aggregation": {
#             key: str(value) if isinstance(value, Decimal) else value
#             for key, value in aggregation.items()
#         } if aggregation else None,
#         "extraction_validation": {
#             "status": "passed" if not extraction_issues else "failed",
#             "total_extraction_issues": len(extraction_issues),
#             "skipped_rows": skipped_rows,
#             "issues": extraction_issues
#         },
#         "balance_validation": balance_validation,
#         "forensic_analysis": forensic_result,
#         "transactions": [
#             {
#                 key: str(value) if isinstance(value, Decimal) else value
#                 for key, value in transaction.items()
#             }
#             for transaction in transactions
#         ]
#     }

#     with open("extraction_result.json", "w", encoding="utf-8") as file:
#         json.dump(result, file, indent=4, ensure_ascii=False, default=str)

#     pd.DataFrame(result["transactions"]).to_csv(
#         "transactions.csv",
#         index=False
#     )

#     return result


# if __name__ == "__main__":
#     pdf_path = (
#         "/home/geogo/swati_workspace/Document_classifier/"
#         "text_quality/EXTRACTION_CODE/statement.pdf"
#     )

#     result = analyze_digital_pdf(pdf_path)

#     print(json.dumps(result, indent=4, ensure_ascii=False, default=str))



import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

import pandas as pd
import pdfplumber

from pdf_forensic_analysis import analyze_pdf_forensics

DATE_FORMATS = (
    "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %b %Y",
    "%d-%b-%Y", "%d/%m/%y", "%d-%m-%y"
)


def normalize_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def parse_amount(value):
    if value is None:
        return None
    text = str(value).strip().replace(",", "").replace(" ", "")
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    text = re.sub(r"(?i)(AED|USD|EUR|GBP|INR|DR|CR)", "", text)
    text = text.replace("+", "")
    try:
        amount = Decimal(text)
        return -amount if negative else amount
    except InvalidOperation:
        return None


def parse_date(value):
    text = str(value or "").strip()
    for date_format in DATE_FORMATS:
        try:
            datetime.strptime(text, date_format)
            return text
        except ValueError:
            continue
    return None


def is_valid_date(value):
    return parse_date(value) is not None


def extract_document_information(pdf_path):
    info = {
        "customer_name": None,
        "customer_id": None,
        "address": None,
        "branch": None,
        "account_name": None,
        "account_holder_name": None,
        "account_number": None,
        "iban": None,
        "account_type": None,
        "account_currency": None,
        "opening_balance": None,
        "closing_balance": None,
        "statement_period": None
    }
    patterns = {
        "customer_name": r"customer\s+name",
        "customer_id": r"customer\s+(?:id|number)",
        "address": r"address",
        "branch": r"branch",
        "account_name": r"account\s+name",
        "account_holder_name": r"account\s+holder\s+name",
        "account_number": r"account\s+number",
        "iban": r"iban",
        "account_type": r"account\s+type",
        "account_currency": r"(?:account\s+)?currency",
        "opening_balance": r"opening\s+balance",
        "closing_balance": r"closing\s+balance",
        "statement_period": r"(?:from\s+)?\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\s+to\s+\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
    }
    compiled = {key: re.compile(pattern, re.IGNORECASE) for key, pattern in patterns.items()}

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
            for index, line in enumerate(lines):
                for key, pattern in compiled.items():
                    if info[key] is not None:
                        continue
                    match = pattern.search(line)
                    if not match:
                        continue
                    value = line[match.end():].strip(" :\t-")
                    if not value and index + 1 < len(lines):
                        value = lines[index + 1].strip(" :\t-")
                    if value:
                        info[key] = value
            if info["statement_period"] is None:
                match = re.search(
                    r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\s+to\s+\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
                    text, re.IGNORECASE
                )
                if match:
                    info["statement_period"] = match.group(1)
    return info


def normalize_header(value):
    return re.sub(r"[^a-z0-9]+", " ", normalize_text(value)).strip()


def identify_transaction_columns(header):
    columns = {}
    for index, value in enumerate(header):
        name = normalize_header(value)
        if not name:
            continue
        if name in {"date", "transaction date", "value date", "posting date"} or name.endswith(" date"):
            columns.setdefault("date", index)
        elif "description" in name or "narration" in name or "particular" in name or name == "details":
            columns.setdefault("description", index)
        elif "balance" in name:
            columns.setdefault("balance", index)
        elif "credit" in name or name in {"deposit", "deposits", "paid in"}:
            columns.setdefault("credit", index)
        elif "debit" in name or name in {"withdrawal", "withdrawals", "paid out"}:
            columns.setdefault("debit", index)
        elif "amount" in name or name in {"withdrawal amount", "deposit amount"}:
            columns.setdefault("amount", index)
        elif "reference" in name or name in {"ref no", "ref number", "transaction id"}:
            columns.setdefault("reference", index)
    if "date" in columns and ("description" in columns or "reference" in columns or "amount" in columns or "balance" in columns):
        return columns
    return None


def row_value(row, columns, key):
    index = columns.get(key)
    if index is None or index >= len(row):
        return ""
    return str(row[index] or "").strip().replace("\n", " ")


def extract_transactions(pdf_path):
    transactions = []
    extraction_issues = []
    skipped_rows = 0
    detected_tables = []
    transaction_table_pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, 1):
            for table_number, table in enumerate(page.extract_tables() or [], 1):
                if not table:
                    continue
                header_index = None
                columns = None
                for index, row in enumerate(table[:5]):
                    candidate = identify_transaction_columns(row or [])
                    if candidate:
                        header_index, columns = index, candidate
                        break
                if columns is None:
                    continue

                transaction_table_pages.append(page_number)
                table_rows = [row for row in table[header_index + 1:] if row and any(str(cell or "").strip() for cell in row)]
                detected_tables.append({
                    "page_number": page_number,
                    "table_number": table_number,
                    "header": [str(cell or "").strip() for cell in table[header_index]],
                    "row_count_after_header": len(table_rows)
                })

                for row_index, row in enumerate(table_rows, header_index + 2):
                    date_text = row_value(row, columns, "date")
                    transaction_date = parse_date(date_text)
                    if not transaction_date:
                        skipped_rows += 1
                        continue

                    balance = parse_amount(row_value(row, columns, "balance"))
                    credit_text = row_value(row, columns, "credit")
                    debit_text = row_value(row, columns, "debit")
                    amount_text = row_value(row, columns, "amount")

                    if "credit" in columns or "debit" in columns:
                        credit = parse_amount(credit_text) if credit_text else Decimal("0")
                        debit = parse_amount(debit_text) if debit_text else Decimal("0")
                    elif amount_text:
                        amount = parse_amount(amount_text)
                        if amount is None or amount < 0:
                            credit = debit = None
                        else:
                            credit = debit = None
                    else:
                        credit = debit = None

                    if balance is None or credit is None or debit is None:
                        extraction_issues.append({
                            "page_number": page_number,
                            "table_number": table_number,
                            "row_number": row_index,
                            "row": row,
                            "status": "missing_or_ambiguous_transaction_amount_or_balance"
                        })
                        continue

                    transactions.append({
                        "page_number": page_number,
                        "balance": balance,
                        "credit": credit,
                        "debit": debit,
                        "value_date": date_text,
                        "description": row_value(row, columns, "description"),
                        "reference": row_value(row, columns, "reference"),
                        "date": transaction_date
                    })

    if not transaction_table_pages:
        table_status = "not_present"
    elif transactions:
        table_status = "transactions_found"
    elif extraction_issues or skipped_rows:
        table_status = "rows_unrecognized"
    else:
        table_status = "empty"

    table_analysis = {
        "status": table_status,
        "transaction_table_detected": bool(transaction_table_pages),
        "pages_with_transaction_tables": sorted(set(transaction_table_pages)),
        "detected_tables": detected_tables,
        "parsed_transaction_count": len(transactions),
        "unparsed_transaction_row_count": len(extraction_issues),
        "skipped_row_count": skipped_rows
    }
    return transactions, extraction_issues, skipped_rows, table_analysis


def aggregate_transactions(transactions):
    if not transactions:
        return None
    total_credit = sum((item["credit"] for item in transactions), Decimal("0"))
    total_debit = sum((item["debit"] for item in transactions), Decimal("0"))
    opening_balance = transactions[0]["balance"] - transactions[0]["credit"] + transactions[0]["debit"]
    closing_balance = transactions[-1]["balance"]
    net_movement = total_credit - total_debit
    expected_closing_balance = opening_balance + net_movement
    return {
        "total_transactions": len(transactions),
        "total_credit": total_credit,
        "total_debit": total_debit,
        "opening_balance_inferred": opening_balance,
        "closing_balance": closing_balance,
        "net_movement": net_movement,
        "expected_closing_balance": expected_closing_balance,
        "closing_balance_difference": closing_balance - expected_closing_balance
    }


def validate_balances(transactions, opening_balance, tolerance=Decimal("0.01")):
    issues = []
    previous_balance = opening_balance
    for index, transaction in enumerate(transactions):
        expected_balance = previous_balance + transaction["credit"] - transaction["debit"]
        actual_balance = transaction["balance"]
        difference = actual_balance - expected_balance
        if abs(difference) > tolerance:
            issues.append({
                "transaction": index + 1,
                "page_number": transaction["page_number"],
                "date": transaction["date"],
                "description": transaction["description"],
                "expected_balance": str(expected_balance),
                "actual_balance": str(actual_balance),
                "difference": str(difference),
                "status": "balance_mismatch"
            })
        previous_balance = actual_balance
    return issues


def analyze_digital_pdf(pdf_path):
    document_information = extract_document_information(pdf_path)
    transactions, extraction_issues, skipped_rows, table_analysis = extract_transactions(pdf_path)
    aggregation = aggregate_transactions(transactions)

    if transactions:
        opening_balance = aggregation["opening_balance_inferred"]
        balance_issues = validate_balances(transactions, opening_balance)
        closing_difference = aggregation["closing_balance_difference"]
        closing_validation = {
            "status": "passed" if abs(closing_difference) <= Decimal("0.01") else "failed",
            "expected_closing_balance": str(aggregation["expected_closing_balance"]),
            "actual_closing_balance": str(aggregation["closing_balance"]),
            "difference": str(closing_difference)
        }
        balance_validation = {
            "status": "passed" if not balance_issues else "failed",
            "total_mismatches": len(balance_issues),
            "issues": balance_issues,
            "closing_balance_validation": closing_validation
        }
    else:
        balance_validation = {
            "status": "not_applicable",
            "total_mismatches": 0,
            "issues": [],
            "closing_balance_validation": None
        }

    if table_analysis["status"] in {"not_present", "empty"}:
        extraction_status = "not_applicable"
    elif extraction_issues:
        extraction_status = "failed"
    else:
        extraction_status = "passed"

    forensic_result = analyze_pdf_forensics(pdf_path) or {}
    result = {
        "document_type": "digital_pdf",
        "document_information": document_information,
        "transaction_table_analysis": table_analysis,
        "aggregation": {
            key: str(value) if isinstance(value, Decimal) else value
            for key, value in aggregation.items()
        } if aggregation else None,
        "extraction_validation": {
            "status": extraction_status,
            "total_extraction_issues": len(extraction_issues),
            "skipped_rows": skipped_rows,
            "issues": extraction_issues
        },
        "balance_validation": balance_validation,
        "forensic_analysis": forensic_result,
        "transactions": [
            {key: str(value) if isinstance(value, Decimal) else value for key, value in transaction.items()}
            for transaction in transactions
        ]
    }

    with open("extraction_result.json", "w", encoding="utf-8") as file:
        json.dump(result, file, indent=4, ensure_ascii=False, default=str)
    pd.DataFrame(result["transactions"]).to_csv("transactions.csv", index=False)
    return result


if __name__ == "__main__":
    pdf_path = (
        "/home/geogo/swati_workspace/Document_classifier/"
        "text_quality/EXTRACTION_CODE/statement.pdf"
    )
    result = analyze_digital_pdf(pdf_path)
    print(json.dumps(result, indent=4, ensure_ascii=False, default=str))
