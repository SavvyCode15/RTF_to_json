"""Universal Document Parser - Handles multiple formats with cost optimization."""
import json
import re
import pandas as pd
from pathlib import Path
from groq_parser import parse_rtf_with_groq, parse_text_with_groq


def detect_file_type(filename: str) -> str:
    """Detect file type from extension."""
    ext = Path(filename).suffix.lower()
    
    if ext == '.rtf':
        return 'rtf'
    elif ext == '.txt':
        return 'text'
    elif ext == '.json':
        return 'json'
    elif ext in ['.xlsx', '.xls']:
        return 'excel'
    elif ext == '.csv':
        return 'csv'
    elif ext in ['.png', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff']:
        return 'image'
    elif ext == '.pdf':
        return 'pdf'
    else:
        return 'unknown'


def parse_json_file(content: str) -> dict:
    """Parse JSON file - No LLM needed ($0 cost)."""
    try:
        data = json.loads(content)
        # Validate it has expected structure
        if isinstance(data, dict):
            return data
        else:
            raise ValueError("JSON must be an object")
    except json.JSONDecodeError as e:
        raise Exception(f"Invalid JSON: {str(e)}")


def parse_csv_file(file_path: str) -> dict:
    """Parse CSV file - No LLM if structured ($0 cost)."""
    try:
        df = pd.read_csv(file_path)
        
        # Check if it's a structured IOM table
        if is_structured_iom_table(df):
            return convert_table_to_json(df)
        else:
            # Fallback to LLM for unstructured CSV
            return None  # Signal to use LLM
    except Exception as e:
        raise Exception(f"CSV parsing error: {str(e)}")


def parse_excel_file(file_path: str) -> dict:
    """Parse Excel file - No LLM if structured ($0 cost)."""
    try:
        df = pd.read_excel(file_path)
        
        # Check if it's a structured IOM table
        if is_structured_iom_table(df):
            return convert_table_to_json(df)
        else:
            # Fallback to LLM for unstructured Excel
            return None  # Signal to use LLM
    except Exception as e:
        raise Exception(f"Excel parsing error: {str(e)}")


def is_structured_iom_table(df: pd.DataFrame) -> bool:
    """Check if dataframe is a structured IOM table."""
    # Look for key columns
    columns_lower = [col.lower() for col in df.columns]
    
    key_fields = ['company', 'service', 'discount', 'date']
    matches = sum(1 for field in key_fields if any(field in col for col in columns_lower))
    
    # If 2+ key fields found, it's structured
    return matches >= 2


def convert_table_to_json(df: pd.DataFrame) -> dict:
    """Convert structured table to IOM JSON format."""
    result = {
        "document_type": "IOM Table",
        "company_details": {},
        "services_offered": {},
        "agreement_terms": {}
    }
    
    # Extract company info
    for col in df.columns:
        col_lower = col.lower()
        if 'company' in col_lower or 'name' in col_lower:
            result["company_details"]["name"] = str(df[col].iloc[0]) if len(df) > 0 else ""
        elif 'date' in col_lower:
            result["date"] = str(df[col].iloc[0]) if len(df) > 0 else ""
    
    # Extract services
    services = {}
    for _, row in df.iterrows():
        for col in df.columns:
            col_lower = col.lower()
            if 'service' in col_lower:
                service_name = str(row[col])
                if pd.notna(service_name):
                    # Look for discount in same row
                    for dcol in df.columns:
                        if 'discount' in dcol.lower():
                            discount = str(row[dcol])
                            if pd.notna(discount):
                                services[service_name] = discount
    
    if services:
        result["services_offered"] = services
    
    return result


def _extract_date_from_text(text: str) -> str:
    """Extract a likely date string from OCR text."""
    if not text:
        return ""

    cleaned = re.sub(r"\s+", " ", text)

    # Prefer dates found close to a 'date' label.
    date_label_window = re.search(r"(?i)\bdate\b.{0,60}", cleaned)
    prioritized_chunk = date_label_window.group(0) if date_label_window else cleaned

    month = (
        r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
        r"nov(?:ember)?|dec(?:ember)?)"
    )
    patterns = [
        rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{month}\s*,?\s*\d{{2,4}}\b",
        rf"\b{month}\s+\d{{1,2}}(?:st|nd|rd|th)?\s*,?\s*\d{{2,4}}\b",
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
        r"\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, prioritized_chunk, flags=re.IGNORECASE)
        if match:
            return match.group(0).strip()

    for pattern in patterns:
        match = re.search(pattern, cleaned, flags=re.IGNORECASE)
        if match:
            return match.group(0).strip()

    return ""


def parse_text_file(content: str, api_key: str) -> dict:
    """Parse text file - Requires LLM (~$0.003)."""
    return parse_text_with_groq(content, api_key)


def parse_rtf_file(content: str, api_key: str) -> dict:
    """Parse RTF file - Requires LLM (~$0.003)."""
    return parse_rtf_with_groq(content, api_key)


def parse_image_file(file_path: str, api_key: str) -> dict:
    """Parse image file - OCR + LLM (~$0.003)."""
    try:
        import pytesseract
        from PIL import Image, ImageEnhance, ImageFilter, ImageOps
        
        # Step 1: OCR (free) with preprocessing + multi-pass extraction
        base_image = Image.open(file_path).convert("RGB")

        # Upscale improves OCR on low-res screenshots/scans.
        w, h = base_image.size
        upscaled = base_image.resize((max(1, w * 2), max(1, h * 2)), Image.Resampling.LANCZOS)

        gray = ImageOps.grayscale(upscaled)
        contrast = ImageOps.autocontrast(gray)
        sharpened = ImageEnhance.Sharpness(contrast).enhance(2.2)
        denoised = sharpened.filter(ImageFilter.MedianFilter(size=3))
        binary = denoised.point(lambda x: 0 if x < 170 else 255, mode="1")

        ocr_configs = ("--oem 3 --psm 6", "--oem 3 --psm 11")
        images_to_read = [upscaled, contrast, denoised, binary]
        text_blocks = []
        for image_variant in images_to_read:
            for config in ocr_configs:
                text_blocks.append(pytesseract.image_to_string(image_variant, config=config))

        # De-duplicate while preserving order.
        seen = set()
        unique_blocks = []
        for block in text_blocks:
            normalized = re.sub(r"\s+", " ", block).strip()
            if normalized and normalized not in seen:
                seen.add(normalized)
                unique_blocks.append(block.strip())

        text = "\n\n".join(unique_blocks)
        
        if not text.strip():
            raise Exception("No text extracted from image")
        
        # Step 2: LLM extraction
        result = parse_text_with_groq(text, api_key)

        # Step 3: Date recovery from OCR if LLM misses date.
        if not result.get("date"):
            recovered_date = _extract_date_from_text(text)
            if recovered_date:
                result["date"] = recovered_date

        return result
    except ImportError:
        raise Exception("Install: pip install pytesseract Pillow")
    except pytesseract.TesseractNotFoundError:
        raise Exception("Tesseract not installed. Install: brew install tesseract (macOS) or sudo apt install tesseract-ocr (Linux)")
    except Exception as e:
        raise Exception(f"Image parsing error: {str(e)}")


def parse_pdf_file(file_path: str, api_key: str) -> dict:
    """Parse PDF file - Extract text + LLM (~$0.003)."""
    try:
        import pdfplumber
        
        # Step 1: Extract text (free)
        text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text += page.extract_text() or ""
        
        if not text.strip():
            raise Exception("No text extracted from PDF")
        
        # Step 2: LLM extraction
        return parse_text_with_groq(text, api_key)
    except ImportError:
        raise Exception("Install: pip install pdfplumber")
    except Exception as e:
        raise Exception(f"PDF parsing error: {str(e)}")


def parse_document(file_path: str, file_content: bytes, api_key: str = None) -> tuple:
    """
    Universal document parser.
    Returns: (result_dict, used_llm: bool, file_type: str)
    """
    file_type = detect_file_type(file_path)
    used_llm = False

    def decode_bytes_to_text(data: bytes) -> str:
        """Decode bytes with common encodings used in office exports."""
        for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="ignore")
    
    try:
        if file_type == 'json':
            result = parse_json_file(decode_bytes_to_text(file_content))
            
        elif file_type == 'csv':
            result = parse_csv_file(file_path)
            if result is None:
                # Fallback to LLM
                df = pd.read_csv(file_path)
                result = parse_text_file(df.to_string(), api_key)
                used_llm = True
            
        elif file_type == 'excel':
            result = parse_excel_file(file_path)
            if result is None:
                # Fallback to LLM
                df = pd.read_excel(file_path)
                result = parse_text_file(df.to_string(), api_key)
                used_llm = True
        
        elif file_type == 'text':
            result = parse_text_file(decode_bytes_to_text(file_content), api_key)
            used_llm = True
        
        elif file_type == 'rtf':
            result = parse_rtf_file(decode_bytes_to_text(file_content), api_key)
            used_llm = True
        
        elif file_type == 'image':
            try:
                result = parse_image_file(file_path, api_key)
                used_llm = True
            except Exception as e:
                if "Tesseract" in str(e):
                    raise Exception("Image OCR requires Tesseract. Install: brew install tesseract (macOS) or sudo apt install tesseract-ocr (Linux). Or upload as PDF/TXT instead.")
                raise
        
        elif file_type == 'pdf':
            result = parse_pdf_file(file_path, api_key)
            used_llm = True
        
        else:
            raise Exception(f"Unsupported file type: {file_type}")
        
        return result, used_llm, file_type
        
    except Exception as e:
        raise Exception(f"Parsing failed for {file_type}: {str(e)}")


if __name__ == "__main__":
    # Test
    print("Universal Document Parser - Ready")
    print("Supported formats: JSON, CSV, Excel, TXT, RTF, Images, PDF")
