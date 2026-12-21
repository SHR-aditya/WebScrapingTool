
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import pandas as pd
from pathlib import Path

# Website URL
url = "https://beeindia.gov.in/"

# Output directory
data_dir = Path(__file__).resolve().parent / "data"
data_dir.mkdir(exist_ok=True)

try:
    # Retrieve website content
    response = requests.get(url, timeout=30)
    response.raise_for_status()

    print("Status Code:", response.status_code)

    # Parse HTML
    soup = BeautifulSoup(response.text, "html.parser")

    # Find all hyperlinks
    links = soup.find_all("a", href=True)

    print("Total Hyperlinks:", len(links))

    records = []

    # Extract information from each hyperlink
    for link in links:

        title = link.get_text(" ", strip=True)
        href = link["href"].strip()

        # Skip empty and non-web links
        if not title or not href:
            continue

        if href.lower().startswith(
            ("#", "javascript:", "mailto:", "tel:")
        ):
            continue

        # Convert relative URL into absolute URL
        full_url = urljoin(response.url, href)

        if not full_url.startswith(("https://", "http://")):
            continue

        # Identify PDF documents
        file_type = (
            "PDF" if full_url.split("?")[0]
            .split("#")[0].lower().endswith(".pdf")
            else "Webpage"
        )

        records.append({
            "Title": title,
            "URL": full_url,
            "Type": file_type
        })

    # Convert extracted records into a DataFrame
    df = pd.DataFrame(
        records,
        columns=["Title", "URL", "Type"]
    )

    print("Valid Records:", len(df))

    # Remove duplicate records
    df = df.drop_duplicates(
        subset=["Title", "URL"]
    )

    print("Unique Records:", len(df))

    # Count PDF documents
    print("PDF Links:", (df["Type"] == "PDF").sum())

    # Export data to Excel
    output_file = data_dir / "bee_raw_links.xlsx"

    df.to_excel(output_file, index=False)

    print("\nData saved successfully!")
    print("File Location:", output_file)

except requests.RequestException as error:
    print("Connection Error:", error)
