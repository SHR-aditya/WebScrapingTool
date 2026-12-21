import json
import re
import time
from pathlib import Path
from datetime import date

import pandas as pd

from llm.factory import get_llm_provider
from schemas import Opportunity
from prompts import build_extraction_prompt
from config import get_data_directory


# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = get_data_directory()
DATA_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILE = DATA_DIR / "bee_pdf_results.xlsx"
OUTPUT_FILE = DATA_DIR / "bee_opportunity_results.xlsx"

REQUEST_DELAY = 5


# ==========================================
# 2. CLEAN LLM RESPONSE
# ==========================================

def clean_response(response):

    response = response.strip()

    response = re.sub(
        r"^```(?:json)?\s*",
        "",
        response,
        flags=re.IGNORECASE
    )

    response = re.sub(
        r"\s*```$",
        "",
        response
    )

    return response.strip()


# ==========================================
# 3. VALIDATE SOURCE EVIDENCE
# ==========================================

def normalise_text(text):

    return " ".join(str(text).casefold().split())


def validate_evidence(opportunity, document_text):

    issues = []
    pages = {}
    verified_fields = set()

    sections = re.split(
        r"--- PAGE (\d+) ---",
        document_text
    )

    for i in range(1, len(sections), 2):

        pages[int(sections[i])] = sections[i + 1]

    # Verify supporting excerpts
    for evidence in opportunity.source_evidence:

        excerpt = normalise_text(evidence.excerpt)

        if evidence.page_number is not None:

            source = pages.get(
                evidence.page_number, ""
            )

        else:

            source = document_text

        if not excerpt or excerpt not in normalise_text(source):

            issues.append(
                f"Unverified evidence: {evidence.field}"
            )

        else:

            field_name = (
                evidence.field.strip()
                .lower()
                .replace(" ", "_")
            )

            verified_fields.add(field_name)

    # Check evidence for critical extracted fields
    critical_fields = [
        "publication_date",
        "application_deadline",
        "funding_amount",
        "application_url"
    ]

    for field in critical_fields:

        value = getattr(opportunity, field, None)

        if value is not None and field not in verified_fields:

            issues.append(
                f"Missing verified evidence: {field}"
            )

    # Check evidence supporting opportunity status
    if opportunity.status not in [
        "Unknown",
        "Not Applicable"
    ]:

        if not verified_fields.intersection(
            {"status", "opportunity_status"}
        ):

            issues.append(
                "Missing verified evidence: status"
            )

    # Relevant opportunities require evidence
    if opportunity.is_relevant and not verified_fields:

        issues.append(
            "No verified supporting evidence."
        )

    # Detect conflicting opportunity status
    if (
        opportunity.status == "Open"
        and opportunity.application_deadline
        and opportunity.application_deadline < date.today()
    ):

        issues.append(
            "Open status conflicts with a past deadline."
        )

        opportunity.status = "Unknown"

    # Detect conflicting dates
    if (
        opportunity.publication_date
        and opportunity.application_deadline
        and opportunity.application_deadline
        < opportunity.publication_date
    ):

        issues.append(
            "Deadline precedes publication date."
        )

    # Consolidate review reasons
    if issues:

        opportunity.review_required = True

        existing_reason = opportunity.review_reason or ""

        opportunity.review_reason = "; ".join(
            dict.fromkeys(
                filter(None, [existing_reason, *issues])
            )
        )

    return opportunity


# ==========================================
# 4. ANALYSE DOCUMENT
# ==========================================

def analyse_document(llm, title, url, text):

    prompt = build_extraction_prompt(
        title=title,
        source_url=url,
        document_text=text
    )

    response = llm.generate(prompt)

    cleaned_response = clean_response(response)

    opportunity = Opportunity.model_validate_json(
        cleaned_response
    )

    opportunity = validate_evidence(
        opportunity,
        text
    )

    return opportunity


# ==========================================
# 5. GENERATE EXCEL REPORT
# ==========================================

def save_results(results):

    df = pd.DataFrame(results)

    relevant = df[
        (df["AI Relevant"] == True)
        & (df["AI Processing Status"] == "Success")
    ]

    review = df[
        (df["Review Required"] == True)
        | (df["AI Processing Status"] != "Success")
    ]

    with pd.ExcelWriter(
        OUTPUT_FILE,
        engine="openpyxl",
        date_format="DD-MM-YYYY",
        datetime_format="DD-MM-YYYY"
    ) as writer:

        sheets = {
            "All Documents": df,
            "Relevant Opportunities": relevant,
            "Manual Review": review
        }

        for sheet_name, sheet_df in sheets.items():

            sheet_df.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

            worksheet = writer.sheets[sheet_name]

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for column in worksheet.columns:

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column
                )

                worksheet.column_dimensions[
                    column[0].column_letter
                ].width = min(max_length + 3, 65)

            for cell in worksheet[1]:

                if cell.value in [
                    "Publication Date",
                    "Application Deadline"
                ]:

                    for row in range(
                        2, worksheet.max_row + 1
                    ):

                        worksheet.cell(
                            row=row,
                            column=cell.column
                        ).number_format = "DD-MM-YYYY"


# ==========================================
# 6. MAIN FUNCTION
# ==========================================

def main():

    if not INPUT_FILE.exists():

        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    df = pd.read_excel(INPUT_FILE)

    if df.empty:

        print("No documents available for analysis.")
        return

    llm = get_llm_provider()

    results = []

    print("=" * 60)
    print("BEE AI OPPORTUNITY EXTRACTOR")
    print("=" * 60)

    print("Total documents:", len(df))

    for index, row in df.iterrows():

        title = str(row["Title"])
        url = str(row["URL"])

        print(
            f"\n[{index + 1}/{len(df)}] {title}"
        )

        record = row.to_dict()

        record.update({
            "AI Relevant": None,
            "Review Required": True,
            "AI Processing Status": "Failed"
        })

        try:

            if pd.isna(row.get("Text Path")):

                raise ValueError(
                    "Extracted text path is missing."
                )

            text_path = Path(row["Text Path"])

            if not text_path.is_absolute():

                text_path = BASE_DIR / text_path

            if not text_path.exists():

                raise FileNotFoundError(
                    f"Text file not found: {text_path}"
                )

            document_text = text_path.read_text(
                encoding="utf-8"
            ).strip()

            if not document_text:

                raise ValueError(
                    "Document text is empty."
                )

            opportunity = analyse_document(
                llm,
                title,
                url,
                document_text
            )

            # Flag documents processed using OCR
            ocr_pages = pd.to_numeric(
                row.get("OCR Pages", 0),
                errors="coerce"
            )

            if pd.notna(ocr_pages) and ocr_pages > 0:

                opportunity.review_required = True

                ocr_reason = (
                    f"Document contains {int(ocr_pages)} OCR-processed "
                    "page(s). Critical information requires verification."
                )

                opportunity.review_reason = "; ".join(
                    filter(
                        None,
                        [
                            opportunity.review_reason,
                            ocr_reason
                        ]
                    )
                )

            record.update({

                "AI Title": opportunity.title,

                "Opportunity Type":
                    opportunity.opportunity_type,

                "AI Relevant":
                    opportunity.is_relevant,

                "Organisation":
                    opportunity.organisation,

                "Summary":
                    opportunity.summary,

                "Eligibility":
                    "\n".join(opportunity.eligibility),

                "Funding Amount":
                    opportunity.funding_amount,

                "Publication Date":
                    opportunity.publication_date,

                "Application Deadline":
                    opportunity.application_deadline,

                "Application URL":
                    opportunity.application_url,

                "Opportunity Status":
                    opportunity.status,

                "Relevance Reason":
                    opportunity.relevance_reason,

                "Source Evidence": json.dumps(
                    [
                        evidence.model_dump()
                        for evidence
                        in opportunity.source_evidence
                    ],
                    ensure_ascii=False
                ),

                "Review Required":
                    opportunity.review_required,

                "Review Reason":
                    opportunity.review_reason,

                "AI Processing Status": "Success",

                "AI Error": ""

            })

            print(
                "Type:",
                opportunity.opportunity_type
            )

            print(
                "Relevant:",
                opportunity.is_relevant
            )

            print(
                "Status:",
                opportunity.status
            )

            print(
                "Review required:",
                opportunity.review_required
            )

        except Exception as error:

            record.update({

                "AI Processing Status": "Failed",

                "Review Required": True,

                "Review Reason":
                    "AI processing failed.",

                "AI Error": str(error)

            })

            print(
                "Processing failed:",
                type(error).__name__
            )

        results.append(record)

        # Save progress after every document
        save_results(results)

        if index < len(df) - 1:

            time.sleep(REQUEST_DELAY)

    results_df = pd.DataFrame(results)

    print("\n" + "=" * 60)
    print("AI EXTRACTION SUMMARY")
    print("=" * 60)

    print("Total documents:", len(results_df))

    print(
        "Successfully processed:",
        (
            results_df["AI Processing Status"]
            == "Success"
        ).sum()
    )

    print(
        "Relevant opportunities:",
        (
            results_df["AI Relevant"] == True
        ).sum()
    )

    print(
        "Manual review required:",
        (
            results_df["Review Required"] == True
        ).sum()
    )

    print("\nResults saved to:", OUTPUT_FILE)


if __name__ == "__main__":

    main()