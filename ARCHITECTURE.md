# Architecture

This document explains the end-to-end architecture, core modules, and processing flow for the Universal IOM Document Converter.

## 1. High-Level Components

- `app_final.py`
  - Streamlit UI
  - Single/bulk upload orchestration
  - Output rendering and downloads
- `universal_parser.py`
  - File type detection
  - Format-specific extraction paths
  - OCR + PDF text extraction
  - LLM fallback for unstructured inputs
- `groq_parser.py`
  - Groq LLM prompt construction
  - JSON cleanup and parsing
  - Extraction completeness metrics
- `service_mapper.py`
  - Service keyword-to-ID mapping
  - Discount-rule extraction from service text

## 2. Data Flow Diagram

```mermaid
flowchart LR
    U[User] --> S[Streamlit UI app_final.py]
    S --> P[parse_document universal_parser.py]

    P --> T{File Type}
    T --> J[JSON direct parse]
    T --> C[CSV/Excel structured parse]
    T --> X[CSV/Excel unstructured -> text]
    T --> R[RTF -> striprtf]
    T --> Q[TXT]
    T --> D[PDF -> pdfplumber text]
    T --> I[Image -> OCR preprocess + pytesseract]

    X --> L[Groq LLM parse_text_with_groq]
    R --> L
    Q --> L
    D --> L
    I --> L

    J --> N[Normalized JSON]
    C --> N
    L --> N

    N --> V[validate_extraction]
    V --> M[map_services_to_ids]
    M --> W[extract_discount_rules]
    W --> O[Final output JSON]

    O --> S
```

## 3. Sequence (Single Upload)

```mermaid
sequenceDiagram
    participant User
    participant UI as app_final.py
    participant Parser as universal_parser.py
    participant Groq as groq_parser.py
    participant Mapper as service_mapper.py

    User->>UI: Upload file
    UI->>Parser: parse_document(file_path, bytes, api_key)
    Parser->>Parser: detect_file_type()

    alt structured JSON/CSV/Excel
        Parser-->>UI: result, used_llm=False
    else unstructured/RTF/TXT/PDF/Image
        Parser->>Groq: parse_text_with_groq()/parse_rtf_with_groq()
        Groq-->>Parser: normalized dict
        Parser-->>UI: result, used_llm=True
    end

    UI->>Groq: validate_extraction(result)
    UI->>Mapper: map_services_to_ids(result.services_offered)
    UI->>Mapper: extract_discount_rules(result.services_offered)
    UI-->>User: JSON + metrics + service IDs + rules
```

## 4. Parsing Decision Logic

1. Detect extension.
2. If extension indicates structured content and schema is recognizable, parse directly (no LLM).
3. Else convert to text and pass to Groq parser.
4. Normalize output to expected IOM structure.

## 5. OCR Approach (Images)

Image extraction uses a multi-pass OCR strategy:
- Resize image (2x)
- Grayscale + auto-contrast
- Sharpen + median denoise
- Binary thresholding
- OCR with multiple PSM configs
- Merge unique OCR blocks
- Send merged text to LLM parser
- If `date` is missing, apply regex-based date fallback from OCR text

## 6. Post-Processing

After parsing:
- `validate_extraction`: completeness and critical field checks
- `map_services_to_ids`: maps service mentions to known IDs
- `extract_discount_rules`: extracts `%` rules with service mapping

Bulk mode additionally builds:
- consolidated `bulk_rules_table`
- per-row summary sentence:
  - `{discount}% discount on {service_name} ({service_ids}) for {company_name}`

## 7. Output Model

Each successful result can include:
- Extracted IOM fields
- `service_ids_mapped`
- `rules`

Bulk view adds envelope metadata:
- `file_name`
- `status`
- `file_type`
- `used_llm`
- `stats`
- `result`

## 8. Error Handling

- Parsing errors are wrapped with file-type context
- Bulk pipeline is fail-safe per file (one file failure does not stop batch)
- Temporary files are always cleaned in `finally`

## 9. Extensibility

To add a new file type:
1. Add extension mapping in `detect_file_type`.
2. Add parser branch in `parse_document`.
3. Normalize output to the existing schema.
4. Reuse mapping/rules post-processing in `app_final.py`.
