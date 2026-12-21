import argparse
from pathlib import Path
from datetime import date, datetime

import pandas as pd

from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment
)

from config import get_data_directory


# ==========================================
# 1. CONFIGURATION
# ==========================================

DATA_DIR = get_data_directory()

URGENT_DAYS = 7
PRIORITY_DAYS = 30

REPORT_COLUMNS = [
    "Sr. No.",
    "Opportunity Title",
    "Organisation",
    "Opportunity Type",
    "Summary",
    "Eligibility",
    "Funding / Award Value",
    "Publication Date",
    "Application Deadline",
    "Status",
    "Action Required",
    "Application / Source Link"
]

COLUMN_WIDTHS = [
    8, 42, 30, 18, 55, 42,
    25, 18, 18, 18, 34, 42
]


# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================

def clean_value(value, default="Not specified"):

    if pd.isna(value):
        return default

    if isinstance(value, str):
        value = value.strip()

        if not value:
            return default

    return value


def is_true(value):

    return str(value).strip().lower() == "true"


def is_false(value):

    return str(value).strip().lower() == "false"


def parse_date(value):

    if pd.isna(value):
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    for date_format in (
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%Y-%m-%d %H:%M:%S"
    ):
        try:
            return datetime.strptime(
                str(value).strip(),
                date_format
            ).date()

        except ValueError:
            continue

    return None


def processing_successful(row):

    return (
        str(row.get("AI Processing Status", ""))
        .strip().lower() == "success"
    )


# ==========================================
# 3. DETERMINE OPPORTUNITY STATUS
# ==========================================

def get_status(row):

    status = str(clean_value(
        row.get("Opportunity Status"),
        "Unknown"
    ))

    deadline = parse_date(
        row.get("Application Deadline")
    )

    # Prevent expired opportunities being shown as open
    if (
        status == "Open"
        and deadline
        and deadline < date.today()
    ):
        return "Closed"

    return status


# ==========================================
# 4. DETERMINE ACTION REQUIRED
# ==========================================

def get_action(row):

    if not processing_successful(row):
        return "Manual verification required"

    if is_true(row.get("Review Required")):
        return "Manual verification required"

    status = get_status(row)

    deadline = parse_date(
        row.get("Application Deadline")
    )

    if status in ["Closed", "Cancelled"]:
        return "No immediate action"

    if status == "Upcoming":
        return "Monitor for opening"

    if status == "Suspended":
        return "Monitor for further updates"

    if status == "Open":

        if deadline is None:
            return "Verify deadline and eligibility"

        days_remaining = (
            deadline - date.today()
        ).days

        if days_remaining <= URGENT_DAYS:
            return "Urgent - Evaluate immediately"

        if days_remaining <= PRIORITY_DAYS:
            return "Evaluate on priority"

        return "Evaluate opportunity"

    return "Manual verification required"


# ==========================================
# 5. PREPARE MANAGEMENT REPORT
# ==========================================

def prepare_report(source_df):

    records = []

    for _, row in source_df.iterrows():

        title = clean_value(
            row.get("AI Title"),
            clean_value(row.get("Title"))
        )

        application_link = clean_value(
            row.get("Application URL"),
            clean_value(
                row.get("Resolved URL"),
                clean_value(row.get("URL"), "")
            )
        )

        publication_date = parse_date(
            row.get("Publication Date")
        )

        application_deadline = parse_date(
            row.get("Application Deadline")
        )

        records.append({

            "Opportunity Title": title,

            "Organisation": clean_value(
                row.get("Organisation")
            ),

            "Opportunity Type": clean_value(
                row.get("Opportunity Type"),
                "Unknown"
            ),

            "Summary": clean_value(
                row.get("Summary")
            ),

            "Eligibility": clean_value(
                row.get("Eligibility")
            ),

            "Funding / Award Value": clean_value(
                row.get("Funding Amount")
            ),

            "Publication Date": (
                publication_date
                if publication_date
                else "Not specified"
            ),

            "Application Deadline": (
                application_deadline
                if application_deadline
                else "Not specified"
            ),

            "Status": get_status(row),

            "Action Required": get_action(row),

            "Application / Source Link":
                application_link

        })

    report_df = pd.DataFrame(
        records,
        columns=REPORT_COLUMNS[1:]
    )

    # Arrange actionable opportunities first
    priority_order = {

        "Urgent - Evaluate immediately": 1,
        "Manual verification required": 2,
        "Evaluate on priority": 3,
        "Verify deadline and eligibility": 4,
        "Evaluate opportunity": 5,
        "Monitor for opening": 6,
        "Monitor for further updates": 7,
        "No immediate action": 8

    }

    report_df["_Priority"] = (
        report_df["Action Required"]
        .map(priority_order)
        .fillna(9)
    )

    report_df = (
        report_df
        .sort_values("_Priority", kind="stable")
        .drop(columns="_Priority")
        .reset_index(drop=True)
    )

    report_df.insert(
        0,
        "Sr. No.",
        range(1, len(report_df) + 1)
    )

    return report_df


# ==========================================
# 6. FORMAT OPPORTUNITY WORKSHEETS
# ==========================================

def format_report_sheet(worksheet):

    worksheet.freeze_panes = "C2"
    worksheet.auto_filter.ref = worksheet.dimensions
    worksheet.sheet_view.showGridLines = False

    header_fill = PatternFill(
        "solid",
        fgColor="17365D"
    )

    for cell in worksheet[1]:

        cell.fill = header_fill

        cell.font = Font(
            bold=True,
            color="FFFFFF",
            size=11
        )

        cell.alignment = Alignment(
            vertical="center",
            horizontal="center",
            wrap_text=True
        )

    worksheet.row_dimensions[1].height = 32

    for index, width in enumerate(
        COLUMN_WIDTHS,
        start=1
    ):

        column_letter = worksheet.cell(
            row=1,
            column=index
        ).column_letter

        worksheet.column_dimensions[
            column_letter
        ].width = width

    status_colours = {
        "Open": "E2F0D9",
        "Closed": "E7E6E6",
        "Upcoming": "DDEBF7",
        "Cancelled": "E7E6E6",
        "Suspended": "FFF2CC",
        "Unknown": "FFF2CC"
    }

    for row in worksheet.iter_rows(min_row=2):

        worksheet.row_dimensions[
            row[0].row
        ].height = 90

        for cell in row:

            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

            if cell.row % 2 == 0:
                cell.fill = PatternFill(
                    "solid",
                    fgColor="F2F6FA"
                )

            if isinstance(
                cell.value,
                (date, datetime)
            ):
                cell.number_format = "DD-MM-YYYY"

        # Status formatting
        status_cell = row[9]

        status_cell.fill = PatternFill(
            "solid",
            fgColor=status_colours.get(
                status_cell.value,
                "FFFFFF"
            )
        )

        status_cell.font = Font(bold=True)

        # Action formatting
        action_cell = row[10]

        action = str(action_cell.value)

        if action.startswith("Urgent"):

            action_cell.fill = PatternFill(
                "solid",
                fgColor="FCE8E6"
            )

            action_cell.font = Font(
                bold=True,
                color="9C0006"
            )

        elif (
            "verification" in action.lower()
            or "priority" in action.lower()
        ):

            action_cell.fill = PatternFill(
                "solid",
                fgColor="FFF2CC"
            )

        # Clickable application or source link
        link_cell = row[11]

        if str(link_cell.value).startswith(
            ("https://", "http://")
        ):

            link_cell.hyperlink = link_cell.value
            link_cell.style = "Hyperlink"

            link_cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )


# ==========================================
# 7. CREATE EXECUTIVE SUMMARY
# ==========================================

def create_summary(
    worksheet,
    structured_df,
    pdf_df,
    ai_df,
    opportunities_df,
    review_df
):

    total_announcements = len(structured_df)

    successful = ai_df[
        ai_df.apply(
            processing_successful,
            axis=1
        )
    ]

    analysed = len(successful)

    total_relevant = len(opportunities_df)

    open_count = (
        opportunities_df["Status"] == "Open"
    ).sum()

    closed_count = (
        opportunities_df["Status"] == "Closed"
    ).sum()

    urgent_count = (
        opportunities_df["Action Required"]
        == "Urgent - Evaluate immediately"
    ).sum()

    worksheet.merge_cells("A1:B1")

    worksheet["A1"] = (
        "GRANT & AWARD MONITORING REPORT"
    )

    worksheet["A1"].font = Font(
        bold=True,
        size=18,
        color="FFFFFF"
    )

    worksheet["A1"].fill = PatternFill(
        "solid",
        fgColor="17365D"
    )

    worksheet["A1"].alignment = Alignment(
        vertical="center"
    )

    worksheet.row_dimensions[1].height = 42

    worksheet.append(["Report generated", datetime.now()])
    worksheet.append(["Source", "Bureau of Energy Efficiency"])
    worksheet.append([])
    worksheet.append(["MONITORING RESULTS", "COUNT"])

    metrics = [

        ("Announcements discovered",
         total_announcements),

        ("PDF candidates processed",
         len(pdf_df)),

        ("Documents successfully AI analysed",
         analysed),

        ("Announcements without successful AI analysis",
         max(total_announcements - analysed, 0)),

        ("Relevant opportunity records",
         total_relevant),

        ("Reported open opportunities",
         int(open_count)),

        ("Closed opportunities",
         int(closed_count)),

        ("Urgent opportunities",
         int(urgent_count)),

        ("Management review records",
         len(review_df)),

        ("Backend review flags",
         int(ai_df["Review Required"].map(
             is_true
         ).sum()))

    ]

    for metric in metrics:
        worksheet.append(metric)

    worksheet.append([])

    if total_relevant == 0:

        message = (
            "No relevant opportunities were identified "
            "among the successfully analysed documents."
        )

    else:

        message = (
            f"{total_relevant} relevant opportunity "
            "record(s) identified. Refer to the "
            "Opportunities worksheet."
        )

    worksheet.append(["MANAGEMENT SUMMARY", message])

    worksheet.append([

        "Coverage limitation",

        "Not all website announcements are AI analysed. "
        "Keyword exclusions, non-PDF links and processing "
        "failures may limit coverage."

    ])

    worksheet.append([

        "Decision guidance",

        "Verify eligibility and critical information "
        "before committing to an application."

    ])

    worksheet["B2"].number_format = (
        "DD-MM-YYYY HH:MM"
    )

    worksheet.column_dimensions["A"].width = 53
    worksheet.column_dimensions["B"].width = 75

    worksheet.sheet_view.showGridLines = False

    for row in worksheet.iter_rows(min_row=2):

        for cell in row:

            cell.alignment = Alignment(
                vertical="center",
                wrap_text=True
            )

        worksheet.row_dimensions[
            row[0].row
        ].height = 28

        row[0].font = Font(bold=True)

        if row[0].value in [
            "MANAGEMENT SUMMARY",
            "Coverage limitation",
            "Decision guidance"
        ]:

            worksheet.row_dimensions[
                row[0].row
            ].height = 60

    for cell in worksheet[5]:

        cell.fill = PatternFill(
            "solid",
            fgColor="17365D"
        )

        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )


# ==========================================
# 8. GENERATE MASTER EXCEL REPORT
# ==========================================

def generate_report(run_dir):

    run_dir = Path(run_dir).resolve()

    structured_file = (
        run_dir / "bee_structured_results.xlsx"
    )

    pdf_file = (
        run_dir / "bee_pdf_results.xlsx"
    )

    ai_file = (
        run_dir / "bee_opportunity_results.xlsx"
    )

    output_file = (
        run_dir / "master_opportunity_report.xlsx"
    )

    for file in [
        structured_file,
        pdf_file,
        ai_file
    ]:

        if not file.exists():
            raise FileNotFoundError(
                f"Required report not found: {file}"
            )

    structured_df = pd.read_excel(
        structured_file,
        sheet_name="All Announcements"
    )

    pdf_df = pd.read_excel(pdf_file)

    ai_df = pd.read_excel(
        ai_file,
        sheet_name="All Documents"
    )

    successful_mask = ai_df.apply(
        processing_successful,
        axis=1
    )

    relevant_mask = ai_df[
        "AI Relevant"
    ].map(is_true)

    irrelevant_mask = ai_df[
        "AI Relevant"
    ].map(is_false)

    review_mask = ai_df[
        "Review Required"
    ].map(is_true)

    # Successfully identified relevant opportunities
    relevant_source = ai_df[
        successful_mask & relevant_mask
    ]

    # Relevant or uncertain records requiring review,
    # plus all failed AI analyses
    review_source = ai_df[
        (~successful_mask)
        | (
            ~irrelevant_mask
            & (review_mask | ~relevant_mask)
        )
    ]

    opportunities_df = prepare_report(
        relevant_source
    )

    review_df = prepare_report(
        review_source
    )

    with pd.ExcelWriter(
        output_file,
        engine="openpyxl"
    ) as writer:

        summary_sheet = (
            writer.book.create_sheet(
                "Executive Summary"
            )
        )

        opportunities_df.to_excel(
            writer,
            sheet_name="Opportunities",
            index=False
        )

        review_df.to_excel(
            writer,
            sheet_name="Review Required",
            index=False
        )

        create_summary(
            summary_sheet,
            structured_df,
            pdf_df,
            ai_df,
            opportunities_df,
            review_df
        )

        format_report_sheet(
            writer.sheets["Opportunities"]
        )

        format_report_sheet(
            writer.sheets["Review Required"]
        )

    print("=" * 60)
    print("MASTER OPPORTUNITY REPORT")
    print("=" * 60)

    print("Announcements:", len(structured_df))
    print("AI records:", len(ai_df))
    print("Relevant opportunities:", len(opportunities_df))
    print("Management review:", len(review_df))

    print("\nReport saved to:")
    print(output_file)

    return output_file


# ==========================================
# 9. MAIN
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="Generate management report"
    )

    parser.add_argument(
        "--run-dir",
        type=Path,
        default=DATA_DIR,
        help="Directory containing pipeline reports"
    )

    args = parser.parse_args()

    generate_report(args.run_dir)


if __name__ == "__main__":
    main()
