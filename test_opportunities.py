import time
from pathlib import Path

from bee_pdf_extractor import extract_pdf_text
from opportunity_extractor import analyse_document
from llm.factory import get_llm_provider


BASE_DIR = Path(__file__).resolve().parent
TEST_DIR = BASE_DIR / "data" / "test_documents"


def main():

    pdf_files = sorted(TEST_DIR.glob("*.pdf"))

    if not pdf_files:
        print("No test PDFs found.")
        return

    llm = get_llm_provider()

    print("=" * 60)
    print("POSITIVE OPPORTUNITY TESTING")
    print("=" * 60)

    print("Total test documents:", len(pdf_files))

    for index, pdf_path in enumerate(pdf_files, start=1):

        print(f"\n[{index}/{len(pdf_files)}]")
        print("Document:", pdf_path.name)

        try:

            (
                text,
                page_count,
                empty_pages,
                ocr_pages,
                native_pages
            ) = extract_pdf_text(pdf_path)

            print("Total pages:", page_count)
            print("Native text pages:", native_pages)
            print("OCR pages:", ocr_pages)
            print("Empty pages:", empty_pages)

            if page_count == 0 or empty_pages == page_count:
                raise ValueError("No document text extracted.")

            # Save extracted text for verification
            text_path = pdf_path.with_suffix(".txt")

            text_path.write_text(
                text,
                encoding="utf-8"
            )

            # Reuse existing AI extraction engine
            opportunity = analyse_document(
                llm,
                pdf_path.stem,
                "https://steel.gov.in/",
                text
            )

            # Flag OCR and incomplete extraction
            if ocr_pages > 0 or empty_pages > 0:

                opportunity.review_required = True

                reason = (
                    f"OCR pages: {ocr_pages}; "
                    f"Empty pages: {empty_pages}. "
                    "Verify critical information."
                )

                opportunity.review_reason = "; ".join(
                    filter(None, [
                        opportunity.review_reason,
                        reason
                    ])
                )

            # Save structured AI output
            output_path = pdf_path.with_suffix(".json")

            output_path.write_text(
                opportunity.model_dump_json(indent=4),
                encoding="utf-8"
            )

            print("\nAI EXTRACTION RESULTS")
            print("-" * 60)

            print("Title:", opportunity.title)
            print("Organisation:", opportunity.organisation)
            print("Type:", opportunity.opportunity_type)
            print("Relevant:", opportunity.is_relevant)
            print("Status:", opportunity.status)
            print("Funding:", opportunity.funding_amount)
            print("Deadline:", opportunity.application_deadline)
            print("Application URL:", opportunity.application_url)
            print("Eligibility:", opportunity.eligibility)
            print("Review required:", opportunity.review_required)
            print("Review reason:", opportunity.review_reason)

            print("\nResults saved to:", output_path)

        except Exception as error:

            print("Processing failed:", type(error).__name__)
            print("Error:", str(error))

        if index < len(pdf_files):
            time.sleep(5)


if __name__ == "__main__":

    main()