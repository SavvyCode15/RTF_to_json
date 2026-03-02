"""Service ID Mapper - Maps extracted services to service IDs."""
import re

# Service ID mapping table
SERVICE_TABLE = {
    6: "Pharmacy",
    10: "Physiotherapy",
    17: "Surgeons Fee",
    52: "ENT",
    99: "Ambulance Charges",
    100: "Dialysis Consumables",
    54: "Vaccine",
    8: "Bedside Procedures",
    39: "Ortho-Procedures",
    58: "Equipment Charges",
    15: "Consultations",
    104: "Medical Supervision Fee",
    41: "Laboratory Services",
    29: "Miscellaneous / Surgery",
    78: "Paediatric procedures",
    94: "Radiotherapy",
    61: "Opthal Procedure",
    55: "Package component",
    91: "Surgery Package",
    51: "Ambulance/Medical Record Charge",
    13: "Consumables",
    97: "Medical Supervision Charges",
    84: "Oncology",
    93: "In Vitro Fertilisation IVF",
    16: "Cath Procedures",
    66: "Maternity",
    12: "Surgery",
    1: "Room Rent",
    38: "Neuro Procedures",
    43: "Cardiology Services",
    72: "Blood Bank Charges",
    60: "Anaesthesia Procedure",
    80: "Psychology",
    64: "Pulmonology",
    27: "Other Procedures",
    71: "Dialysis",
    42: "Radiology Services",
    49: "Dental",
    83: "Dermatology",
    2: "Room Rent - Dual Occupancy",
    102: "Interventional Radiology",
    73: "OT Procedures",
    74: "Nuclear Medicine",
    48: "Endoscopy",
    53: "Podiatry",
    103: "Med Consumable",
    75: "CD Charges"
}

# Keyword mapping for better matching
KEYWORD_MAP = {
    "consultation": 15,
    "consultations": 15,
    "consult": 15,
    "doctor": 15,
    "physician": 15,
    "room rent": 1,
    "room": 1,
    "bed": 1,
    "accommodation": 1,
    "laboratory": 41,
    "lab": 41,
    "pathology": 41,
    "diagnostic": 41,
    "diagnostics": 41,
    "investigation": 41,
    "investigations": 41,
    "radiology": 42,
    "x-ray": 42,
    "xray": 42,
    "scan": 42,
    "imaging": 42,
    "mri": 42,
    "ct": 42,
    "ultrasound": 42,
    "usg": 42,
    "surgery": 12,
    "surgical": 12,
    "operation": 12,
    "procedure": 27,
    "dental": 49,
    "teeth": 49,
    "orthodontic": 49,
    "eye": 61,
    "ophthal": 61,
    "vision": 61,
    "pharmacy": 6,
    "medicine": 6,
    "drug": 6,
    "medication": 6,
    "physiotherapy": 10,
    "physio": 10,
    "rehabilitation": 10,
    "dialysis": 71,
    "ambulance": 99,
    "emergency": 99,
    "maternity": 66,
    "delivery": 66,
    "obstetric": 66,
    "ent": 52,
    "cardiology": 43,
    "cardiac": 43,
    "heart": 43,
    "oncology": 84,
    "cancer": 84,
    "chemotherapy": 84,
    "radiotherapy": 94,
    "radiation": 94,
    "anaesthesia": 60,
    "anesthesia": 60,
    "endoscopy": 48,
    "consumable": 13,
    "equipment": 58
}


def match_service_ids(text: str) -> list:
    """Match text to service IDs using keywords."""
    if not text:
        return []
    
    text_lower = text.lower()
    matched_ids = set()
    
    # Check keyword matches using word boundaries to prevent false positives.
    for keyword, service_id in KEYWORD_MAP.items():
        pattern = r"(?<!\w)" + re.escape(keyword.lower()) + r"(?!\w)"
        if re.search(pattern, text_lower):
            matched_ids.add(service_id)
    
    return sorted(list(matched_ids))


def map_services_to_ids(services_offered: dict) -> dict:
    """
    Map services_offered JSON to service IDs.

    Supports both:
    - Schema style: {"hospitalization": "...", "opd": [...]}
    - Table style: {"Consultations": "20%", "Room Rent": "10%"}
    """
    if not isinstance(services_offered, dict):
        return {}

    result = {}

    for category, value in services_offered.items():
        matched_ids = set()

        # Match by category name (important for table-style keys like "Consultations")
        matched_ids.update(match_service_ids(str(category)))

        if isinstance(value, str):
            matched_ids.update(match_service_ids(value))

        elif isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    matched_ids.update(match_service_ids(item))
                elif isinstance(item, dict):
                    for sub_key, sub_value in item.items():
                        matched_ids.update(match_service_ids(str(sub_key)))
                        if isinstance(sub_value, str):
                            matched_ids.update(match_service_ids(sub_value))

        elif isinstance(value, dict):
            for sub_key, sub_value in value.items():
                matched_ids.update(match_service_ids(str(sub_key)))
                if isinstance(sub_value, str):
                    matched_ids.update(match_service_ids(sub_value))

        result[str(category)] = sorted(list(matched_ids))

    return result


def extract_discount_rules(services_offered: dict) -> list:
    """
    Build discount rules from services_offered.

    Output rule shape:
    {
      "service_name": "Consultations",
      "discount_percent": 10.0,
      "service_ids": [15],
      "category": "opd",
      "source_text": "10% Discount on Consultations"
    }
    """
    if not isinstance(services_offered, dict):
        return []

    canonical_categories = {
        "hospitalization",
        "opd",
        "dental",
        "eye",
        "php",
        "home_care_services",
        "other_services",
    }
    percent_pattern = re.compile(r"(\d+(?:\.\d+)?)\s*%")
    on_phrase_pattern = re.compile(r"(?i)\bon\s+([A-Za-z][A-Za-z0-9&/,\- ]{1,80})")

    def parse_line(category: str, line_text: str) -> list:
        rules = []
        if not line_text:
            return rules

        percents = [float(x) for x in percent_pattern.findall(line_text)]
        if not percents:
            return rules

        phrase_match = on_phrase_pattern.search(line_text)
        if phrase_match:
            raw_phrase = phrase_match.group(1).strip()
            service_name = re.split(r"(?i)\b(?:for|at|with|including|inclusive)\b", raw_phrase)[0]
            service_name = service_name.split(",")[0]
            service_name = service_name.split(" and ")[0]
            service_name = service_name.strip(" ,.-")
        else:
            service_name = category

        ids = match_service_ids(service_name) or match_service_ids(f"{service_name} {line_text}".strip())

        for pct in percents:
            rules.append(
                {
                    "service_name": service_name,
                    "discount_percent": pct,
                    "service_ids": ids,
                    "category": category,
                    "source_text": line_text,
                }
            )
        return rules

    extracted_rules = []

    for category, value in services_offered.items():
        category_text = str(category)

        # Table-style rows: {"Consultations": "20%"}
        if category_text.lower() not in canonical_categories and isinstance(value, str):
            line = f"{value} on {category_text}" if "%" in value else value
            extracted_rules.extend(parse_line(category_text, line))
            continue

        if isinstance(value, str):
            extracted_rules.extend(parse_line(category_text, value))
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    extracted_rules.extend(parse_line(category_text, item))
                elif isinstance(item, dict):
                    for sub_key, sub_value in item.items():
                        if isinstance(sub_value, str):
                            extracted_rules.extend(parse_line(str(sub_key), sub_value))
        elif isinstance(value, dict):
            for sub_key, sub_value in value.items():
                if isinstance(sub_value, str):
                    extracted_rules.extend(parse_line(str(sub_key), sub_value))

    # De-duplicate rules by stable identity.
    deduped = []
    seen = set()
    for rule in extracted_rules:
        key = (
            rule["category"].lower(),
            rule["service_name"].lower(),
            str(rule["discount_percent"]),
            tuple(rule["service_ids"]),
        )
        if key not in seen:
            seen.add(key)
            deduped.append(rule)

    return deduped


def extract_discount_rules_from_result(result: dict) -> list:
    """
    Fallback rule extraction from the full parsed result JSON.
    Useful when services_offered is sparse or in an unexpected shape.
    """
    if not isinstance(result, dict):
        return []

    percent_pattern = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", re.IGNORECASE)
    on_phrase_pattern = re.compile(r"(?i)\bon\s+([A-Za-z][A-Za-z0-9&/,\- ]{1,80})")

    lines = []

    def walk(value):
        if isinstance(value, dict):
            for sub_val in value.values():
                walk(sub_val)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str):
            txt = value.strip()
            if txt:
                lines.append(txt)

    walk(result)

    extracted = []
    seen = set()

    for line_text in lines:
        matches = [float(x) for x in percent_pattern.findall(line_text)]
        if not matches:
            continue

        phrase_match = on_phrase_pattern.search(line_text)
        if phrase_match:
            service_name = phrase_match.group(1).strip()
            service_name = re.split(r"(?i)\b(?:for|at|with|including|inclusive)\b", service_name)[0]
            service_name = service_name.split(",")[0]
            service_name = service_name.split(" and ")[0]
            service_name = service_name.strip(" ,.-")
        else:
            service_name = "general_service"

        ids = match_service_ids(service_name) or match_service_ids(line_text)

        for pct in matches:
            key = (service_name.lower(), str(pct), tuple(ids), line_text.lower())
            if key in seen:
                continue
            seen.add(key)
            extracted.append(
                {
                    "service_name": service_name,
                    "discount_percent": pct,
                    "service_ids": ids,
                    "category": "fallback",
                    "source_text": line_text,
                }
            )

    return extracted


def get_service_name(service_id: int) -> str:
    """Get service name from ID."""
    return SERVICE_TABLE.get(service_id, "Unknown")


if __name__ == "__main__":
    # Test
    test_services = {
        "hospitalization": "10% discount on room rent, Investigation and diagnostics",
        "opd": [
            "10% Discount on Diagnostics and Investigations",
            "10% Discount on Consultations"
        ],
        "dental": "10% Discount on Dental Procedures",
        "eye": "10% Discount on Eye Procedures"
    }
    
    result = map_services_to_ids(test_services)
    print("Mapped Service IDs:")
    for category, ids in result.items():
        print(f"\n{category}:")
        for sid in ids:
            print(f"  - {sid}: {get_service_name(sid)}")
