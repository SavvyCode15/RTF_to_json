import streamlit as st
import pandas as pd
import re
import json
from striprtf.striprtf import rtf_to_text


st.set_page_config(page_title="IOM RTF Extractor", layout="wide")
st.sidebar.markdown("## IOM Corporate Extractor")
st.sidebar.markdown("Upload an **RTF** file to extract structured JSON data.")
uploaded_file = st.file_uploader("Upload IOM RTF File", type=["rtf"])
def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\\s+", " ", text)
    return text.strip(" |:")

def parse_iom_structured(text: str):
    """
    Production‑grade parser that converts IOM RTF text
    into the EXACT structured JSON format you requested.
    Includes FIX for missing investigations + offered amount.
    """

    text = text.replace("|", " ")
    lines = [re.sub(r"\\s+", " ", l.strip()) for l in text.splitlines() if l.strip()]

    result = {
        "document": None,
        "date": None,
        "from": None,
        "account_manager": None,
        "subject": None,
        "services_available_in": [],
        "company_details": {
            "name": None,
            "contact_person": None,
            "address": None,
            "phone": None,
            "email": None,
            "tpa_name": None,
            "number_of_employees": None,
        },
        "services_offered": {
            "hospitalization": None,
            "opd": [],
            "dental": None,
            "eye": None,
            "php": None,
        },
        "agreement": {
            "validity": None,
            "documents_required": None,
            "credit_facility_employees": None,
            "credit_facility_dependents": None,
            "report_delivery": None,
            "services_availed_by": None,
            "channel_partner": None,
        },
        "prepared_by": None,
        "approved_by": None,
        "advance_cancer_screening_package": {
            "investigations": [],
            "offered_amount": {},
        },
    }

    for line in lines:
        if "Inter Office Correspondence" in line:
            result["document"] = line.strip()

        if line.startswith("Date"):
            result["date"] = clean_text(line.replace("Date", ""))

        if line.startswith("From"):
            result["from"] = clean_text(line.replace("From", ""))

        if line.startswith("Account Manager"):
            result["account_manager"] = clean_text(line.replace("Account Manager", ""))

        if line.startswith("Subject"):
            result["subject"] = clean_text(line.replace("Subject", ""))

        if line.startswith("Services Available In"):
            locations = line.split(":", 1)[-1]
            result["services_available_in"] = [
                l.strip() for l in locations.split(",") if l.strip()
            ]

    address_parts = []
    capture_address = False

    for line in lines:
        if line.startswith("Company Name"):
            result["company_details"]["name"] = clean_text(line.replace("Company Name", ""))

        elif line.startswith("Contact Person"):
            result["company_details"]["contact_person"] = clean_text(line.replace("Contact Person-", ""))

        elif line.startswith("Add"):
            capture_address = True
            address_parts.append(clean_text(line.replace("Add", "")))

        elif capture_address and not line.startswith("Tel"):
            address_parts.append(clean_text(line))

        elif line.startswith("Tel"):
            capture_address = False
            result["company_details"]["phone"] = re.sub(r"[^0-9]", "", line)

        elif line.startswith("Email"):
            result["company_details"]["email"] = clean_text(line.replace("Email", ""))

        elif line.startswith("TPA Name"):
            val = clean_text(line.replace("TPA Name", ""))
            result["company_details"]["tpa_name"] = val or None

        elif line.startswith("Nos of Employees"):
            result["company_details"]["number_of_employees"] = clean_text(line.replace("Nos of Employees", ""))

    if address_parts:
        result["company_details"]["address"] = ", ".join(address_parts)

    for i, line in enumerate(lines):
        if line.startswith("Services Offered"):
            hospitalization = []
            j = i
            while j < len(lines) and not lines[j].startswith("OPD Service"):
                hospitalization.append(lines[j])
                j += 1

            text_block = " ".join(hospitalization)
            result["services_offered"]["hospitalization"] = clean_text(
                text_block.replace("Services Offered", "")
            )

        if line.startswith("OPD Service") and i + 2 < len(lines):
            result["services_offered"]["opd"] = [clean_text(lines[i + 1]), clean_text(lines[i + 2])]

        if line.startswith("Dental Service") and i + 1 < len(lines):
            result["services_offered"]["dental"] = clean_text(lines[i + 1])

        if line.startswith("Eye Service") and i + 1 < len(lines):
            result["services_offered"]["eye"] = clean_text(lines[i + 1])

        if line.startswith("PHP Services") and i + 1 < len(lines):
            result["services_offered"]["php"] = clean_text(lines[i + 1])

    for line in lines:
        if line.startswith("Validity"):
            result["agreement"]["validity"] = clean_text(line.replace("Validity", ""))

        elif line.startswith("Documents Required"):
            result["agreement"]["documents_required"] = clean_text(
                line.split("Verification", 1)[-1]
            )

        elif line.startswith("Credit Facility - Employees"):
            result["agreement"]["credit_facility_employees"] = clean_text(
                line.split("Employees", 1)[-1]
            )

        elif line.startswith("Credit Facility - Dependents"):
            result["agreement"]["credit_facility_dependents"] = clean_text(
                line.split("Dependents", 1)[-1]
            )

        elif line.startswith("Report Delivery"):
            result["agreement"]["report_delivery"] = clean_text(line.replace("Report Delivery", ""))

        elif line.startswith("Services can be Availed By"):
            result["agreement"]["services_availed_by"] = clean_text(
                line.replace("Services can be Availed By", "")
            )

        elif line.startswith("Channel Partner"):
            result["agreement"]["channel_partner"] = clean_text(line.replace("Channel Partner", ""))

    for i, line in enumerate(lines):
        if line.startswith("Prepared By") and i + 1 < len(lines):
            result["prepared_by"] = clean_text(lines[i + 1])

        if line.startswith("Approved By") and i + 1 < len(lines):
            result["approved_by"] = clean_text(lines[i + 1])

    block_match = re.search(
        r"Investigation.*?Male.*?Female(.*?)(Offered Amount|$)",
        text,
        re.IGNORECASE | re.DOTALL,
    )

    if block_match:
        block = block_match.group(1)
        inv_lines = [l.strip() for l in block.splitlines() if l.strip()]

        for line in inv_lines:
            # Stop if offered amount line reached
            if "Offered Amount" in line:
                break

            # Match Yes/No OR tick marks
            m = re.match(r"(.+?)\s+(Yes|No|✔|✓)\s+(Yes|No|✔|✓)$", line, re.IGNORECASE)
            if not m:
                continue

            name, male_flag, female_flag = m.groups()

            result["advance_cancer_screening_package"]["investigations"].append(
                {
                    "name": clean_text(name),
                    "male": male_flag.lower() in ["yes", "✔", "✓"],
                    "female": female_flag.lower() in ["yes", "✔", "✓"],
                }
            )

    offered_match = re.search(r"Offered Amount(.*)", text, re.IGNORECASE | re.DOTALL)

    if offered_match:
        nums = re.findall(r"\d+", offered_match.group(1))
        if len(nums) >= 2:
            result["advance_cancer_screening_package"]["offered_amount"] = {
                "male": int(nums[0]),
                "female": int(nums[1]),
            }

    return result

if uploaded_file:
    try:
        rtf_content = uploaded_file.read().decode("utf-8", errors="ignore")
        plain_text = rtf_to_text(rtf_content)

        parsed_json = parse_iom_structured(plain_text)

        st.subheader("Extracted JSON")
        st.json(parsed_json)

        st.download_button(
            "Download JSON",
            json.dumps(parsed_json, indent=2).encode("utf-8"),
            "iom_extracted.json",
            "application/json",
        )

    except Exception as e:
        st.error(f"Error reading RTF file: {e}")
