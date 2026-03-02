"""Universal IOM Document Converter."""
import streamlit as st
import json
import os
import tempfile
from dotenv import load_dotenv
from universal_parser import parse_document
from service_mapper import map_services_to_ids, get_service_name, extract_discount_rules
from groq_parser import validate_extraction

# Load environment variables
load_dotenv()

st.set_page_config(page_title="RTF to JSON Converter", layout="wide")

st.title("📄 Universal IOM Document Converter")
st.markdown("**Supports: RTF, TXT, JSON, Excel, CSV, Images, PDF**")

# Get API key from .env or sidebar
groq_api_key = os.getenv("GROQ_API_KEY", "")

with st.sidebar:
    st.header("🔑 Configuration")
    if groq_api_key:
        st.success("✅ API key loaded from .env")
    else:
        groq_api_key = st.text_input(
            "Groq API Key",
            type="password",
            help="Get free key at https://console.groq.com"
        )
    st.info("🆓 Free: 30 req/min, 6000 req/day")

SUPPORTED_TYPES = ["rtf", "txt", "json", "xlsx", "xls", "csv", "pdf", "png", "jpg", "jpeg", "bmp", "tif", "tiff"]


def process_uploaded_file(file_name: str, file_bytes: bytes, api_key: str):
    """Process one uploaded file through parser + validation + service mapping."""
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_name)[1]) as tmp_file:
            tmp_file.write(file_bytes)
            tmp_path = tmp_file.name

        result, used_llm, file_type = parse_document(tmp_path, file_bytes, api_key or None)
        stats = validate_extraction(result)

        services = result.get("services_offered") if isinstance(result, dict) else None
        if services:
            result["service_ids_mapped"] = map_services_to_ids(services)
            result["rules"] = extract_discount_rules(services)
        else:
            result["service_ids_mapped"] = {}
            result["rules"] = []

        return result, used_llm, file_type, stats
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

def format_rules_for_display(rules: list):
    """Rename internal rule keys to user-friendly table columns."""
    formatted = []
    for rule in rules or []:
        if not isinstance(rule, dict):
            continue
        service_ids = rule.get("service_ids", [])
        formatted.append(
            {
                "Service Name in Document": rule.get("service_name", ""),
                "Mapped Service IDs (Master Table)": ", ".join(str(x) for x in service_ids) if service_ids else "N/A",
                "Mapped Service Names (Master Table)": ", ".join(get_service_name(sid) for sid in service_ids) if service_ids else "N/A",
                "Discount % in Document": rule.get("discount_percent", ""),
                "Category": rule.get("category", ""),
                "Source Text": rule.get("source_text", ""),
            }
        )
    return formatted


mode = st.radio(
    "Select processing mode",
    ["Single Upload", "Bulk Upload"],
    horizontal=True
)


if mode == "Single Upload":
    uploaded_file = st.file_uploader("Upload IOM Document", type=SUPPORTED_TYPES)

    if uploaded_file:
        try:
            with st.spinner(f"Processing {uploaded_file.name}..."):
                result, used_llm, file_type, stats = process_uploaded_file(
                    uploaded_file.name, uploaded_file.getvalue(), groq_api_key
                )

            col1, col2 = st.columns([2, 1])

            with col1:
                st.subheader("📋 Extracted JSON")
                st.json(result)

            with col2:
                st.subheader("📊 Statistics")
                st.metric("File Type", file_type.upper())
                st.metric("LLM Used", "✅ Yes" if used_llm else "❌ No")
                st.metric("Cost", "~$0.003" if used_llm else "$0")
                st.metric("Data Completeness", stats["extraction_rate"])
                st.metric("Company", result.get("company_details", {}).get("name", "N/A"))
                st.metric("Date", result.get("date", "N/A"))

                fields = f"{stats['filled_fields']}/{stats['total_fields']}"
                st.metric("Fields with Data", fields)

                if stats["missing_critical"]:
                    st.warning(f"⚠️ Missing: {', '.join(stats['missing_critical'])}")
                else:
                    st.success("✓ All critical fields extracted")

                if result.get("service_ids_mapped"):
                    st.subheader("🏥 Service IDs")
                    for category, ids in result["service_ids_mapped"].items():
                        if ids:
                            with st.expander(f"{category.replace('_', ' ').title()}"):
                                for sid in ids:
                                    st.write(f"• **{sid}**: {get_service_name(sid)}")

                st.subheader("📐 Rules")
                if result.get("rules"):
                    st.dataframe(format_rules_for_display(result["rules"]), use_container_width=True)
                else:
                    st.info("No percentage-based rules detected.")

            st.download_button(
                "📥 Download JSON",
                json.dumps(result, indent=2, ensure_ascii=False).encode("utf-8"),
                f"{result.get('company_details', {}).get('name', 'document').replace(' ', '_').replace('.', '')}.json",
                "application/json",
                use_container_width=True
            )

            with st.expander("🔍 Debug View"):
                st.write(f"**File Type:** {file_type}")
                st.write(f"**LLM Used:** {used_llm}")
                st.write(f"**Processing Cost:** {'~$0.003' if used_llm else '$0 (no LLM)'}")

        except Exception as e:
            st.error(f"❌ Error: {e}")
            st.exception(e)
    else:
        st.info("👆 Upload a supported document to extract data")

else:
    uploaded_files = st.file_uploader(
        "Upload multiple IOM documents",
        type=SUPPORTED_TYPES,
        accept_multiple_files=True
    )

    if uploaded_files:
        bulk_results = []
        bulk_rules_table = []
        total_files = len(uploaded_files)
        llm_count = 0

        progress = st.progress(0, text="Starting bulk processing...")

        for idx, file in enumerate(uploaded_files, start=1):
            progress.progress((idx - 1) / total_files, text=f"Processing {file.name} ({idx}/{total_files})")
            try:
                result, used_llm, file_type, stats = process_uploaded_file(
                    file.name, file.getvalue(), groq_api_key
                )
                if used_llm:
                    llm_count += 1

                company_name = (
                    result.get("company_details", {}).get("name", "N/A")
                    if isinstance(result, dict)
                    else "N/A"
                )
                for rule in result.get("rules", []):
                    service_name = rule.get("service_name", "service") if isinstance(rule, dict) else "service"
                    discount_percent = rule.get("discount_percent", "N/A") if isinstance(rule, dict) else "N/A"
                    service_ids = rule.get("service_ids", []) if isinstance(rule, dict) else []
                    ids_text = ", ".join(str(x) for x in service_ids) if service_ids else "N/A"
                    mapped_service_names = ", ".join(get_service_name(sid) for sid in service_ids) if service_ids else "N/A"

                    row = {
                        "file_name": file.name,
                        "company_name": company_name,
                        "service_name_in_document": service_name,
                        "mapped_service_ids_from_table": ids_text,
                        "mapped_service_names_from_table": mapped_service_names,
                        "discount_percent_in_document": discount_percent,
                        "summary": f"{discount_percent}% discount on {service_name} ({ids_text}) for {company_name}",
                    }
                    if isinstance(rule, dict):
                        row.update(rule)
                    bulk_rules_table.append(row)

                bulk_results.append({
                    "file_name": file.name,
                    "status": "success",
                    "file_type": file_type,
                    "used_llm": used_llm,
                    "stats": stats,
                    "result": result
                })
            except Exception as e:
                bulk_results.append({
                    "file_name": file.name,
                    "status": "error",
                    "error": str(e)
                })

        progress.progress(1.0, text="Bulk processing complete")

        success_count = sum(1 for item in bulk_results if item["status"] == "success")
        error_count = total_files - success_count

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Files", total_files)
        c2.metric("Successful", success_count)
        c3.metric("Failed", error_count)
        c4.metric("LLM Used", llm_count)

        st.subheader("📐 Bulk Rules Table")
        if bulk_rules_table:
            display_columns = [
                "file_name",
                "company_name",
                "service_name_in_document",
                "mapped_service_ids_from_table",
                "mapped_service_names_from_table",
                "discount_percent_in_document",
                "summary",
                "category",
                "source_text",
            ]
            raw_rows = [{k: row.get(k, "") for k in display_columns} for row in bulk_rules_table]
            renamed_rows = []
            for row in raw_rows:
                renamed_rows.append(
                    {
                        "File Name": row.get("file_name", ""),
                        "Company Name": row.get("company_name", ""),
                        "Service Name in Document": row.get("service_name_in_document", ""),
                        "Mapped Service IDs (Master Table)": row.get("mapped_service_ids_from_table", ""),
                        "Mapped Service Names (Master Table)": row.get("mapped_service_names_from_table", ""),
                        "Discount % in Document": row.get("discount_percent_in_document", ""),
                        "Summary": row.get("summary", ""),
                        "Category": row.get("category", ""),
                        "Source Text": row.get("source_text", ""),
                    }
                )
            st.dataframe(renamed_rows, use_container_width=True)
        else:
            st.info("No percentage-based rules detected in uploaded files.")

        st.subheader("📄 File-wise Results")
        for item in bulk_results:
            if item["status"] == "success":
                with st.expander(f"✅ {item['file_name']} ({item['file_type'].upper()})"):
                    st.write(f"**LLM Used:** {item['used_llm']}")
                    st.write(f"**Data Completeness:** {item['stats']['extraction_rate']}")
                    st.write(f"**Rules Detected:** {len(item['result'].get('rules', []))}")
                    st.json(item["result"])
            else:
                with st.expander(f"❌ {item['file_name']}"):
                    st.error(item["error"])

        st.download_button(
            "📥 Download Bulk Results JSON",
            json.dumps(bulk_results, indent=2, ensure_ascii=False).encode("utf-8"),
            "bulk_extraction_results.json",
            "application/json",
            use_container_width=True
        )
    else:
        st.info("👆 Upload one or more supported documents for bulk extraction")
