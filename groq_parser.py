"""LLM-based parser using Groq (Free Tier: 30 req/min, 6000 req/day)."""
import json
import re
import html
from striprtf.striprtf import rtf_to_text
from groq import Groq


def _extract_json_from_response(raw_text: str) -> dict:
    """Clean markdown wrappers and parse JSON returned by the model."""
    json_text = raw_text.strip()

    # Remove markdown code blocks
    json_text = re.sub(r"^```json\s*", "", json_text)
    json_text = re.sub(r"^```\s*", "", json_text)
    json_text = re.sub(r"\s*```$", "", json_text)

    # Decode HTML entities (&quot; -> ")
    json_text = html.unescape(json_text)

    try:
        return json.loads(json_text)
    except json.JSONDecodeError as e:
        raise Exception(f"Invalid JSON from LLM: {str(e)}\n\nResponse: {json_text[:500]}")


def parse_text_with_groq(text_content: str, api_key: str) -> dict:
    """Parse plain text into structured IOM JSON using Groq."""
    if not api_key:
        raise Exception("Groq API key is required for LLM parsing.")

    plain_text = (text_content or "").strip()
    if not plain_text:
        raise Exception("Input text is empty after preprocessing.")

    client = Groq(api_key=api_key)

    prompt = f"""Extract ALL data from this IOM document into JSON format. Include EVERY field and nested structure.

Required structure:
{{
  "document_type": "...",
  "date": "...",
  "from": "...",
  "account_manager": "...",
  "subject": "...",
  "services_available_in": "...",
  "company_details": {{
    "name": "...",
    "contact_person": "...",
    "address": "...",
    "phone": "...",
    "email": "...",
    "number_of_employees": "...",
    "tpa_name": "...",
    "pan_no": "...",
    "tin_no": "...",
    "tan_no": "..."
  }},
  "services_offered": {{
    "hospitalization": "...",
    "opd": [...],
    "dental": "...",
    "eye": "...",
    "php": "...",
    "home_care_services": [...],
    "other_services": [...]
  }},
  "agreement_terms": {{
    "validity": "...",
    "tariff_applicable": "...",
    "documents_required": "...",
    "credit_facility_employees": "...",
    "credit_facility_dependents": "...",
    "reports": "...",
    "services_availed_by": "...",
    "channel_partner": "..."
  }},
  "packages": [...],
  "investigations": [...],
  "prepared_by": "...",
  "approved_by": "..."
}}

Document:
{plain_text[:8000]}

Return ONLY valid JSON, no explanation."""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=4000
        )
    except Exception as e:
        raise Exception(f"Groq API error: {str(e)}")

    return _extract_json_from_response(response.choices[0].message.content)


def parse_rtf_with_groq(rtf_content: str, api_key: str) -> dict:
    """Parse RTF into structured IOM JSON using Groq."""
    plain_text = rtf_to_text(rtf_content)
    return parse_text_with_groq(plain_text, api_key)


def validate_extraction(result: dict) -> dict:
    """Validate extraction completeness."""
    critical_fields = ["date", "company_details", "services_offered"]
    total_fields = 0
    filled_fields = 0
    missing_critical = []
    
    def count_fields(obj):
        nonlocal total_fields, filled_fields
        if isinstance(obj, dict):
            for k, v in obj.items():
                total_fields += 1
                if v and v != "N/A" and v != "" and v != [] and v != {}:
                    filled_fields += 1
                if isinstance(v, (dict, list)):
                    count_fields(v)
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, (dict, list)):
                    count_fields(item)
    
    count_fields(result)
    
    for field in critical_fields:
        if field not in result or not result[field]:
            missing_critical.append(field)
    
    data_completeness = f"{(filled_fields/total_fields*100):.0f}%" if total_fields > 0 else "0%"
    
    return {
        "extraction_rate": data_completeness,
        "filled_fields": filled_fields,
        "total_fields": total_fields,
        "missing_critical": missing_critical
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python groq_parser.py <rtf_file> <groq_api_key>")
        sys.exit(1)
    
    with open(sys.argv[1], 'r') as f:
        rtf_content = f.read()
    
    result = parse_rtf_with_groq(rtf_content, sys.argv[2])
    stats = validate_extraction(result)
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"\n📊 Extraction: {stats['extraction_rate']} ({stats['filled_fields']}/{stats['total_fields']} fields)")
