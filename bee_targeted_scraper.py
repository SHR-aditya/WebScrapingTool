
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, urldefrag
import pandas as pd
from pathlib import Path
from datetime import datetime
import re
import time


# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_URL = "https://beeindia.gov.in/"

SOURCES = {
    "Announcements": (
        BASE_URL + "show_content.php?"
        "lang=1&level=0&ls_id=120&lid=298"
    ),
    "News and Events": (
        BASE_URL + "show_content.php?"
        "lang=1&level=0&ls_id=127&lid=299"
    ),
    "Energy Conservation Awards": (
        BASE_URL + "show_content.php?"
        "lang=1&level=2&ls_id=240&lid=388"
    ),
    "Innovation Challenge": (
        BASE_URL + "show_content.php?"
        "lang=1&level=2&ls_id=239&lid=386"
    ),
    "Energy Conservation Award - Additional": (
        BASE_URL + "show_content.php?"
        "lang=1&level=1&ls_id=117&lid=296"
    )
}

KEYWORDS = {
    "Grant": [
        "grant",
        "grants",
        "funding",
        "financial assistance",
        "financial support"
    ],
    "Award": [
        "award",
        "awards",
        "neca",
        "neeia",
        "recognition"
    ],
    "Innovation": [
        "innovation",
        "challenge",
        "hackathon",
        "competition"
    ],
    "Call for Proposals": [
        "call for proposals",
        "call for proposal",
        "invites proposals",
        "invites applications",
        "invitation for applications"
    ],
    "EOI / RFP": [
        "expression of interest",
        "request for proposal",
        "eoi",
        "rfp"
    ]
}

EXCLUDE_KEYWORDS = [
    "recruitment",
    "vacancy",
    "vacancies",
    "painting competition",
    "school children",
    "newsletter",
    "annual report",
    "admit card",
    "appointment rules",
    "answer key"
]

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)

session = requests.Session()

session.headers.update({
    "User-Agent": "GrantAwardMonitor/1.0"
})


# ==========================================
# 2. CLEAN ANNOUNCEMENT TITLES
# ==========================================

def clean_title(title):

    title = re.sub(
        r"\((?:PDF|Size:)[^)]*\)",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r"\[PDF\]",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r"\(\d+(?:\.\d+)?\s*(?:KB|MB|GB)\)",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r",?\s*opens in a new (?:window|tab)",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(r"\s+", " ", title)

    return title.strip(" •,-")


# ==========================================
# 3. CLASSIFY OPPORTUNITIES
# ==========================================

def classify_title(title):

    categories = []
    matched_keywords = []

    for category, words in KEYWORDS.items():

        for word in words:

            pattern = r"\b" + re.escape(word) + r"\b"

            if re.search(pattern, title, re.IGNORECASE):

                categories.append(category)
                matched_keywords.append(word)

    excluded = [
        word for word in EXCLUDE_KEYWORDS
        if word.lower() in title.lower()
    ]

    if excluded:
        status = "Excluded"

    elif categories:
        status = "Potential Opportunity"

    else:
        status = "Unclassified"

    return (
        ", ".join(dict.fromkeys(categories)),
        ", ".join(dict.fromkeys(matched_keywords)),
        status,
        ", ".join(excluded)
    )


# ==========================================
# 4. EXTRACT WEBSITE LINKS
# ==========================================

def extract_links(url):

    response = session.get(url, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    records = []

    for link in soup.find_all("a", href=True):

        title = clean_title(
            link.get_text(" ", strip=True)
        )

        href = link["href"].strip()

        if not title or not href:
            continue

        if href.lower().startswith(
            ("#", "javascript:", "mailto:", "tel:")
        ):
            continue

        full_url = urljoin(response.url, href)
        full_url = urldefrag(full_url).url

        parsed_url = urlparse(full_url)

        if parsed_url.scheme not in ("http", "https"):
            continue

        file_type = (
            "PDF"
            if parsed_url.path.lower().endswith(".pdf")
            else "Webpage"
        )

        records.append({
            "Title": title,
            "URL": full_url,
            "Type": file_type
        })

    return records


# ==========================================
# 5. MAIN SCRAPING FUNCTION
# ==========================================

def main():

    all_records = []
    run_summary = []

    # Load the previously extracted homepage links
    baseline_file = DATA_DIR / "bee_raw_links.xlsx"

    baseline = pd.read_excel(baseline_file)

    homepage_urls = {
        urldefrag(str(url)).url
        for url in baseline["URL"].dropna()
    }

    print("=" * 50)
    print("BEE TARGETED SCRAPER")
    print("=" * 50)

    print(
        f"Homepage baseline: "
        f"{len(homepage_urls)} unique URLs"
    )

    for source, url in SOURCES.items():

        print(f"\nScraping: {source}")

        try:

            records = extract_links(url)

            print(f"Links extracted: {len(records)}")

            for record in records:

                category, matched, status, excluded = (
                    classify_title(record["Title"])
                )

                record["Source"] = source
                record["Source Page"] = url
                record["Category"] = category
                record["Matched Keywords"] = matched
                record["Status"] = status
                record["Exclusion Reason"] = excluded

                record["Homepage Overlap"] = (
                    "Yes"
                    if record["URL"] in homepage_urls
                    else "No"
                )

                record["Detected On"] = (
                    datetime.now().strftime("%Y-%m-%d")
                )

                all_records.append(record)

            run_summary.append({
                "Source": source,
                "Status": "Success",
                "Links Found": len(records),
                "Error": ""
            })

        except requests.RequestException as error:

            print(f"Error: {error}")

            run_summary.append({
                "Source": source,
                "Status": "Failed",
                "Links Found": 0,
                "Error": str(error)
            })

        time.sleep(2)

    if not all_records:

        print("\nNo records extracted.")
        print("Existing files have not been modified.")

        return

    df = pd.DataFrame(all_records)

    df = df.drop_duplicates(
        subset=["Source", "Title", "URL"]
    )

    # Identify potential opportunities
    opportunities = df[
        df["Status"] == "Potential Opportunity"
    ].copy()

    # Prioritise links not found on the homepage
    opportunities = opportunities.sort_values(
        by="Homepage Overlap"
    )

    opportunities = opportunities.drop_duplicates(
        subset=["URL"]
    )

    # Identify additional links from dedicated pages
    additional_links = df[
        df["Homepage Overlap"] == "No"
    ].drop_duplicates(subset=["URL"])

    excluded_records = df[
        df["Status"] == "Excluded"
    ].drop_duplicates(subset=["URL"])

    # Export results
    output_file = DATA_DIR / "bee_targeted_results.xlsx"

    with pd.ExcelWriter(
        output_file,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            sheet_name="All Extracted Links",
            index=False
        )

        opportunities.to_excel(
            writer,
            sheet_name="Potential Opportunities",
            index=False
        )

        additional_links.to_excel(
            writer,
            sheet_name="Additional Links",
            index=False
        )

        excluded_records.to_excel(
            writer,
            sheet_name="Excluded Records",
            index=False
        )

        pd.DataFrame(run_summary).to_excel(
            writer,
            sheet_name="Run Summary",
            index=False
        )

    print("\n" + "=" * 50)
    print("SCRAPING SUMMARY")
    print("=" * 50)

    print(f"Sources checked: {len(SOURCES)}")
    print(f"Total records: {len(df)}")
    print(f"Unique URLs: {df['URL'].nunique()}")
    print(f"Additional links: {len(additional_links)}")
    print(f"Potential opportunities: {len(opportunities)}")
    print(f"Excluded records: {len(excluded_records)}")

    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()
