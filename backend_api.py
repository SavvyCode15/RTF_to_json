"""FastAPI backend for Universal IOM parser."""
import os
import tempfile
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from groq_parser import validate_extraction
from service_mapper import (
    extract_discount_rules,
    extract_discount_rules_from_result,
    get_service_name,
    map_services_to_ids,
)
from universal_parser import parse_document


load_dotenv()

app = FastAPI(title="Universal IOM Parser API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _process_file(file_name: str, file_bytes: bytes, api_key: Optional[str]) -> dict:
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_name)[1]) as tmp_file:
            tmp_file.write(file_bytes)
            tmp_path = tmp_file.name

        result, used_llm, file_type = parse_document(tmp_path, file_bytes, api_key=api_key)
        stats = validate_extraction(result)

        services = result.get("services_offered") if isinstance(result, dict) else None
        if services:
            service_ids_mapped = map_services_to_ids(services)
            rules = extract_discount_rules(services)
        else:
            service_ids_mapped = {}
            rules = []

        if not rules:
            rules = extract_discount_rules_from_result(result)

        for rule in rules:
            service_ids = rule.get("service_ids", [])
            rule["mapped_service_names"] = [get_service_name(sid) for sid in service_ids]

        result["service_ids_mapped"] = service_ids_mapped
        result["rules"] = rules

        return {
            "status": "success",
            "file_name": file_name,
            "file_type": file_type,
            "used_llm": used_llm,
            "stats": stats,
            "result": result,
        }
    except Exception as exc:
        return {
            "status": "error",
            "file_name": file_name,
            "error": str(exc),
        }
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/parse-single")
async def parse_single(file: UploadFile = File(...), api_key: Optional[str] = Form(None)) -> dict:
    effective_key = api_key or os.getenv("GROQ_API_KEY")
    file_bytes = await file.read()
    return _process_file(file.filename, file_bytes, effective_key)


@app.post("/api/parse-bulk")
async def parse_bulk(files: List[UploadFile] = File(...), api_key: Optional[str] = Form(None)) -> dict:
    effective_key = api_key or os.getenv("GROQ_API_KEY")
    results = []
    bulk_rules = []

    for upload in files:
        file_bytes = await upload.read()
        output = _process_file(upload.filename, file_bytes, effective_key)
        results.append(output)

        if output.get("status") == "success":
            company_name = output["result"].get("company_details", {}).get("name", "N/A")
            for rule in output["result"].get("rules", []):
                ids = rule.get("service_ids", [])
                ids_text = ", ".join(str(x) for x in ids) if ids else "N/A"
                bulk_rules.append(
                    {
                        "file_name": output["file_name"],
                        "company_name": company_name,
                        "service_name_in_document": rule.get("service_name", ""),
                        "mapped_service_ids_from_table": ids,
                        "mapped_service_names_from_table": rule.get("mapped_service_names", []),
                        "discount_percent_in_document": rule.get("discount_percent", ""),
                        "category": rule.get("category", ""),
                        "source_text": rule.get("source_text", ""),
                        "summary": f"{rule.get('discount_percent', 'N/A')}% discount on {rule.get('service_name', 'service')} ({ids_text}) for {company_name}",
                    }
                )

    success_count = sum(1 for item in results if item.get("status") == "success")
    return {
        "status": "success",
        "total_files": len(results),
        "success_count": success_count,
        "failed_count": len(results) - success_count,
        "results": results,
        "bulk_rules_table": bulk_rules,
    }
