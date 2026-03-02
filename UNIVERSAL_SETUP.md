# Universal IOM Document Converter - Setup Guide

## 🎯 What's New

Now supports **7 file formats** with cost-optimized processing:

| Format | LLM Used? | Cost | Processing |
|--------|-----------|------|------------|
| **JSON** | ❌ No | $0 | Direct parsing |
| **CSV** | ❌ No* | $0 | Pandas (if structured) |
| **Excel** | ❌ No* | $0 | Pandas (if structured) |
| **TXT** | ✅ Yes | ~$0.003 | Groq LLM |
| **RTF** | ✅ Yes | ~$0.003 | striprtf + Groq |
| **Images** | ✅ Yes | ~$0.003 | OCR + Groq |
| **PDF** | ✅ Yes | ~$0.003 | pdfplumber + Groq |

**\*Falls back to LLM if unstructured**

---

## 🚀 Installation

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Install Tesseract (for images)

**macOS:**
```bash
brew install tesseract
```

**Ubuntu/Debian:**
```bash
sudo apt-get install tesseract-ocr
```

**Windows:**
Download from: https://github.com/UB-Mannheim/tesseract/wiki

### 3. Set API Key
Already configured in `.env` file

---

## 🎮 Usage

```bash
streamlit run app_final.py
```

Upload any supported file format and get JSON output!

---

## 📊 Cost Savings

**Example: 1000 documents**

| Mix | Old Cost (all LLM) | New Cost (optimized) | Savings |
|-----|-------------------|---------------------|---------|
| 30% JSON/Excel | $3.00 | **$2.10** | 30% |
| 50% JSON/Excel | $3.00 | **$1.50** | 50% |
| 70% JSON/Excel | $3.00 | **$0.90** | 70% |

---

## 🔧 How It Works

### JSON Files
```python
# No LLM - just parse
data = json.loads(content)  # $0
```

### Excel/CSV (Structured)
```python
# No LLM - pandas
df = pd.read_excel(file)
json_data = convert_table_to_json(df)  # $0
```

### Excel/CSV (Unstructured)
```python
# Fallback to LLM
df = pd.read_excel(file)
json_data = llm_parse(df.to_string())  # $0.003
```

### Images
```python
# OCR (free) + LLM
text = pytesseract.image_to_string(image)  # $0
json_data = llm_parse(text)  # $0.003
```

### PDF
```python
# Extract text (free) + LLM
text = pdfplumber.extract_text(pdf)  # $0
json_data = llm_parse(text)  # $0.003
```

---

## 🧪 Testing

Test with different formats:

```bash
# JSON (no LLM)
Upload: sample.json

# Excel (no LLM if structured)
Upload: sample.xlsx

# Image (OCR + LLM)
Upload: sample.png

# PDF (extract + LLM)
Upload: sample.pdf
```

---

## 📝 Supported Formats

✅ **RTF** - Original format (striprtf + LLM)
✅ **TXT** - Plain text (LLM)
✅ **JSON** - Direct parsing (no LLM)
✅ **Excel** (.xlsx, .xls) - Pandas or LLM
✅ **CSV** - Pandas or LLM
✅ **Images** (.png, .jpg) - OCR + LLM
✅ **PDF** - Text extraction + LLM

---

## 💡 Tips

1. **Use JSON/Excel for structured data** - No LLM cost
2. **Preprocess images** - Better OCR = better results
3. **Structure your Excel** - Add headers to avoid LLM
4. **Monitor costs** - App shows if LLM was used

---

## 🐛 Troubleshooting

### "Tesseract not found"
```bash
# Install tesseract-ocr
brew install tesseract  # macOS
sudo apt install tesseract-ocr  # Linux
```

### "Module not found: pdfplumber"
```bash
pip install pdfplumber
```

### "Excel file not recognized"
```bash
pip install openpyxl
```

---

## 🎉 Ready!

Your universal IOM converter is ready to process any document format with optimized costs!
