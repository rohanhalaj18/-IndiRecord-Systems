"""Normalization Service — Indian land-record specific.

Preserves original, stores normalized + rule. Configurable dictionaries.
Handles: owner, survey, khata, area, village/taluk/district, mutation, land_type, state.
"""

import logging
import re
from datetime import datetime
from typing import Dict, Any, Optional, Tuple

from app.services.normalization.dictionaries import (
    AREA_UNIT_NORMALIZATION,
    AREA_UNIT_RULES,
    PLACE_ABBR,
)

logger = logging.getLogger("land_record.normalization")


def _norm_owner(value: str) -> Tuple[str, str]:
    original = value
    if not value or not value.strip():
        return original, "OWNER_EMPTY"
    # Trim and collapse extra spaces
    norm = value.strip()
    # Check if original had extra spaces or wrong case
    rule = "OWNER_TRIM"
    # Collapse multiple spaces
    norm_collapsed = re.sub(r"\s+", " ", norm)
    if norm_collapsed != norm:
        rule = "OWNER_EXTRA_SPACE"
        norm = norm_collapsed
    # If all upper or all lower, title case
    if norm.isupper() or norm.islower():
        norm = norm.title()
        rule = "OWNER_TITLECASE" if rule == "OWNER_TRIM" else "OWNER_UPPER_TO_TITLE"
        # Fix for McDonald etc. not needed for Indian names; keep simple Title
    else:
        # Even if already mixed, ensure Title for each word
        # Check if not title case
        if norm != norm.title():
            # Only if it contains lower and upper mixed incorrectly
            # For Indian names, we want Title: "ramesh kumar" -> "Ramesh Kumar"
            # If original was "ramesh kumar" (lower), we already handled islower
            # If original was "Ramesh kumar" (partial), title will fix
            if original.lower() != norm.lower():
                pass  # already handled
            else:
                # Keep as is but ensure title for consistency if not already
                # Don't change if already correctly cased like "Ramesh Kumar"
                pass
        # For this prototype, we will title case if not already title
        # But to avoid over-normalizing "McDonald", we just title if islower/isupper handled
        # So for mixed like "ramesh Kumar", we title
        if norm != norm.title() and original.lower() == norm.lower():
            norm = norm.title()
            rule = "OWNER_TITLECASE"

    # Remove extra titles that are not part of name? Keep as is for now
    # Trim again
    norm = norm.strip()
    norm = re.sub(r"\s+", " ", norm)
    # If no change, rule is TRIM or keep
    if norm == original:
        rule = "OWNER_NO_CHANGE"
    elif original.strip() != norm and rule == "OWNER_TRIM":
        # Already set
        pass

    return norm, rule


def _norm_survey(value: str) -> Tuple[str, str]:
    original = value
    if not value:
        return original, "SURVEY_EMPTY"
    norm = value.strip()
    rule = "SURVEY_TRIM"
    # Remove spaces around slash and hyphen
    # e.g., "123 / 4A" -> "123/4A", "123 /4A" -> "123/4A"
    norm2 = re.sub(r"\s*\/\s*", "/", norm)
    norm2 = re.sub(r"\s*\-\s*", "-", norm2)
    # Remove double slash
    norm2 = re.sub(r"//+", "/", norm2)
    # Collapse spaces
    norm2 = re.sub(r"\s+", " ", norm2).strip()
    # Uppercase after slash letter part: "123/4a" -> "123/4A"
    # Split by slash and upper the suffix
    parts = norm2.split("/")
    norm_parts = []
    for i, p in enumerate(parts):
        if i == 0:
            norm_parts.append(p.strip())
        else:
            # For suffix like "4a" -> "4A", but keep numbers
            # Uppercase any trailing letters
            # e.g., "4a" -> "4A", "4A/1" -> handled by split
            # Just upper the whole part if it contains letters
            if re.search(r"[a-z]", p):
                # Uppercase letters, keep numbers
                p = re.sub(r"[a-zA-Z]+", lambda m: m.group(0).upper(), p)
            norm_parts.append(p)
    norm2 = "/".join(norm_parts)
    # Upper overall if original was lower?
    if norm2 != original:
        if "/" in norm and norm != norm2:
            rule = "SURVEY_SLASH_NORMALIZE"
        elif "//" in original:
            rule = "SURVEY_REMOVE_DOUBLE_SLASH"
        elif norm.lower() != norm2.lower():
            rule = "SURVEY_UPPER"
        elif norm.strip() != norm2:
            rule = "SURVEY_SPACE_NORMALIZE"
        else:
            rule = "SURVEY_TRIM"
    else:
        rule = "SURVEY_NO_CHANGE"

    # Final upper for consistency if needed
    # If original was lower and norm is upper, rule already
    return norm2, rule


def _norm_khata(value: str) -> Tuple[str, str]:
    # Similar to survey
    original = value
    norm, rule = _norm_survey(value)
    # Replace SURVEY with KHATA for traceability
    rule = rule.replace("SURVEY", "KHATA")
    return norm, rule


def _norm_place(value: str) -> Tuple[str, str]:
    original = value
    if not value:
        return original, "PLACE_EMPTY"
    norm = value.strip()
    # Expand abbreviations: Vill. -> Village (only at start, to avoid Taluk -> Talukuk)
    lower = norm.lower()
    for abbr, full in PLACE_ABBR.items():
        # Only expand if abbr is at start (e.g., "vill. rampur" -> "Village rampur")
        # This avoids substring replacement inside "Taluk" (where "tal" is inside)
        if lower.startswith(abbr.lower() + " ") or lower == abbr.lower():
            # Replace abbr at start (preserve case via full)
            pattern = re.compile(r"^" + re.escape(abbr), re.IGNORECASE)
            norm = pattern.sub(full, norm, count=1)
            norm = re.sub(r"\s+", " ", norm).strip()
            if norm.lower() != original.lower():
                return norm.title().strip(), "PLACE_ABBR_EXPAND"
    # Trim and title case
    norm2 = norm.strip()
    norm2 = re.sub(r"\s+", " ", norm2)
    # Remove trailing punctuation
    norm2 = re.sub(r"[,\.;]+$", "", norm2)
    # Title case if not already
    if norm2 != norm2.title():
        # Check if original was lower/upper
        if norm2.islower() or norm2.isupper():
            norm2 = norm2.title()
            rule = "PLACE_TITLECASE"
        else:
            # Keep as is but ensure title for first letter
            norm2 = norm2.title()
            rule = "PLACE_TITLECASE"
    else:
        rule = "PLACE_TRIM" if norm2 != original else "PLACE_NO_CHANGE"

    # Punctuation removal
    if re.search(r"[,\.;]$", original):
        rule = "PLACE_PUNCTUATION"

    norm2 = norm2.strip()
    if norm2 == original:
        rule = "PLACE_NO_CHANGE"
    return norm2, rule


def _norm_area(value: Any, unit: Optional[str], source: str = "") -> Tuple[Any, str, str]:
    """Normalize area value + unit.

    Handles: 2.5 acre, 2.5 acres, 2.50 AC, 2.5 A -> 2.5 acre
    Returns (normalized_value, normalized_unit, rule)
    """
    original_unit = unit or ""
    original_value = value
    # Normalize unit to canonical
    if unit:
        unit_lower = unit.strip().lower()
        # Handle "AC", "A" etc. with dots
        unit_lower = unit_lower.replace(".", "").strip()
        # Handle "sq ft" variations: normalize spaces
        unit_lower = re.sub(r"\s+", " ", unit_lower)
        canonical = AREA_UNIT_NORMALIZATION.get(unit_lower)
        if not canonical:
            # Try without dots and lower
            canonical = AREA_UNIT_NORMALIZATION.get(unit_lower.replace(".", ""))
        if not canonical:
            # Try direct lower
            canonical = unit_lower

        # Determine rule
        rule_key = unit_lower
        # For "AC" -> "acre", rule is AREA_UNIT_AC_TO_ACRE
        # Use mapping if exists
        rule = AREA_UNIT_RULES.get(rule_key)
        if not rule:
            # Try with original unit lower
            rule = AREA_UNIT_RULES.get(original_unit.lower().strip())
        if not rule:
            # Generic
            if canonical != original_unit.lower().strip():
                rule = f"AREA_UNIT_{original_unit.upper().replace(' ', '_')}_TO_{canonical.upper()}"
            else:
                rule = "AREA_UNIT_NO_CHANGE"

        # Normalize unit to canonical (lowercase canonical is "acre", but we return "acre")
        normalized_unit = canonical
    else:
        normalized_unit = "acre"
        rule = "AREA_UNIT_DEFAULT_ACRE"

    # Normalize value: ensure float, 2.50 -> 2.5
    try:
        # Keep as float if possible
        if isinstance(value, str):
            # Clean value string
            v_str = value.strip()
            # Remove commas
            v_str = v_str.replace(",", "")
            val = float(v_str)
        else:
            val = float(value)
        # Remove trailing zeros: 2.50 -> 2.5, but keep as float 2.5
        # For display, we keep as 2.5
        normalized_value = round(val, 2) if val != int(val) else int(val)
        # If original string was "2.50" and normalized is 2.5, rule still unit, but value normalization is VALUE_TRIM
        if str(original_value) != str(normalized_value):
            # Could add value rule, but for area we combine
            pass
    except Exception:
        normalized_value = value
        rule = "AREA_VALUE_PARSE_ERROR"

    return normalized_value, normalized_unit, rule


def _norm_mutation_number(value: str) -> Tuple[str, str]:
    original = value
    if not value:
        return original, "MUTATION_EMPTY"
    norm = value.strip()
    # Uppercase, remove spaces around slash
    norm2 = norm.upper().strip()
    norm2 = re.sub(r"\s*\/\s*", "/", norm2)
    norm2 = re.sub(r"\s*\-\s*", "/", norm2)  # hyphen to slash for canonical MUT/2023/123
    norm2 = re.sub(r"\s+", "", norm2)  # remove all spaces for mutation numbers
    norm2 = re.sub(r"//+", "/", norm2)
    if norm2 != original:
        rule = "MUTATION_SLASH_NORMALIZE" if "/" in norm2 else "MUTATION_UPPER"
        if norm2.upper() == original.upper() and norm2 != original:
            rule = "MUTATION_UPPER"
    else:
        rule = "MUTATION_NO_CHANGE"
    return norm2, rule


def _norm_mutation_date(value: str) -> Tuple[str, str]:
    original = value.strip()
    if not value:
        return original, "MUTATION_DATE_EMPTY"
    # Try to parse with known formats and output DD/MM/YYYY
    from datetime import datetime

    # Normalize separators to /
    norm = value.strip()
    # Try to parse
    for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y"]:
        try:
            dt = datetime.strptime(norm, fmt)
            normalized = dt.strftime("%d/%m/%Y")
            if normalized != original:
                # Prioritize ISO detection for YYYY-MM-DD
                if re.match(r"^\d{4}[\-\/]\d{2}[\-\/]\d{2}$", original.strip()):
                    rule = "MUTATION_DATE_ISO_TO_DMY"
                elif "-" in original or "." in original:
                    rule = "MUTATION_DATE_SLASH_NORMALIZE"
                else:
                    rule = "MUTATION_DATE_NORMALIZE"
            else:
                rule = "MUTATION_DATE_NO_CHANGE"
            return normalized, rule
        except Exception:
            continue
    # If parse fails, return as is with trim
    norm2 = norm.strip()
    norm2 = re.sub(r"\s+", "", norm2)
    if norm2 != original:
        return norm2, "MUTATION_DATE_TRIM"
    return norm2, "MUTATION_DATE_NO_CHANGE"


def _norm_land_type(value: str) -> Tuple[str, str]:
    original = value
    if not value:
        return original, "LAND_TYPE_EMPTY"
    norm = value.strip()
    # Title case? For land types like "Agricultural" keep title, "NA" keep upper
    # If value is "na" or "n.a" -> "NA"
    low = norm.lower().strip()
    if low in ("na", "n.a", "n.a.", "na."):
        return "NA", "LAND_TYPE_NA_NORMALIZE"
    # For others, title case
    norm2 = norm.title().strip()
    # Handle "Non-Agricultural" etc.
    # Keep as is but ensure first letter capital
    if norm2 != original:
        return norm2, "LAND_TYPE_TITLECASE"
    return norm2, "LAND_TYPE_NO_CHANGE"


def _norm_state(value: str) -> Tuple[str, str]:
    original = value
    norm, rule = _norm_place(value)
    # State also should be title and maybe expand abbreviations
    # Already handled by _norm_place
    return norm, rule.replace("PLACE", "STATE")


def normalize_field(field_name: str, field_data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a single field, preserving original.

    field_data: {value, confidence, source, method, unit? (for area)}
    Returns: {original, normalized, rule, value, confidence, ...}
    """
    original_value = field_data.get("value")
    original_unit = field_data.get("unit")
    confidence = field_data.get("confidence", 0)

    # If value is None, nothing to normalize
    if original_value is None:
        return {
            "original": None,
            "normalized": None,
            "value": None,
            "unit": original_unit,
            "rule": "NONE",
            "confidence": confidence,
            "source": field_data.get("source", ""),
            "method": field_data.get("method", "none"),
        }

    # Dispatch based on field
    try:
        if field_name == "owner_name":
            normalized, rule = _norm_owner(str(original_value))
            return {
                "original": original_value,
                "normalized": normalized,
                "value": normalized,
                "rule": rule,
                "confidence": confidence,
                "source": field_data.get("source", ""),
                "method": field_data.get("method", ""),
            }
        elif field_name in ("vendor_name", "vendor_names", "purchaser_name", "purchaser_names", "gpa_holder_name"):
            normalized, rule = _norm_owner(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "cts_number":
            normalized, rule = _norm_survey(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "estamp_certificate_number":
            norm = re.sub(r"\s+", "", str(original_value)).upper()
            rule = "ESTAMP_STANDARDIZED" if norm != original_value else "ESTAMP_NO_CHANGE"
            return {"original": original_value, "normalized": norm, "value": norm, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name in ("boundary_east", "boundary_west", "boundary_north", "boundary_south"):
            norm = re.sub(r"^(?:To\s+the\s+(?:East|West|North|South)|(?:East|West|North|South)\s*by)\s*[:\-\s]+", "", str(original_value), flags=re.IGNORECASE).strip()
            norm = re.sub(r"\s+", " ", norm)
            rule = "BOUNDARY_CLEANED" if norm != original_value else "BOUNDARY_NO_CHANGE"
            return {"original": original_value, "normalized": norm, "value": norm, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "survey_number":
            normalized, rule = _norm_survey(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "khata_number":
            normalized, rule = _norm_khata(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "area":
            # Area has value and unit
            val = field_data.get("value")
            unit = field_data.get("unit")
            # Also need to handle case where value is like "2.5 Acre" as single string? But extraction already splits
            # For normalization, we take value and unit, and also consider original source like "2.5 AC"
            # The original_value for area is the numeric value, but we also want to normalize the unit string
            # The example: original "2.5 AC" -> normalized "2.5 acre"
            # We have value=2.5, unit="AC" (original unit), we need to normalize to "acre"
            # To get original string, use source or construct
            original_str = field_data.get("source", f"{val} {unit}" if unit else str(val))
            # Extract original unit from source if possible
            # For simplicity, use unit as original unit
            norm_val, norm_unit, rule = _norm_area(val, unit, source=original_str)
            normalized_str = f"{norm_val} {norm_unit}"
            return {
                "original": f"{original_value} {original_unit}" if original_unit else str(original_value),
                "normalized": normalized_str,
                "value": norm_val,
                "unit": norm_unit,
                "rule": rule,
                "confidence": confidence,
                "source": field_data.get("source", ""),
                "method": field_data.get("method", ""),
            }
        elif field_name in ("village", "taluk", "district"):
            normalized, rule = _norm_place(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "state":
            normalized, rule = _norm_state(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "mutation_number":
            normalized, rule = _norm_mutation_number(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "mutation_date":
            normalized, rule = _norm_mutation_date(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        elif field_name == "land_type":
            normalized, rule = _norm_land_type(str(original_value))
            return {"original": original_value, "normalized": normalized, "value": normalized, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
        else:
            # Generic: trim
            norm = str(original_value).strip()
            norm = re.sub(r"\s+", " ", norm)
            rule = "GENERIC_TRIM" if norm != original_value else "GENERIC_NO_CHANGE"
            return {"original": original_value, "normalized": norm, "value": norm, "rule": rule, "confidence": confidence, "source": field_data.get("source", ""), "method": field_data.get("method", "")}
    except Exception as e:
        logger.warning("normalize field %s failed: %s", field_name, e)
        return {
            "original": original_value,
            "normalized": original_value,
            "value": original_value,
            "rule": "ERROR",
            "confidence": confidence,
            "source": field_data.get("source", ""),
            "method": field_data.get("method", ""),
        }


async def normalize_land_record(document_id: str) -> Dict[str, Any]:
    """Normalize all fields for a document, preserving original.

    Requires extraction_result to exist. Fetches extraction, normalizes each field,
    stores normalization_result with original/normalized/rule.
    """
    import time
    from fastapi import HTTPException
    from app.services import document_service

    start = time.time()
    # Fetch extraction
    try:
        # Try to get extraction_result
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        meta = _IN_MEMORY_STORE.get(document_id, {})
        extraction = meta.get("extraction_result")
        if not extraction and await _mongo_available():
            try:
                db = get_mongo_db()
                d = await db["documents"].find_one({"id": document_id}, {"extraction_result": 1})
                if d and "extraction_result" in d:
                    extraction = d["extraction_result"]
            except Exception:
                pass
        if not extraction:
            raise HTTPException(status_code=404, detail=f"Extraction not found for {document_id}. Run POST /api/documents/{document_id}/extract first.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    fields = extraction.get("fields", {})
    normalized_fields: Dict[str, Any] = {}

    if isinstance(fields, list):
        field_items = [(f.get("name"), f) for f in fields if isinstance(f, dict) and f.get("name")]
    elif isinstance(fields, dict):
        field_items = list(fields.items())
    else:
        field_items = []

    for field_name, field_data in field_items:
        try:
            norm = normalize_field(field_name, field_data)
            normalized_fields[field_name] = norm
        except Exception as e:
            logger.warning("normalize %s failed: %s", field_name, e)
            normalized_fields[field_name] = {
                "original": field_data.get("value"),
                "normalized": field_data.get("value"),
                "value": field_data.get("value"),
                "rule": "ERROR",
                "confidence": field_data.get("confidence", 0),
                "source": field_data.get("source", ""),
                "method": field_data.get("method", ""),
            }

    result = {
        "document_id": document_id,
        "fields": normalized_fields,
        "overall_confidence": extraction.get("overall_confidence", 0),
        "language": extraction.get("language", "en"),
        "elapsed_seconds": round(time.time() - start, 2),
    }

    # Persist
    try:
        import datetime
        from app.services.document_service import _IN_MEMORY_STORE, _mongo_available
        from app.core.database import get_mongo_db

        update_fields = {
            "normalization_result": result,
            "normalization_at": datetime.datetime.now(datetime.timezone.utc),
        }
        if document_id in _IN_MEMORY_STORE:
            _IN_MEMORY_STORE[document_id].update(update_fields)
            _IN_MEMORY_STORE[document_id]["normalization_result"] = result
        if await _mongo_available():
            try:
                db = get_mongo_db()
                await db["documents"].update_one({"id": document_id}, {"$set": update_fields})
                await db["documents"].update_one({"id": document_id}, {"$set": {"normalization_result": result}})
            except Exception as e:
                logger.debug("mongo normalization update failed: %s", e)
    except Exception as e:
        logger.warning("persist normalization failed: %s", e)

    logger.info("Normalization for %s: %d fields", document_id, len(normalized_fields))
    return result
