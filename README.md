# Universal IOM Document Converter

Parse IOM documents from multiple file formats into a normalized JSON structure, map services to service IDs, and generate discount rules.

## Overview

This project provides:
- Streamlit app (`app_final.py`)
- React frontend (`frontend/`) connected to FastAPI backend (`backend_api.py`)

Both support:
- Single-file extraction
- Bulk extraction
- Multi-format ingestion (RTF, TXT, JSON, CSV, Excel, PDF, Images)
- Service ID mapping from extracted service text
- Rule extraction in the form of `discount% on service (service_ids) for company`

## Key Capabilities

- Multi-format parser with fallback strategy:
  - Structured files (JSON/structured CSV/structured Excel): parsed without LLM
  - Unstructured files (RTF/TXT/PDF/Images/unstructured CSV/Excel): parsed with Groq LLM
- OCR preprocessing for images:
  - Upscaling, contrast enhancement, denoising, binarization, multi-pass OCR
- Post-processing:
  - `service_ids_mapped`
  - `rules` (discount rules with service IDs)
- Bulk mode outputs:
  - File-wise results
  - Consolidated bulk rules table with `company_name` and `summary`

## Architecture Diagram

```mermaid
flowchart TD
    A[Upload Input File(s)] --> B{Mode}
    B -->|Single| C1[Single Upload Pipeline]
    B -->|Bulk| C2[Bulk Upload Pipeline]

    C1 --> D[parse_document]
    C2 --> D

    D --> E{Detect File Type}

    E -->|JSON| F1[Direct JSON Parse]
    E -->|CSV/Excel structured| F2[Pandas Table Parse]
    E -->|CSV/Excel unstructured| F3[Table to Text + Groq]
    E -->|RTF| F4[RTF to Text + Groq]
    E -->|TXT| F5[Text + Groq]
    E -->|PDF| F6[PDF Text Extraction + Groq]
    E -->|Image| F7[OCR Preprocessing + OCR + Groq]

    F1 --> G[Normalized Result JSON]
    F2 --> G
    F3 --> G
    F4 --> G
    F5 --> G
    F6 --> G
    F7 --> G

    G --> H[validate_extraction]
    H --> I[map_services_to_ids]
    I --> J[extract_discount_rules]
    J --> K[Augmented Output<br/>result + service_ids_mapped + rules]

    K --> L1[Single UI: JSON + metrics + rules table]
    K --> L2[Bulk UI: file-wise JSON + bulk rules table + summary]
```

A larger architecture document is available in `ARCHITECTURE.md`.

## Project Structure

```text
RTF_to_json/
├── app_final.py          # Streamlit app (single + bulk)
├── backend_api.py        # FastAPI backend for React integration
├── universal_parser.py   # File-type detection and parsing pipeline
├── groq_parser.py        # Groq prompt/response parsing and extraction validation
├── service_mapper.py     # Service ID mapping + rule extraction
├── frontend/             # React UI (reference-based theme)
├── requirements.txt
├── services.tsv
└── ARCHITECTURE.md       # Detailed architecture and flow
```

## Parsing Strategy

1. Detect file type from extension in `universal_parser.py`.
2. Route to the best extractor:
   - Direct parse for structured inputs where possible
   - LLM extraction for unstructured/semi-structured inputs
3. Normalize output into IOM JSON schema.
4. Compute extraction completeness stats.
5. Map service text to service IDs.
6. Build discount rules from `services_offered`.

## Rules Section

Rules are derived from service lines containing percentages, for example:
- `10% discount on room rent`
- `20% Discount on Consultations`

Each rule includes:
- `service_name`
- `discount_percent`
- `service_ids`
- `category`
- `source_text`

In bulk mode, rules are additionally shown in a consolidated table with:
- `file_name`
- `company_name`
- `summary`

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API key

Set Groq API key in `.env`:

```env
GROQ_API_KEY=your_groq_api_key_here
```

If not set, you can enter it in the Streamlit sidebar.

### 3. Install Tesseract (required for image OCR)

macOS:
```bash
brew install tesseract
```

Ubuntu/Debian:
```bash
sudo apt install tesseract-ocr
```

### 4. Run Streamlit app (existing)

```bash
streamlit run app_final.py
```

### 5. Run FastAPI backend (for React)

```bash
uvicorn backend_api:app --reload --host 0.0.0.0 --port 8001
```

### 6. Run React frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend expects backend at `http://localhost:8000` by default.  
Frontend calls `/api/*` and Vite proxies requests to backend.  
To change proxy target:

```bash
VITE_PROXY_TARGET=http://localhost:8001 npm run dev
```

## Usage

### Single Upload
- Upload one document
- Inspect extracted JSON, service IDs, rules, and metrics
- Download result JSON

### Bulk Upload
- Upload multiple documents
- Inspect aggregate metrics and a combined rules table
- Inspect file-wise outputs
- Download combined bulk JSON

### React UI
- The React UI mirrors the command-center style from your reference screenshots.
- Placeholder logo is set at `frontend/public/logo-placeholder.svg`.
- Replace it later with your final brand asset (same filename or update path in `frontend/src/App.jsx`).

## Supported Formats

- `rtf`
- `txt`
- `json`
- `csv`
- `xlsx`, `xls`
- `pdf`
- `png`, `jpg`, `jpeg`, `bmp`, `tif`, `tiff`

## Notes on Accuracy

- Accuracy is highest for clean digital text documents.
- OCR-heavy files (photos/scans) depend on image quality and OCR clarity.
- For best OCR performance:
  - Use high-resolution scans
  - Keep text horizontal and high contrast
  - Avoid glare/shadows

## Troubleshooting

### Image extraction fails
- Ensure Tesseract is installed and in PATH.
- Try a cleaner, higher-resolution image.

### Missing date from image
- OCR pipeline includes date fallback extraction, but poor scans can still fail.

### LLM parsing error
- Verify Groq API key
- Retry request (temporary model/API response issues can occur)

## System Prompt (Project Working)

Use this prompt when you want another LLM/agent to understand and extend this project quickly:

```text
You are working on a Universal IOM Document Converter.

Goal:
- Accept single or bulk uploads across formats (RTF, TXT, JSON, CSV, Excel, PDF, Images)
- Extract structured IOM JSON
- Map extracted services to service IDs from a master table
- Generate discount rules and summaries

Core backend flow:
1. Detect file type from extension.
2. If structured (JSON / structured CSV/Excel), parse without LLM.
3. If unstructured (RTF/TXT/PDF/Image or unstructured tabular), convert to text and call Groq LLM.
4. Validate extraction completeness.
5. Map service text to service IDs.
6. Generate rules:
   - Primary: from services_offered
   - Fallback: from full parsed result text when primary rules are empty
7. Return API response for single and bulk:
   - single: result + stats + rules + service mappings
   - bulk: per-file results + consolidated bulk_rules_table

Frontend behavior:
- Single upload and bulk upload modes
- Shows metrics, rules table, and raw parsed JSON
- Bulk shows aggregated rules and per-file status/errors
- Horizontal scroll only inside rules tables, not page-wide

Files of interest:
- universal_parser.py      # format routing + OCR/PDF extraction + LLM handoff
- groq_parser.py           # prompt and JSON parsing
- service_mapper.py        # service ID mapping + rule extraction
- backend_api.py           # FastAPI endpoints
- frontend/src/App.jsx     # React UI logic
- frontend/src/api.js      # API calls
- frontend/src/styles.css  # layout + table scroll behavior

Constraints:
- Preserve current output schema
- Keep rules columns explicit (doc name vs mapped service table values)
- Ensure bulk mode remains resilient: one file failure must not fail whole batch
```

## License

Internal project / as per your organization policy.
