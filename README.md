# Opportunity Monitoring Tool

An AI-assisted Python pipeline for discovering, extracting and reporting grants, awards and other relevant opportunities published by organisations on the web.

**Project status:** First working BEE baseline. Multi-website support is planned, not yet implemented.

## 1. Overview

The tool currently monitors the [Bureau of Energy Efficiency (BEE)](https://beeindia.gov.in/). It collects announcements, downloads PDF documents, extracts their contents, uses an AI model to identify relevant opportunities, and produces an Excel management report.

The long-term objective is to support multiple organisations through a shared document processing, AI analysis and reporting pipeline.

## 2. Current features

- Structured website announcement extraction.
- PDF downloading and native text extraction using PyMuPDF.
- OCR fallback for pages with insufficient native text, subject to local OCR configuration.
- Gemini-powered opportunity classification and structured information extraction.
- Pydantic schema validation, evidence checks and manual review flags.
- Excel reporting using pandas and openpyxl.
- Separate timestamped execution directories to preserve previous results.
- Sequential pipeline execution with output checks and retention of partial results on failure.
- Replaceable AI provider interface, with Gemini currently implemented.

## 3. Architecture

```mermaid
flowchart TD
    A[main.py] --> B[Website scraping]
    B --> C[PDF downloading and text extraction]
    C --> D[AI opportunity extraction]
    E[Prompts and schemas] --> D
    F[LLM factory and Gemini provider] --> D
    D --> G[Management report generation]
    G --> H[master_opportunity_report.xlsx]
```

The scraping stage collects information; the document extraction stage converts documents into text; the AI stage interprets that text; and the reporting stage prepares the final workbook. Keeping these responsibilities separate makes future changes easier.

## 4. Project structure

```text
opportunity-monitoring-tool/
├── llm/
│   ├── __init__.py
│   ├── base.py
│   ├── factory.py
│   └── gemini_provider.py
├── data/                       # Local inputs and generated outputs
├── bee_inspector.py
├── bee_scraper.py
├── bee_targeted_scraper.py
├── bee_structured_scraper.py
├── bee_pdf_extractor.py
├── opportunity_extractor.py
├── prompts.py
├── schemas.py
├── report_generator.py
├── config.py
├── main.py
├── test_opportunities.py
├── requirements.txt
├── .env                        # Local secrets; never commit
├── .env.example                # Safe configuration template
├── .gitignore
└── README.md
```

| File | Responsibility |
| --- | --- |
| `main.py` | Runs the four pipeline stages in sequence and checks their outputs. |
| `config.py` | Manages data paths and timestamped run directories. |
| `bee_structured_scraper.py` | Collects structured announcements from BEE. |
| `bee_pdf_extractor.py` | Downloads PDFs and extracts text, with OCR fallback. |
| `opportunity_extractor.py` | Analyses documents and checks extracted information. |
| `prompts.py` | Defines instructions sent to the AI model. |
| `schemas.py` | Defines the expected structured output. |
| `report_generator.py` | Builds the management workbook. |
| `llm/base.py` | Defines the common AI provider interface. |
| `llm/factory.py` | Selects and configures the AI provider. |
| `llm/gemini_provider.py` | Handles Gemini API calls and selected transient-error retries. |
| `llm/__init__.py` | Marks the directory as a regular Python package. |
| `bee_inspector.py`, `bee_scraper.py`, `bee_targeted_scraper.py` | Earlier development and website inspection utilities. |
| `test_opportunities.py` | Tests extraction against local PDF documents. |

## 5. Installation

### Prerequisites

- Python (the existing development environment uses Python 3.14; other versions have not been verified).
- Internet access and a valid Gemini API key with access to the selected model.
- Git, if cloning the repository.
- Tesseract language data for OCR of scanned documents.

### Set up the environment (Windows PowerShell)

Open a terminal in the project root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` for the commands. The dependency versions are pinned in `requirements.txt`; installation compatibility has not been independently verified on a clean machine.

### Configure the AI provider

Copy `.env.example` to `.env` (if the template is not present, create `.env` manually):

```powershell
Copy-Item .env.example .env
```

Set the following variables in `.env`:

```dotenv
LLM_PROVIDER=gemini
LLM_MODEL=your_supported_gemini_model
GEMINI_API_KEY=your_api_key_here
```

Replace the placeholders with your own values. Obtain and manage Gemini API credentials through [Google AI Studio](https://aistudio.google.com/). Do not commit real credentials.

### Configure OCR

The current PDF extractor uses the Windows-specific tessdata path `C:\Program Files\Tesseract-OCR\tessdata` and the languages `eng+hin`. Install the appropriate English and Hindi language data and adjust the path in `bee_pdf_extractor.py` if your installation differs. Native PDF text extraction does not require OCR language data.

## 6. Running the pipeline

From the project root, with the environment configured:

```powershell
python main.py
```

The pipeline runs the following stages:

| Stage | Script | Output |
| --- | --- | --- |
| 1 | `bee_structured_scraper.py` | `bee_structured_results.xlsx` |
| 2 | `bee_pdf_extractor.py` | `bee_pdf_results.xlsx` |
| 3 | `opportunity_extractor.py` | `bee_opportunity_results.xlsx` |
| 4 | `report_generator.py` | `master_opportunity_report.xlsx` |

Each stage must finish successfully and produce a new or updated, non-empty expected output file before the next stage begins. These checks do not guarantee the factual accuracy or completeness of the report.

## 7. Output files

Each complete pipeline invocation creates a separate directory:

```text
data/
└── YYYY-MM-DD/
    └── BEE/
        └── HH-MM-SS/
            ├── pdfs/
            ├── extracted_text/
            ├── bee_structured_results.xlsx
            ├── bee_pdf_results.xlsx
            ├── bee_opportunity_results.xlsx
            └── master_opportunity_report.xlsx
```

The final management workbook is `master_opportunity_report.xlsx`. Intermediate spreadsheets, downloaded PDFs and extracted text are retained for inspection. Failed runs may contain only partial results. Previous run directories are not automatically deleted or consolidated.

## 8. Testing individual documents

Place test PDFs directly inside `data/test_documents/`, then run:

```powershell
python test_opportunities.py
```

The script processes the PDFs and writes corresponding `.txt` and `.json` files alongside them. It uses the configured AI provider and therefore consumes API quota. The current test script supplies a Ministry of Steel source URL; adapt that URL before testing documents from unrelated organisations. This is a manual extraction test utility, not a comprehensive automated regression suite.

## 9. AI provider architecture

All AI providers are expected to implement the interface in `llm/base.py`:

```python
def generate(self, prompt: str) -> str:
    ...
```

`llm/factory.py` reads the provider and model configuration and creates the corresponding provider instance. Gemini is currently the only supported provider.

- To replace a revoked or expired key, update the local `.env` file.
- To change Gemini models, update `LLM_MODEL` to an accessible supported model and retest extraction.
- To integrate another AI service, implement a provider adapter, register it in the factory, add its dependencies and configuration, and test compatibility with the extraction schema.

The Gemini provider retries selected transient API errors up to four total attempts. Automatic provider failover is not implemented.

## 10. Security and responsible use

- Keep `.env`, API keys, virtual environments and generated data out of version control.
- Commit only a placeholder `.env.example` configuration file.
- Rotate credentials if they may have been exposed; ignoring a file does not remove it from existing Git history.
- Document text is sent to the configured AI service for analysis. Do not process confidential material without appropriate authorisation and data-handling checks.
- Respect website access policies, applicable terms and reasonable request rates.
- Verify deadlines, funding amounts, eligibility and application links against original source documents before acting on AI-generated results.

## 11. Current limitations

- The main pipeline is specific to BEE; adding another website requires development.
- Website layout changes may break announcement extraction.
- Scanned or poorly formatted documents may require manual review.
- AI output can contain omissions or errors despite schema and evidence checks.
- Date fields in the uploaded baseline schema use Python `date` values. Preserving incomplete dates such as `May 2025` without inventing a day requires coordinated schema, prompt and reporting changes.
- Historical deduplication, change detection, scheduling, notifications and automatic AI provider fallback are not yet implemented.
- Clean-machine installation and comprehensive automated regression testing remain to be verified.

## 12. Development roadmap

- [x] BEE announcement scraping and structured output.
- [x] PDF processing and OCR fallback logic.
- [x] Gemini integration and provider abstraction.
- [x] Management reporting and pipeline orchestration.
- [ ] Secure GitHub baseline and version tagging.
- [ ] Common website scraper interface and standard announcement format.
- [ ] Ministry of Steel integration, followed by additional sources such as DST and ANRF.
- [ ] Shared PDF and HTML document processing.
- [ ] Partial-date preservation and expanded extraction tests.
- [ ] Cross-source consolidated reporting and duplicate detection.
- [ ] Historical opportunity tracking and deadline change detection.
- [ ] Additional AI providers and failure recovery.
- [ ] Scheduled monitoring, notifications and deployment.

The intended future architecture is multiple website adapters feeding a common document extraction, AI analysis and reporting system, rather than separate end-to-end pipelines for every website.

## 13. References

- [Bureau of Energy Efficiency](https://beeindia.gov.in/)
- [Google Gemini API documentation](https://ai.google.dev/gemini-api/docs)
- [PyMuPDF documentation](https://pymupdf.readthedocs.io/)
- [Pydantic documentation](https://docs.pydantic.dev/)
- [Python documentation](https://docs.python.org/3/)
- [Git ignore documentation](https://git-scm.com/docs/gitignore)

## 14. License

No license has been selected for this project yet.
