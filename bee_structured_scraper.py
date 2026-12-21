
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime
import pandas as pd
import re
from config import get_data_directory


# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_URL = "https://beeindia.gov.in/"

SOURCE_URL = (
    BASE_URL + "show_content.php?"
    "lang=1&level=0&ls_id=120&lid=298"
)

DATA_DIR = get_data_directory()
DATA_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = DATA_DIR / "bee_structured_results.xlsx"

KEYWORDS = {
    "Grant": [
        "grant", "grants", "funding",
        "financial assistance", "financial support"
    ],
    "Award": [
        "award", "awards", "neca", "neeia"
    ],
    "Innovation": [
        "innovation", "challenge", "hackathon"
    ],
    "Call for Proposals": [
        "call for proposals", "invites proposals",
        "invites applications"
    ],
    "EOI / RFP": [
        "expression of interest",
        "request for proposal", "eoi", "rfp"
    ]
}

EXCLUDE_KEYWORDS = [
    "recruitment",
    "vacancy",
    "vacancies",
    "technical and non-technical posts",
    "national examination",
    "verification of marks",
    "refresher course",
    "painting competition",
    "appointment and terms",
    "procurement of it infrastructure"
]

UPDATE_KEYWORDS = [
    "extension",
    "corrigendum",
    "addendum",
    "amendment",
    "cancellation",
    "revised",
    "postponement"
]


# ==========================================
# 2. CLASSIFICATION FUNCTION
# ==========================================

def classify_announcement(title):

    title_lower = title.lower()

    categories = []

    for category, keywords in KEYWORDS.items():

        for keyword in keywords:

            pattern = r"\b" + re.escape(keyword) + r"\b"

            if re.search(pattern, title_lower):
                categories.append(category)
                break

    exclusions = [
        word for word in EXCLUDE_KEYWORDS
        if word in title_lower
    ]

    updates = [
        word for word in UPDATE_KEYWORDS
        if word in title_lower
    ]

    if exclusions:
        relevance = "Excluded"

    elif updates:
        relevance = "Review Required"

    elif categories:
        relevance = "Potential Opportunity"

    else:
        relevance = "Unclassified"

    return {
        "Category": ", ".join(categories),
        "Relevance": relevance,
        "Update Keywords": ", ".join(updates),
        "Exclusion Reason": ", ".join(exclusions)
    }


# ==========================================
# 3. EXTRACT STRUCTURED ANNOUNCEMENTS
# ==========================================

def extract_announcements(html, source_url):

    soup = BeautifulSoup(html, "html.parser")

    table = soup.select_one("#customers")

    if table is None:
        raise ValueError(
            "Announcement table not found. "
            "Website structure may have changed."
        )

    rows = table.select("tbody tr")

    print("Announcement rows found:", len(rows))

    records = []

    for row in rows:

        cells = row.find_all("td", recursive=False)

        if len(cells) != 6:
            raise ValueError(
                "Unexpected announcement table structure."
            )

        title = cells[1].get_text(" ", strip=True)

        link = cells[1].find("a", href=True)

        if link is None:
            raise ValueError(
                f"Document link missing for: {title}"
            )

        full_url = urljoin(
            source_url,
            link["href"]
        )

        language = cells[2].get_text(strip=True)
        link_type = cells[3].get_text(strip=True)
        file_info = cells[4].get_text(" ", strip=True)
        updated_raw = cells[5].get_text(strip=True)

        # Convert date into standard format
        updated_date = pd.to_datetime(
            updated_raw,
            format="%d %B %Y",
            errors="coerce"
        )

        # Extract document format
        if "pdf" in file_info.lower():
            document_format = "PDF"

        elif "docx" in file_info.lower():
            document_format = "DOCX"

        elif link_type == "Content":
            document_format = "HTML"

        elif link_type == "URL Link":
            document_format = "External/URL Link"

        else:
            document_format = "Unknown"

        classification = classify_announcement(title)

        records.append({
            "Organisation": "Bureau of Energy Efficiency",
            "Title": title,
            "URL": full_url,
            "Language": language,
            "Link Type": link_type,
            "Document Format": document_format,
            "File Information": file_info,
            "Last Updated": updated_date,
            "Last Updated Raw": updated_raw,
            "Category": classification["Category"],
            "Relevance": classification["Relevance"],
            "Update Keywords": classification["Update Keywords"],
            "Exclusion Reason": classification["Exclusion Reason"],
            "Opportunity Status": "Not Verified",
            "Application Deadline": "",
            "Funding Amount": "",
            "Eligibility": "",
            "Source Page": source_url,
            "Detected On": datetime.now().strftime("%Y-%m-%d")
        })

    return records


# ==========================================
# 4. EXPORT RESULTS
# ==========================================

def export_results(records):

    df = pd.DataFrame(records)

    df = df.drop_duplicates(
        subset=["Title", "URL"]
    )

    df = df.sort_values(
        by="Last Updated",
        ascending=False
    )

    opportunities = df[
        df["Relevance"] == "Potential Opportunity"
    ]

    review = df[
        df["Relevance"] == "Review Required"
    ]

    excluded = df[
        df["Relevance"] == "Excluded"
    ]

    unclassified = df[
        df["Relevance"] == "Unclassified"
    ]

    with pd.ExcelWriter(
        OUTPUT_FILE,
        engine="openpyxl",
        date_format="YYYY-MM-DD",
        datetime_format="YYYY-MM-DD"
    ) as writer:

        sheets = {
            "All Announcements": df,
            "Potential Opportunities": opportunities,
            "Review Required": review,
            "Excluded": excluded,
            "Unclassified": unclassified
        }

        for sheet_name, data in sheets.items():

            data.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

            worksheet = writer.sheets[sheet_name]

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

    print("\n" + "=" * 50)
    print("SCRAPING SUMMARY")
    print("=" * 50)

    print("Total Announcements:", len(df))
    print("PDF Documents:",
          (df["Document Format"] == "PDF").sum())

    print("Potential Opportunities:", len(opportunities))
    print("Review Required:", len(review))
    print("Excluded:", len(excluded))
    print("Unclassified:", len(unclassified))

    print("\nResults saved to:", OUTPUT_FILE)


# ==========================================
# 5. MAIN FUNCTION
# ==========================================

def main():

    try:

        response = requests.get(
            SOURCE_URL,
            timeout=30,
            headers={
                "User-Agent": "GrantAwardMonitor/1.0"
            }
        )

        response.raise_for_status()

        print("Status Code:", response.status_code)

        records = extract_announcements(
            response.content,
            response.url
        )

        if not records:
            print("No announcements found.")
            print("Existing output has not been modified.")
            return

        export_results(records)

    except (requests.RequestException, ValueError) as error:

        print("Scraping failed:", error)

    except PermissionError:

        print("Please close the Excel output file and retry.")


if __name__ == "__main__":
    main()
