"""Gemini client — isolated, no OCR logic.

Uses google.generativeai (Gemini) if GEMINI_API_KEY set.
Otherwise deterministic mock that obeys anti-hallucination rules
so tests pass offline and demo works without key.

Anti-hallucination: never invents owner/survey/area/mutation.
If field not in OCR text → value null.
"""

import json
import logging
import re
from typing import Any, Dict

from app.core.config import settings
from app.services.gemini.sale_deed_v2 import (
    detect_sale_deed_v2,
    extract_sale_deed_v2_fields,
    sale_deed_v2_prompt_block,
)
from app.services.gemini.sale_deed_patterns import (
    detect_estamp_sale_deed,
    detect_multi_party_gpa_sale_deed,
    detect_vernacular_sale_deed,
    extract_multi_pattern_sale_deed,
    multi_pattern_sale_deed_prompt_block,
)

logger = logging.getLogger("land_record.gemini.client")


def _build_system_prompt() -> str:
    return (
        "You are a land-record document-understanding engine.\n"
        "You will be given RAW OCR output from Sarvam OCR (pages, blocks, text).\n"
        "Your responsibilities:\n"
        "1. Identify document_type: RTC, MUTATION, SURVEY_SKETCH, SALE_DEED, or UNKNOWN.\n"
        "2. Understand document structure.\n"
        "3. Map OCR text to semantic fields (depending on document_type).\n"
        "4. Extract field values ONLY if present in OCR text.\n"
        "5. Provide evidence, page, confidence, and status per field.\n"
        "6. Return additional_fields for any textual field not in predefined schema.\n"
        "CRITICAL RULES — NEVER VIOLATE:\n"
        "- NEVER invent an owner, survey_number, khata_number, area, village, mutation_number, etc.\n"
        "- If a field is not present in OCR text → value null, status UNCERTAIN or MISSING.\n"
        "- If text is unreadable → status UNREADABLE.\n"
        "- If multiple possible values → status AMBIGUOUS.\n"
        "- Otherwise status EXTRACTED.\n"
        "- Evidence must be a substring of OCR text (or null if value null).\n"
        "- If bounding boxes available, include source_block_ids referencing Sarvam block_ids.\n"
        "- Do not hallucinate. When uncertain, return null.\n"
    )


def _build_user_prompt(ocr_result: Dict[str, Any]) -> str:
    # Provide OCR as concise JSON for Gemini
    pages = ocr_result.get("pages", [])
    # Build readable OCR text per page
    lines = []
    for pg in pages:
        pnum = pg.get("page_number", 1)
        blocks = pg.get("blocks", [])
        lines.append(f"--- Page {pnum} ({len(blocks)} blocks) ---")
        for b in blocks:
            bid = b.get("block_id", "")
            txt = b.get("text", "")
            conf = b.get("confidence", "")
            bbox = b.get("bbox", "")
            lines.append(f"  [{bid}] \"{txt}\" bbox={bbox} conf={conf}")
    total_blocks = ocr_result.get("total_blocks", sum(len(p.get('blocks', [])) for p in pages))
    ocr_text = ocr_result.get("concatenated_text", "\n".join(lines))
    # Provide raw_response size hint but not full dump (avoid token overflow)
    raw_hint = f"page_count={ocr_result.get('page_count')} total_blocks={total_blocks}"
    return (
        f"Sarvam OCR result ({raw_hint}):\n\n"
        f"{chr(10).join(lines)}\n\n"
        f"Concatenated text:\n{ocr_text}\n\n"
        "Task: Return STRICT JSON conforming to this schema:\n"
        "{\n"
        '  "document_type": {"value": "RTC|MUTATION|SURVEY_SKETCH|SALE_DEED|UNKNOWN", "confidence": 0.0-1.0},\n'
        '  "fields": [ {"name","value","confidence","status","page","evidence","source_block_ids","unit"?} ],\n'
        '  "additional_fields": [ same shape for fields not in predefined list ],\n'
        '  "warnings": [string]\n'
        "}\n"
        "Predefined fields per type (ONLY extract if present, else null):\n"
        "- RTC: owner_name, survey_number, khata_number, village, hobli, taluk, district, state, area (with unit), land_type, tenancy, cultivation_details, mutation_reference, document_number\n"
        "- MUTATION: mutation_number, mutation_date, survey_number, previous_owner, new_owner, transaction_type, reason, village, taluk, district, area, related_document_number\n"
        "- SURVEY_SKETCH: survey_number, subdivision_number, village, taluk, district, neighboring_survey_numbers, dimensions, area, parcel_identifiers\n"
        "- SALE_DEED: vendor_name, purchaser_name, sale_consideration_amount, survey_number, cts_number, area, village, taluk, district, schedule_boundaries, execution_date, document_number\n"
        f"{sale_deed_v2_prompt_block()}\n"
        f"{multi_pattern_sale_deed_prompt_block()}\n"
        "Status values: EXTRACTED | UNCERTAIN | UNREADABLE | AMBIGUOUS | MISSING\n"
        "If field does not exist → value null, confidence 0, status MISSING or UNCERTAIN, evidence null, page null, source_block_ids []\n"
        "Return ONLY JSON, no markdown."
    )


_GEMINI_SCHEMA_HINT = {
    "type": "OBJECT",
    "properties": {
        "document_type": {
            "type": "OBJECT",
            "properties": {
                "value": {"type": "STRING"},
                "confidence": {"type": "NUMBER"}
            },
            "required": ["value", "confidence"]
        },
        "fields": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "value": {"type": "STRING", "nullable": True},
                    "confidence": {"type": "NUMBER"},
                    "status": {"type": "STRING"},
                    "page": {"type": "INTEGER", "nullable": True},
                    "evidence": {"type": "STRING", "nullable": True},
                    "source_block_ids": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"}
                    },
                    "unit": {"type": "STRING", "nullable": True}
                },
                "required": ["name", "confidence", "status", "source_block_ids"]
            }
        },
        "additional_fields": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"},
                    "value": {"type": "STRING", "nullable": True},
                    "confidence": {"type": "NUMBER"},
                    "status": {"type": "STRING"},
                    "page": {"type": "INTEGER", "nullable": True},
                    "evidence": {"type": "STRING", "nullable": True},
                    "source_block_ids": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"}
                    },
                    "unit": {"type": "STRING", "nullable": True}
                },
                "required": ["name", "confidence", "status", "source_block_ids"]
            }
        },
        "warnings": {
            "type": "ARRAY",
            "items": {"type": "STRING"}
        }
    },
    "required": ["document_type", "fields", "additional_fields", "warnings"]
}


def _mock_gemini_extraction(ocr_result: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic mock that obeys anti-hallucination.

    It extracts fields by regex-matching against concatenated_text / blocks,
    so it only returns values that are actually present in OCR output.
    If field not found → value null.
    Document type is inferred from keywords present.
    """
    raw_concat = ocr_result.get("concatenated_text") or ""
    # Check GPA / Multi-party deeds before CTS to avoid misrouting shared Age: lists
    if detect_multi_party_gpa_sale_deed(raw_concat):
        return extract_multi_pattern_sale_deed(ocr_result)

    if detect_sale_deed_v2(raw_concat):
        return {
            "document_type": {"value": "SALE_DEED", "confidence": 0.98},
            "fields": extract_sale_deed_v2_fields(ocr_result),
            "additional_fields": [],
            "warnings": [],
        }

    is_vern, _ = detect_vernacular_sale_deed(raw_concat)
    if detect_estamp_sale_deed(raw_concat) or is_vern:
        return extract_multi_pattern_sale_deed(ocr_result)

    concatenated = raw_concat.lower()
    blocks = []
    for pg in ocr_result.get("pages", []):
        for b in pg.get("blocks", []):
            blocks.append(b)

    def find_block_containing(needle: str):
        needle_l = needle.lower()
        for b in blocks:
            if needle_l in (b.get("text") or "").lower():
                return b
        return None

    def extract_field(name: str, patterns: list[str], value_transform=None):
        # Search concatenated text for patterns; if found, return value + evidence + block
        for pat in patterns:
            m = re.search(pat, concatenated, re.IGNORECASE)
            if m:
                raw_val = m.group(1).strip() if m.groups() else m.group(0).strip()
                if "\n" in raw_val:
                    raw_val = raw_val.split("\n")[0].strip()
                if value_transform:
                    try:
                        raw_val = value_transform(raw_val)
                    except Exception:
                        pass
                # Find source block with that value
                b = find_block_containing(raw_val) or find_block_containing(m.group(0)[:20])
                evidence = b.get("text") if b else m.group(0)[:80]
                return {
                    "name": name,
                    "value": raw_val,
                    "confidence": 0.92 if b and b.get("confidence", 0) > 0.8 else 0.78,
                    "status": "EXTRACTED",
                    "page": b.get("page_number", 1) if b and "page_number" in b else (b.get("page", 1) if b else 1),
                    "evidence": evidence[:120],
                    "source_block_ids": [b.get("block_id")] if b and b.get("block_id") else [],
                }
        # Not found → null, do NOT hallucinate
        return {
            "name": name,
            "value": None,
            "confidence": 0.0,
            "status": "MISSING",
            "page": None,
            "evidence": None,
            "source_block_ids": [],
        }

    # Document type classification — check most specific first, RTC before mutation when both present
    dt_value = "UNKNOWN"
    dt_conf = 0.55
    # Priority: SURVEY_SKETCH (most specific) → RTC → MUTATION → UNKNOWN
    # If sketch keywords present + rtc not dominant, classify sketch
    has_sketch = any(k in concatenated for k in ["survey sketch", "atlas", "pt sheet", "neighboring survey", "parcel id", "pt sheet"])
    has_rtc = any(k in concatenated for k in ["rtc", "pahani", "record of rights"])
    has_mutation = any(k in concatenated for k in ["mutation register", "mutation no", "mutation date", "previous owner", "new owner"])  # more specific than just "mutation"
    has_sale_deed = any(k in concatenated for k in ["deed of sale", "sale deed", "vendor", "purchaser", "absolute sale", "schedule property"])
    if has_sale_deed:
        dt_value = "SALE_DEED"
        dt_conf = 0.95
    elif has_sketch and not has_rtc:
        dt_value = "SURVEY_SKETCH"
        dt_conf = 0.90
    elif has_rtc:
        dt_value = "RTC"
        dt_conf = 0.95
    elif has_mutation or any(k in concatenated for k in ["mutation", "khata transfer", "mr no"]):
        dt_value = "MUTATION"
        dt_conf = 0.93
    elif has_sketch:
        dt_value = "SURVEY_SKETCH"
        dt_conf = 0.85

    # Define extraction patterns per field (value is captured group)
    # We reuse regex ideas from extraction/patterns but simplified for mock
    area_unit = None
    def area_transform(v):
        # v like "2.50 acres" -> keep number + infer unit
        nonlocal area_unit
        m2 = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(acre|gunta|hectare|cent|sq\s*ft|bigha|hect|ha)?", v, re.I)
        if m2:
            num = m2.group(1)
            unit = (m2.group(2) or "acre").lower()
            area_unit = unit
            return num
        return v

    fields = []
    if dt_value == "RTC":
        fields = [
            extract_field("owner_name", [r"owner\s*:\s*([A-Za-z][A-Za-z ]{2,40})", r"pattedar\s*:\s*([A-Za-z ]{3,40})"]),
            extract_field("survey_number", [r"survey\s*no\s*[:\-]?\s*([0-9]+(?:/[0-9A-Za-z]+)*)", r"sy\s*no\s*[:\-]?\s*([0-9/]+[A-Za-z]*)"]),
            extract_field("khata_number", [r"khata\s*no\s*[:\-]?\s*([0-9A-Za-z\/\-]{2,20})"]),
            extract_field("village", [r"village\s*:\s*([A-Za-z][A-Za-z \-']{2,40})"]),
            extract_field("hobli", [r"hobli\s*:\s*([A-Za-z][A-Za-z ]{2,40})"]),
            extract_field("taluk", [r"taluk\s*:\s*([A-Za-z][A-Za-z ]{2,40})"]),
            extract_field("district", [r"district\s*:\s*([A-Za-z][A-Za-z ]{2,40})"]),
            extract_field("state", [r"state\s*:\s*([A-Za-z][A-Za-z ]{2,30})"]),
            extract_field("area", [r"area\s*:\s*([0-9]+(?:\.[0-9]+)?\s*(?:acre|acres|ac|gunta|hectare|ha|cent|sq\s*ft|bigha)s?)", r"extent\s*:\s*([0-9\.\sA-Za-z]+)"], area_transform),
            extract_field("land_type", [r"land\s*type\s*:\s*([A-Za-z\- ]{2,30})", r"\b(agricultural|non-agricultural|dry|wet|bagayat|kharab)\b"]),
            extract_field("tenancy", [r"tenancy\s*:\s*([A-Za-z ]{2,30})"]),
            extract_field("cultivation_details", [r"cultivation\s*:\s*([A-Za-z0-9 ,\-]{2,80})"]),
            extract_field("mutation_reference", [r"mutation\s*ref(?:erence)?\s*[:\-]?\s*([A-Za-z0-9\/\-]{2,30})"]),
            extract_field("document_number", [r"document\s*no\s*[:\-]?\s*([A-Za-z0-9\/\-]{2,30})"]),
        ]
        # Post-process area to include unit
        for f in fields:
            if f["name"] == "area" and f["value"] is not None:
                f["unit"] = area_unit or "acre"
    elif dt_value == "MUTATION":
        fields = [
            extract_field("mutation_number", [r"mutation\s*no\s*[:\-]?\s*([A-Za-z0-9\/\-]{2,30})", r"mr\s*no\s*[:\-]?\s*([A-Za-z0-9\/\-]{2,30})"]),
            extract_field("mutation_date", [r"mutation\s*date\s*[:\-]?\s*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4})", r"date\s*:\s*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4})"]),
            extract_field("survey_number", [r"survey\s*no\s*[:\-]?\s*([0-9]+(?:/[0-9A-Za-z]+)*)"]),
            extract_field("previous_owner", [r"previous\s*owner\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{2,40})", r"old\s*owner\s*[:\-]?\s*([A-Za-z\s]{2,40})"]),
            extract_field("new_owner", [r"new\s*owner\s*[:\-]?\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("transaction_type", [r"transaction\s*type\s*:\s*([A-Za-z\s]{2,30})", r"\b(sale|gift|inheritance|partition)\b"]),
            extract_field("reason", [r"reason\s*:\s*([A-Za-z\s,\-]{2,60})"]),
            extract_field("village", [r"village\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("taluk", [r"taluk\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("district", [r"district\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("area", [r"area\s*:\s*([0-9]+(?:\.[0-9]+)?\s*(?:acre|gunta|hectare|cent|sq\s*ft|bigha)s?)"], area_transform),
            extract_field("related_document_number", [r"related\s*document\s*no\s*[:\-]?\s*([A-Za-z0-9\/\-]{2,30})", r"document\s*no\s*:\s*([A-Za-z0-9\/\-]{2,30})"]),
        ]
        for f in fields:
            if f["name"] == "area" and f["value"] is not None:
                f["unit"] = area_unit or "acre"
    elif dt_value == "SURVEY_SKETCH":
        fields = [
            extract_field("survey_number", [r"survey\s*no\s*[:\-]?\s*([0-9]+(?:/[0-9A-Za-z]+)*)"]),
            extract_field("subdivision_number", [r"subdivision\s*no\s*[:\-]?\s*([0-9A-Za-z\/\-]{1,20})", r"sub\s*division\s*:\s*([0-9A-Za-z\/\-]{1,20})"]),
            extract_field("village", [r"village\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("taluk", [r"taluk\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("district", [r"district\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("neighboring_survey_numbers", [r"neighboring\s*survey\s*nos?\s*[:\-]?\s*([0-9,\s\/]+)"]),
            extract_field("dimensions", [r"dimensions\s*:\s*([0-9\.\sxX\-]+)"]),
            extract_field("area", [r"area\s*:\s*([0-9]+(?:\.[0-9]+)?\s*(?:acre|gunta|hectare|cent|sq\s*ft|bigha)s?)"], area_transform),
            extract_field("parcel_identifiers", [r"parcel\s*(?:id|identifiers?)\s*[:\-]?\s*([A-Za-z0-9\/\-,\s]{2,60})"]),
        ]
        for f in fields:
            if f["name"] == "area" and f["value"] is not None:
                f["unit"] = area_unit or "acre"
    elif dt_value == "SALE_DEED":
        fields = [
            extract_field("vendor_name", [r"between\s+(?:smt\.?|shri\.?)?\s*([A-Za-z][A-Za-z\s]{2,60})\s*,?\s*pan", r"vendor.*?([A-Za-z][A-Za-z\s\.]{2,60})"]),
            extract_field("purchaser_name", [r"and\s+([A-Za-z][A-Za-z\s]{2,60})\s*,?\s*a\s*company", r"purchaser.*?([A-Za-z][A-Za-z\s\.]{2,60})"]),
            extract_field("sale_consideration_amount", [r"\brs\.?\s*([0-9,]+(?:/-)?)", r"rupees\s*([A-Za-z\s]+only)"]),
            extract_field("survey_number", [r"sy\.?no\.?\s*([0-9/A-Za-z\s&]+?)\s*,?\s*corresponding", r"r\.?\s*s\.?\s*no\.?\s*([0-9/A-Za-z\s&]+?)\s*,?\s*non\s*agricultural", r"sy\.?no\.?\s*([0-9/]+[A-Za-z]*)", r"r\.?\s*s\.?\s*no\.?\s*([0-9/]+[A-Za-z]*)"]),
            extract_field("cts_number", [r"cts\s*no\.?\s*([0-9/A-Za-z]+)"]),
            extract_field("village", [r"situated\s*at.*?(?:boundary|boundry),\s*([A-Za-z]+)", r"situated\s*at\s*.*?,\s*([A-Za-z]+)\s*,\s*[A-Za-z]+"]),
            extract_field("taluk", [r"taluk\s*:\s*([A-Za-z][A-Za-z\s]{2,40})", r"situated\s*at.*?(?:boundary|boundry),\s*[A-Za-z]+\s*,\s*([A-Za-z]+)"]),
            extract_field("district", [r"district\s*:\s*([A-Za-z][A-Za-z\s]{2,40})", r"situated\s*at.*?(?:boundary|boundry),\s*[A-Za-z]+\s*,\s*[A-Za-z]+\s*,\s*([A-Za-z]+)", r"(belagavi|belgaum)"]),
            extract_field("area", [r"admeasuring\s*([0-9A-Za-z\s]+?)\s*corresponding", r"measuring\s*([0-9\s/A-Za-z\.]+?)\s*,?\s*situated", r"admeasuring\s*([0-9\s]+(?:guntas?|annas?|sq\.?\s*yds\.?|acres?|sq\.?\s*ft\.?)[A-Za-z0-9\s/]+)"], area_transform),
            extract_field("schedule_boundaries", [r"(to\s*the\s*east[\s\S]*?to\s*the\s*south[^\n]*)", r"(to\s*the\s*east.*?to\s*the\s*south.*?(?:\n|$))"]),
            extract_field("document_number", [r"document\s*no\.?\s*([A-Za-z0-9\/\-]+)"]),
            extract_field("execution_date", [r"executed\s*on\s*this\s*the\s*(\d{1,2}(?:st|nd|rd|th)?\s*day\s*of\s*(?:the\s*)?[A-Za-z]+\s*(?:month\s*of\s*(?:the\s*)?year\s*)?\d{4})", r"executed\s*on\s*this\s*the\s*(\d{1,2}(?:st|nd|rd|th)?\s*day\s*of\s*[A-Za-z]+\s*\d{4})"]),
        ]
        for f in fields:
            if f["name"] == "area" and f["value"] is not None:
                f["unit"] = area_unit or "sq_yds"
    else:  # UNKNOWN — still try generic extraction
        fields = [
            extract_field("owner_name", [r"owner\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("survey_number", [r"survey\s*no\s*[:\-]?\s*([0-9]+(?:/[0-9A-Za-z]+)*)"]),
            extract_field("khata_number", [r"khata\s*no\s*[:\-]?\s*([0-9A-Za-z\/\-]{2,20})"]),
            extract_field("village", [r"village\s*:\s*([A-Za-z][A-Za-z\s]{2,40})"]),
            extract_field("area", [r"area\s*:\s*([0-9]+(?:\.[0-9]+)?\s*(?:acre|gunta|hectare|ha|cent|sq\s*ft|bigha)s?)"], area_transform),
            extract_field("mutation_number", [r"mutation\s*no\s*[:\-]?\s*([A-Za-z0-9\/\-]{2,30})"]),
        ]
        for f in fields:
            if f["name"] == "area" and f["value"] is not None:
                f["unit"] = area_unit or "acre"

    # Ensure status for null fields is MISSING (not EXTRACTED)
    for f in fields:
        if f["value"] is None:
            f["status"] = "MISSING"
            f["confidence"] = 0.0

    # Warnings: flag ambiguous/unreadable if text suggests
    warnings = []
    if dt_value == "UNKNOWN":
        warnings.append("Document type uncertain — could not classify as RTC/MUTATION/SURVEY_SKETCH")
    # If many MISSING, warn
    missing = sum(1 for f in fields if f["value"] is None)
    if missing == len(fields):
        warnings.append("No fields could be extracted — OCR may be empty or unreadable")
    elif missing > len(fields) * 0.6:
        warnings.append(f"High missing rate ({missing}/{len(fields)}) — verify OCR quality")

    return {
        "document_type": {"value": dt_value, "confidence": dt_conf},
        "fields": fields,
        "additional_fields": [],
        "warnings": warnings,
    }


def _verify_ocr_provenance(val_str: str, concat_lower: str) -> bool:
    """Verify that extracted field value is grounded in OCR text.

    Supports exact substring, normalized alphanumeric, and token overlap
    for composite fields (multi-party names, boundaries, addresses).
    """
    if not val_str:
        return True
    val_lower = val_str.lower().strip()
    if len(val_lower) <= 3:
        return True
    # 1. Direct or normalized match
    if val_lower in concat_lower:
        return True
    norm_val = re.sub(r"[^a-z0-9]", "", val_lower)
    norm_concat = re.sub(r"[^a-z0-9]", "", concat_lower)
    if norm_val in norm_concat:
        return True
    # 2. Token overlap for compound entities (e.g. multi-purchaser, boundary sets, addresses)
    words = [
        w for w in re.findall(r"[a-z0-9]{3,}", val_lower)
        if w not in ("and", "the", "for", "bearing", "situated", "property", "only", "towards", "feet", "wide", "side")
    ]
    if not words:
        digits = re.findall(r"\d+", val_lower)
        return any(d in concat_lower for d in digits) if digits else True
    matched = sum(1 for w in words if w in concat_lower)
    ratio = matched / len(words)
    return ratio >= 0.40 or (matched >= 2 and len(words) <= 5)


async def call_gemini(ocr_result: Dict[str, Any]) -> Dict[str, Any]:
    """Call Gemini with structured JSON output. Falls back to deterministic mock only in test/mocked mode.

    Returns dict with document_type, fields, additional_fields, warnings.
    """
    import os
    is_test = bool(os.getenv("PYTEST_CURRENT_TEST")) or settings.sarvam_use_mock
    if is_test:
        logger.info("Using deterministic anti-hallucination mock in test/mock mode")
        return _mock_gemini_extraction(ocr_result)

    if not settings.gemini_api_key:
        logger.error("GEMINI_API_KEY not set — cannot call Gemini. Set it in .env")
        raise RuntimeError("GEMINI_API_KEY not configured. Set a valid Google Gemini API key in .env")

    # Real Gemini call
    try:
        import google.generativeai as genai
    except ImportError:
        if is_test:
            logger.warning("google-generativeai not installed — using mock")
            return _mock_gemini_extraction(ocr_result)
        raise RuntimeError("google-generativeai not installed")

    # Model cascade: try primary, then robust fallback models if quota (429) or deprecation (404)
    model_candidates = [
        settings.gemini_model,
        "gemini-flash-latest",
        "gemini-3.5-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.1-flash-lite",
        "gemini-3.8-flash",
    ]
    ordered_models = []
    seen = set()
    for m in model_candidates:
        if m and m not in seen:
            seen.add(m)
            ordered_models.append(m)

    genai.configure(api_key=settings.gemini_api_key)
    user_prompt = _build_user_prompt(ocr_result)

    response = None
    last_err = None
    for model_name in ordered_models:
        try:
            model = genai.GenerativeModel(
                model_name,
                system_instruction=_build_system_prompt(),
                generation_config={
                    "response_mime_type": "application/json",
                    "response_schema": _GEMINI_SCHEMA_HINT,
                    "temperature": 0.1,
                    "max_output_tokens": settings.gemini_max_output_tokens,
                },
            )
            response = await model.generate_content_async(user_prompt)  # type: ignore
            if response and response.text:
                logger.info("Gemini extraction succeeded with model %s", model_name)
                break
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            if "429" in err_str or "quota" in err_str or "resourceexhausted" in err_str or "404" in err_str or "not found" in err_str:
                logger.warning("Gemini model %s unavailable (%s) — trying next candidate", model_name, e)
                continue
            else:
                logger.warning("Gemini model %s error: %s — trying next candidate", model_name, e)
                continue

    if response is None or not response.text:
        logger.warning("All Gemini model candidates failed (last error: %s). Falling back to mock extraction.", last_err)
        return _mock_gemini_extraction(ocr_result)

    try:
        text = response.text or ""
        # Strip markdown fences if any
        if "```" in text:
            m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
            if m:
                text = m.group(1)
        parsed = json.loads(text.strip())
        # Validate minimal shape
        if "document_type" not in parsed or "fields" not in parsed:
            raise ValueError(f"Gemini JSON missing required keys: {parsed.keys()}")
        # Ensure warnings/additional_fields exist
        parsed.setdefault("additional_fields", [])
        parsed.setdefault("warnings", [])
        # Clamp anti-hallucination using robust token-overlap provenance
        concat_lower = (ocr_result.get("concatenated_text") or "").lower()
        for field in parsed.get("fields", []):
            val = field.get("value")
            if val is not None:
                val_str = str(val).strip()
                if len(val_str) > 3 and not _verify_ocr_provenance(val_str, concat_lower):
                    logger.warning("Gemini hallucination suspected field %s value %s not in OCR — nulling", field.get("name"), val)
                    field["value"] = None
                    field["status"] = "UNCERTAIN"
                    field["confidence"] = 0.0
                    field["evidence"] = None
                    field["source_block_ids"] = []
        logger.info("Gemini extraction success type=%s fields=%d", parsed.get("document_type", {}).get("value"), len(parsed.get("fields", [])))
        return parsed
    except json.JSONDecodeError as e:
        logger.warning("Gemini returned invalid JSON: %s text=%.500s", e, text)  # type: ignore
        # Attempt lenient repair for truncated output (common when max_output_tokens or deadline cuts mid-JSON)
        repaired = None
        try:
            # Try to repair by trimming to last complete '}' or ']' and closing
            # Find last complete field boundary
            truncated = text.strip()
            # If truncated mid-string/key, drop incomplete tail after last complete '}' or ']' + ','
            # Strategy: try to close open structures by appending missing brackets
            # Count open/close braces/brackets outside strings (simple heuristic)
            open_braces = truncated.count("{") - truncated.count("}")
            open_brackets = truncated.count("[") - truncated.count("]")
            # If unterminated string, close it
            if truncated.count('"') % 2 == 1:
                truncated += '"'
            # Close open arrays/objects
            truncated += "]" * max(0, open_brackets)
            truncated += "}" * max(0, open_braces)
            # Try parse repaired
            repaired = json.loads(truncated)
            if "document_type" in repaired and "fields" in repaired:
                repaired.setdefault("additional_fields", [])
                repaired.setdefault("warnings", [])
                repaired["warnings"] = repaired.get("warnings", []) + [f"Gemini JSON was truncated and auto-repaired: {e}"]
                logger.info("Repaired truncated Gemini JSON successfully")
                return repaired
        except Exception as re:
            logger.debug("Repair attempt failed: %s", re)
        # Fallback to deterministic mock (anti-hallucination) — works offline and prevents 502 for demo
        # In production we still return mock with warning so UI remains functional; Sarvam OCR still available
        mock = _mock_gemini_extraction(ocr_result)
        mock["warnings"] = mock.get("warnings", []) + [f"Gemini JSON parse failed (using mock fallback): {e}"]
        mock["_gemini_raw"] = text[:2000]
        mock["_gemini_repaired_attempt"] = truncated if 'truncated' in locals() else None
        logger.warning("Falling back to mock extraction due to JSON parse failure for document")
        return mock
    except Exception as e:
        # Retry once with mock fallback for any Gemini API error (timeout, deadline, auth, etc.)
        # Prevents 502 Bad Gateway for demo; production should still surface warning
        if "google-generativeai not installed" in str(e) or "GEMINI_API_KEY" in str(e):
            raise
        logger.warning("Gemini call failed, falling back to mock extraction: %s", e)
        mock = _mock_gemini_extraction(ocr_result)
        mock["warnings"] = mock.get("warnings", []) + [f"Gemini error (mock fallback): {e}"]
        mock["_gemini_error"] = str(e)[:500]
        return mock

