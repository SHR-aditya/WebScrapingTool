
import requests
import pandas as pd
import pymupdf
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import time
from config import get_data_directory


# ==========================================
# 1. CONFIGURATION
# ==========================================

DATA_DIR = get_data_directory()
DATA_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILE = DATA_DIR / "bee_structured_results.xlsx"
OUTPUT_FILE = DATA_DIR / "bee_pdf_results.xlsx"

PDF_DIR = DATA_DIR / "pdfs"
TEXT_DIR = DATA_DIR / "extracted_text"

PDF_DIR.mkdir(parents=True, exist_ok=True)
TEXT_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 25 * 1024 * 1024

# OCR configuration
TESSDATA_DIR = Path(
    r"C:\Program Files\Tesseract-OCR\tessdata"
)

OCR_LANGUAGE = "eng+hin"
OCR_DPI = 300
MIN_TEXT_LENGTH = 50

session = requests.Session()

session.headers.update({
    "User-Agent": "GrantAwardMonitor/1.0"
})


# ==========================================
# 2. DOWNLOAD PDF
# ==========================================

def download_pdf(url, file_path):

    with session.get(
        url,
        timeout=60,
        allow_redirects=True,
        stream=True
    ) as response:

        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        )

        final_url = response.url

        content = bytearray()

        for chunk in response.iter_content(
            chunk_size=8192
        ):

            content.extend(chunk)

            if len(content) > MAX_FILE_SIZE:
                raise ValueError(
                    "Document exceeds 25 MB limit."
                )

        # Verify actual PDF signature
        if not content.startswith(b"%PDF-"):

            raise ValueError(
                f"Response is not a PDF. "
                f"Content-Type: {content_type}"
            )

        file_path.write_bytes(content)

    return final_url, content_type


# ==========================================
# 3. EXTRACT PDF TEXT
# ==========================================


def extract_pdf_text(pdf_path):

    pages = []
    empty_pages = 0
    ocr_pages = 0
    native_pages = 0

    with pymupdf.open(pdf_path) as document:

        page_count = len(document)

        for page_number, page in enumerate(
            document, start=1
        ):

            # Attempt native text extraction
            text = page.get_text(
                "text", sort=True
            ).strip()

            method = "Native Text"

            # Use OCR if native text is insufficient
            if len(text) < MIN_TEXT_LENGTH:

                print(
                    f"  Running OCR on page {page_number}..."
                )

                try:

                    text_page = page.get_textpage_ocr(
                        language=OCR_LANGUAGE,
                        dpi=OCR_DPI,
                        full=True,
                        tessdata=str(TESSDATA_DIR)
                    )

                    ocr_text = page.get_text(
                        "text",
                        textpage=text_page,
                        sort=True
                    ).strip()

                    if len(ocr_text) > len(text):

                        text = ocr_text
                        method = "OCR"
                        ocr_pages += 1

                    else:

                        method = "Native Text - Review"
                        native_pages += 1

                except Exception as error:

                    print(
                        f"  OCR failed on page "
                        f"{page_number}: {error}"
                    )

                    method = "OCR Failed - Review"

            else:

                native_pages += 1

            if not text:

                empty_pages += 1

            pages.append(
                f"--- PAGE {page_number} ---\n"
                f"Extraction Method: {method}\n\n"
                f"{text}"
            )

    full_text = "\n\n".join(pages)

    return (
        full_text,
        page_count,
        empty_pages,
        ocr_pages,
        native_pages
    )



# ==========================================
# 4. GENERATE DOCUMENT ID
# ==========================================

def get_document_id(url):

    query = parse_qs(urlparse(url).query)

    ls_id = query.get("ls_id", ["unknown"])[0]
    lid = query.get("lid", ["unknown"])[0]

    return f"bee_{ls_id}_{lid}"


# ==========================================
# 5. MAIN FUNCTION
# ==========================================

def main():

    df = pd.read_excel(
        INPUT_FILE,
        sheet_name="All Announcements"
    )

    candidates = df[
        (df["Document Format"] == "PDF")
        &
        (df["Relevance"] != "Excluded")
    ].copy()

    print("=" * 50)
    print("BEE PDF EXTRACTOR")
    print("=" * 50)

    print("Total announcements:", len(df))
    print("PDF candidates:", len(candidates))

    results = []

    for _, row in candidates.iterrows():

        title = row["Title"]
        url = row["URL"]

        document_id = get_document_id(url)

        pdf_path = PDF_DIR / f"{document_id}.pdf"
        text_path = TEXT_DIR / f"{document_id}.txt"

        print("\nProcessing:", title)

        record = row.to_dict()

        try:

            final_url, content_type = download_pdf(
                url, pdf_path
            )

            (text, page_count, empty_pages, ocr_pages, native_pages) = extract_pdf_text(pdf_path)
            

            text_path.write_text(
                text,
                encoding="utf-8"
            )

            if empty_pages == page_count:

                status = "Extraction Failed"

            elif empty_pages > 0:

                status = "Partial Text - Review"

            elif ocr_pages > 0:

                status = "OCR Completed - Review"

            else:

                status = "Native Text - Review"

            record.update({
                "Resolved URL": final_url,
                "Content Type": content_type,
                "PDF Path": str(pdf_path),
                "Text Path": str(text_path),
                "Page Count": page_count,
                "Empty Pages": empty_pages,
                "Extraction Status": status,
                "Error": "",
                "OCR Pages": ocr_pages,
                "Native Text Pages": native_pages,
            })

            print("Pages:", page_count)
            print("Empty pages:", empty_pages)
            print("OCR pages:", ocr_pages)
            print("Native text pages:", native_pages)
            print("Status:", status)

        except Exception as error:

            record.update({
                "Extraction Status": "Failed",
                "Error": str(error)
            })

            print("Error:", error)

        results.append(record)

        time.sleep(2)

    results_df = pd.DataFrame(results)

    results_df.to_excel(
        OUTPUT_FILE,
        index=False
    )

    print("\n" + "=" * 50)
    print("EXTRACTION SUMMARY")
    print("=" * 50)

    if not results_df.empty:

        print(
            results_df["Extraction Status"]
            .value_counts()
            .to_string()
        )

    print("\nResults saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
