"""Multi-Pattern Sale Deed Processing Framework.

Architectural solution to overcome diverse sale-deed patterns across Indian states,
eras, languages, and drafting styles.

Supported Pattern Families:
1. RURAL_AGRICULTURAL: Classic rural agricultural land (Sy. No., Hissa, Acre/Gunta, Village/Hobli).
2. URBAN_CTS_REGISTERED: City survey sub-registrar deeds (CTS No., Age/Occ/R/o, Pay Orders, Sheet counts).
3. MODERN_ESTAMP_SCHEDULED: E-stamp certificate (IN-KA/IN-DL/IN-MH), Schedule A (parent) + Schedule B (UDS/Flat), RTGS/NEFT/Cheque.
4. MULTI_PARTY_GPA: Multiple coparceners/heirs, General Power of Attorney (GPA) holders, Confirming parties.
5. VERNACULAR_REGIONAL: Regional languages (Kannada: ಕ್ರಯ ಪತ್ರ, Marathi: खरेदी खत, Hindi: बैनामा / विक्रय पत्र).

Preserves 100% backward compatibility with `sale_deed_v2.py`.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from app.services.gemini.sale_deed_v2 import (
    detect_sale_deed_v2,
    extract_sale_deed_v2_fields,
    sale_deed_v2_prompt_block,
    SALE_DEED_V2_FIELD_NAMES,
)

PATTERN_RURAL_AGRICULTURAL = "RURAL_AGRICULTURAL"
PATTERN_URBAN_CTS = "URBAN_CTS_REGISTERED"
PATTERN_MODERN_ESTAMP = "MODERN_ESTAMP_SCHEDULED"
PATTERN_MULTI_PARTY_GPA = "MULTI_PARTY_GPA"
PATTERN_VERNACULAR_REGIONAL = "VERNACULAR_REGIONAL"

# -----------------------------------------------------------------------------
# Pattern Detectors
# -----------------------------------------------------------------------------

_ESTAMP_CERT_REGEX = re.compile(r"\bIN-[A-Z]{2}\d{10,22}[A-Z0-9]?\b", re.IGNORECASE)

_ESTAMP_MARKERS = [
    r"e-Stamp\s+Certificate",
    r"Certificate\s+No\.?\s*[:\s]+IN-",
    r"Stock\s+Holding\s+Corporation\s+of\s+India",
    r"Account\s+Reference\s*[:\s]+NONACC",
    r"SCHEDULE\s*['\"]?[AB]['\"]?\s*(?:PROPERTY)?",
    r"Undivided\s+Share\s+(?:of\s+Land)?",
    r"\bUDS\b",
    r"RTGS|NEFT|UTR\s*No",
]

_GPA_MARKERS = [
    r"General\s+Power\s+of\s+Attorney",
    r"\bGPA\s+Holder\b",
    r"Power\s+of\s+Attorney\s+Holder",
    r"represented\s+by\s+(?:their|his|her)\s+(?:GPA|General\s+Power\s+of\s+Attorney)",
    r"vide\s+GPA\s+dated",
    r"Confirming\s+Part(?:y|ies)",
    r"Consenting\s+Part(?:y|ies)",
    r"natural\s+guardian",
    r"coparceners|legal\s+heirs",
]

_VERNACULAR_MARKERS = {
    "kannada": [
        r"ಕ್ರಯ\s*ಪತ್ರ",
        r"ಮಾರಾಟಗಾರ",
        r"ಖರೀದಿದಾರ",
        r"ಚಕ್ಕುಬಂದಿ",
        r"ಸ್ಥಿರಾಸ್ತಿಯ\s*ವಿವರ",
        r"ಶುದ್ಧ\s*ಕ್ರಯ",
        r"ಪೂರ್ವಕ್ಕೆ",
        r"ಪಶ್ಚಿಮಕ್ಕೆ",
        r"ಉತ್ತರಕ್ಕೆ",
        r"ದಕ್ಷಿಣಕ್ಕೆ",
    ],
    "marathi": [
        r"खरेदी\s*खत",
        r"दस्तऐवज",
        r"विकत\s*देणार|लिहून\s*देणार",
        r"विकत\s*घेणार|लिहून\s*घेणार",
        r"चतुःसीमा",
        r"मोबदला",
        r"मिळकतीचे\s*वर्णन",
        r"पूर्वेस",
        r"पश्चिमेस",
        r"उत्तरेस",
        r"दक्षिणेस",
    ],
    "hindi": [
        r"बैनामा",
        r"विक्रय\s*पत्र",
        r"विक्रेता|प्रथम\s*पक्ष",
        r"क्रेता|द्वितीय\s*पक्ष",
        r"चौहद्दी",
        r"प्रतिफल\s*राशि",
        r"खसरा\s*(?:संख्या)?",
        r"खतौनी",
        r"पूरब",
        r"पश्चिम",
        r"उत्तर",
        r"दक्षिण",
    ],
}


def detect_estamp_sale_deed(text: str) -> bool:
    """Returns True if document matches Modern e-Stamp pattern."""
    if _ESTAMP_CERT_REGEX.search(text):
        return True
    hits = sum(1 for m in _ESTAMP_MARKERS if re.search(m, text, re.IGNORECASE))
    return hits >= 2


def detect_multi_party_gpa_sale_deed(text: str) -> bool:
    """Returns True if document features GPA / Multi-party Coparcener pattern."""
    hits = sum(1 for m in _GPA_MARKERS if re.search(m, text, re.IGNORECASE))
    return hits >= 2


def detect_vernacular_sale_deed(text: str) -> Tuple[bool, Optional[str]]:
    """Returns (is_vernacular, language_detected)."""
    for lang, markers in _VERNACULAR_MARKERS.items():
        hits = sum(1 for m in markers if re.search(m, text))
        if hits >= 2:
            return True, lang
    return False, None


def detect_sale_deed_pattern_family(text: str) -> Dict[str, Any]:
    """Classifies the sale deed into a specific pattern family with confidence."""
    # 1. Multi-Party / GPA Deed (check before CTS since GPA deeds often list Age: for heirs)
    if detect_multi_party_gpa_sale_deed(text):
        return {
            "family": PATTERN_MULTI_PARTY_GPA,
            "description": "Multi-Party Coparcener / GPA Deed",
            "confidence": 0.94,
            "language": "en",
        }

    # 2. Modern e-Stamp Scheduled Deed
    if detect_estamp_sale_deed(text):
        return {
            "family": PATTERN_MODERN_ESTAMP,
            "description": "Modern e-Stamp Scheduled Conveyance (Schedule A/B, RTGS/NEFT)",
            "confidence": 0.96,
            "language": "en",
        }

    # 3. Vernacular Regional Language
    is_vern, lang = detect_vernacular_sale_deed(text)
    if is_vern:
        return {
            "family": PATTERN_VERNACULAR_REGIONAL,
            "description": f"Vernacular Regional Sale Deed ({lang.title()})",
            "confidence": 0.95,
            "language": lang,
        }

    # 4. Urban CTS registered format (Variant 2)
    if detect_sale_deed_v2(text):
        return {
            "family": PATTERN_URBAN_CTS,
            "description": "Registered Sub-Registrar CTS Urban Deed",
            "confidence": 0.98,
            "language": "en",
        }

    # 5. Default to Rural Agricultural Pattern (Variant 1)
    return {
        "family": PATTERN_RURAL_AGRICULTURAL,
        "description": "Rural Agricultural Survey Number Deed",
        "confidence": 0.88,
        "language": "en",
    }


# -----------------------------------------------------------------------------
# Deterministic Field Extractors for Mock / Offline Mode
# -----------------------------------------------------------------------------

def _find_block(blocks: list, needle: str):
    needle_l = needle.lower()
    for b in blocks:
        if needle_l in (b.get("text") or "").lower():
            return b
    return None


def _make_field(name: str, value: Optional[str], blocks: list, default_conf: float = 0.92, status: str = "EXTRACTED") -> Dict[str, Any]:
    if not value:
        return {
            "name": name,
            "value": None,
            "confidence": 0.0,
            "status": "MISSING",
            "page": None,
            "evidence": None,
            "source_block_ids": [],
        }
    b = _find_block(blocks, value[:30])
    page = b.get("page") or b.get("page_number", 1) if b else 1
    bid = b.get("block_id") or b.get("id") if b else "b0"
    conf = float(b.get("confidence", default_conf)) if b else default_conf
    evidence = b.get("text") if b else value
    return {
        "name": name,
        "value": value.strip(),
        "confidence": round(conf, 2),
        "status": status,
        "page": page,
        "evidence": evidence.strip() if evidence else None,
        "source_block_ids": [bid] if bid else [],
    }


def extract_estamp_sale_deed_fields(ocr_result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extracts fields from modern e-stamp sale deeds."""
    raw = ocr_result.get("concatenated_text") or ""
    blocks = []
    for pg in ocr_result.get("pages", []):
        for b in pg.get("blocks", []):
            blocks.append(b)

    # e-Stamp cert
    m_cert = _ESTAMP_CERT_REGEX.search(raw)
    cert_no = m_cert.group(0) if m_cert else None

    # Stamp duty
    m_stamp = re.search(r"(?:Stamp\s+Duty\s+(?:Amount|Paid)|Duty\s+Paid\s*Rs\.?)\s*[:\s]*Rs\.?\s*([\d,]+)", raw, re.IGNORECASE)
    stamp_duty = m_stamp.group(1) if m_stamp else None

    # Parties
    m_p1 = re.search(r"(?:First\s+Party|Vendor|Seller)\s*[:\s]+([^\n,]{3,60})", raw, re.IGNORECASE)
    p1 = m_p1.group(1).strip() if m_p1 else None

    m_p2 = re.search(r"(?:Second\s+Party|Purchaser|Buyer)\s*[:\s]+([^\n,]{3,60})", raw, re.IGNORECASE)
    p2 = m_p2.group(1).strip() if m_p2 else None

    # Consideration
    m_cons = re.search(r"(?:Sale\s+Consideration|Total\s+Price|Consideration\s+amount)\s*(?:of)?\s*Rs\.?\s*([\d,]+(?:\/\-)?)", raw, re.IGNORECASE)
    cons_amt = m_cons.group(1) if m_cons else None

    # Payment mode (RTGS / Cheque)
    m_pay = re.search(r"(?:RTGS|NEFT|Cheque|UTR)\s*(?:No\.?)?\s*[:\s]*([A-Z0-9\-]+)", raw, re.IGNORECASE)
    pay_ref = m_pay.group(0) if m_pay else None

    # Schedule A / B
    m_sch_a = re.search(r"SCHEDULE\s*['\"]?A['\"]?\s*(?:PROPERTY)?\s*[:\-\n]([^\n]{10,120})", raw, re.IGNORECASE)
    sch_a = m_sch_a.group(1).strip() if m_sch_a else None

    m_sch_b = re.search(r"SCHEDULE\s*['\"]?B['\"]?\s*(?:PROPERTY)?\s*[:\-\n]([^\n]{10,120})", raw, re.IGNORECASE)
    sch_b = m_sch_b.group(1).strip() if m_sch_b else None

    # Survey No
    m_sy = re.search(r"(?:Sy\.?\s*No\.?|Survey\s+No\.?)\s*[:\s]*(\d+[\/\d\w\-]*)", raw, re.IGNORECASE)
    sy_no = m_sy.group(1) if m_sy else None

    # Location
    m_vil = re.search(r"(?:Village\s*[:\s]+([A-Za-z\- ]{3,35})|([A-Za-z\- ]{3,35})\s+Village)", raw, re.IGNORECASE)
    vil = (m_vil.group(1) or m_vil.group(2)).strip() if m_vil else None

    m_tal = re.search(r"(?:Taluk\s*[:\s]+([A-Za-z\- ]{3,35})|([A-Za-z\- ]{3,35})\s+Taluk)", raw, re.IGNORECASE)
    tal = (m_tal.group(1) or m_tal.group(2)).strip() if m_tal else None

    m_dist = re.search(r"(?:District\s*[:\s]+([A-Za-z\- ]{3,35})|([A-Za-z\- ]{3,35})\s+District)", raw, re.IGNORECASE)
    dist = (m_dist.group(1) or m_dist.group(2)).strip() if m_dist else None

    # Boundaries
    m_east = re.search(r"(?:To\s+the\s+East|East\s*by)\s*[:\s]+([^\n,\.]{4,60})", raw, re.IGNORECASE)
    m_west = re.search(r"(?:To\s+the\s+West|West\s*by)\s*[:\s]+([^\n,\.]{4,60})", raw, re.IGNORECASE)
    m_north = re.search(r"(?:To\s+the\s+North|North\s*by)\s*[:\s]+([^\n,\.]{4,60})", raw, re.IGNORECASE)
    m_south = re.search(r"(?:To\s+the\s+South|South\s*by)\s*[:\s]+([^\n,\.]{4,60})", raw, re.IGNORECASE)

    fields = [
        _make_field("document_type", "SALE_DEED", blocks),
        _make_field("sale_deed_pattern", PATTERN_MODERN_ESTAMP, blocks),
        _make_field("estamp_certificate_number", cert_no, blocks),
        _make_field("stamp_duty_paid", stamp_duty, blocks),
        _make_field("vendor_name", p1, blocks),
        _make_field("purchaser_name", p2, blocks),
        _make_field("sale_consideration_amount", cons_amt, blocks),
        _make_field("payment_reference", pay_ref, blocks),
        _make_field("survey_number", sy_no, blocks),
        _make_field("schedule_a_property", sch_a, blocks),
        _make_field("schedule_b_property", sch_b, blocks),
        _make_field("village", vil, blocks),
        _make_field("taluk", tal, blocks),
        _make_field("district", dist, blocks),
        _make_field("boundary_east", m_east.group(1).strip() if m_east else None, blocks),
        _make_field("boundary_west", m_west.group(1).strip() if m_west else None, blocks),
        _make_field("boundary_north", m_north.group(1).strip() if m_north else None, blocks),
        _make_field("boundary_south", m_south.group(1).strip() if m_south else None, blocks),
    ]
    return fields


def extract_multi_party_gpa_fields(ocr_result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extracts fields from multi-party / General Power of Attorney deeds."""
    raw = ocr_result.get("concatenated_text") or ""
    blocks = []
    for pg in ocr_result.get("pages", []):
        for b in pg.get("blocks", []):
            blocks.append(b)

    # GPA Holder
    m_gpa = re.search(r"(?:GPA\s+Holder|General\s+Power\s+of\s+Attorney\s+Holder|represented\s+by\s+(?:their|his|her)\s+GPA\s+Holder)\s*[:\s]*([A-Za-z\.\s]{3,50})", raw, re.IGNORECASE)
    gpa_holder = m_gpa.group(1).strip() if m_gpa else None

    # GPA Doc reference
    m_gpa_doc = re.search(r"(?:vide\s+GPA\s+dated|registered\s+as\s+Doc(?:ument)?\s+No\.?)\s*([^\n,\.]{4,60})", raw, re.IGNORECASE)
    gpa_ref = m_gpa_doc.group(0).strip() if m_gpa_doc else None

    # Vendors (multi-party)
    vendors = []
    for line in raw.splitlines():
        m_v = re.search(r"^\s*\d+[\.\)]\s*(?:Sri|Smt|Shri|Mr|Mrs|Master)\.?\s*([A-Za-z\s@]+?)(?:,|\s+S/o|\s+W/o|\s+D/o|\s+Age)", line, re.IGNORECASE)
        if m_v:
            vendors.append(m_v.group(1).strip())
    vendor_names = ", ".join(vendors) if vendors else None

    # Purchaser
    m_pur = re.search(r"(?:AND\s*[:\n]|PURCHASER\s*[:\n])\s*(?:1[\.\)]\s*)?(?:Sri|Smt|Shri|Mr|Mrs)?\.?\s*([A-Za-z\s]+?)(?:,|\s+S/o|\s+W/o|\s+D/o|\s+Age)", raw, re.IGNORECASE)
    purchaser = m_pur.group(1).strip() if m_pur else None

    # Consideration
    m_cons = re.search(r"Rs\.?\s*([\d,]+(?:\/\-)?)", raw)
    cons_amt = m_cons.group(1) if m_cons else None

    # Survey No
    m_sy = re.search(r"(?:Sy\.?\s*No\.?|Survey\s+No\.?)\s*[:\s]*(\d+[\/\d\w\-]*)", raw, re.IGNORECASE)
    sy_no = m_sy.group(1) if m_sy else None

    fields = [
        _make_field("document_type", "SALE_DEED", blocks),
        _make_field("sale_deed_pattern", PATTERN_MULTI_PARTY_GPA, blocks),
        _make_field("vendor_names", vendor_names, blocks),
        _make_field("vendor_count", str(len(vendors)) if vendors else "1", blocks),
        _make_field("gpa_holder_name", gpa_holder, blocks),
        _make_field("gpa_document_reference", gpa_ref, blocks),
        _make_field("purchaser_name", purchaser, blocks),
        _make_field("survey_number", sy_no, blocks),
        _make_field("sale_consideration_amount", cons_amt, blocks),
    ]
    return fields


def extract_vernacular_sale_deed_fields(ocr_result: Dict[str, Any], lang: str) -> List[Dict[str, Any]]:
    """Extracts fields from Kannada, Marathi, or Hindi sale deeds."""
    raw = ocr_result.get("concatenated_text") or ""
    blocks = []
    for pg in ocr_result.get("pages", []):
        for b in pg.get("blocks", []):
            blocks.append(b)

    vendor = None
    purchaser = None
    cons_amt = None
    survey_no = None
    village = None
    b_east, b_west, b_north, b_south = None, None, None, None

    if lang == "kannada":
        m_v = re.search(r"ಮಾರಾಟಗಾರ(?:ರು)?\s*[:\s\-]+([^\n,\.]{3,40})", raw)
        vendor = m_v.group(1).strip() if m_v else None

        m_p = re.search(r"ಖರೀದಿದಾರ(?:ರು)?\s*[:\s\-]+([^\n,\.]{3,40})", raw)
        purchaser = m_p.group(1).strip() if m_p else None

        m_c = re.search(r"(?:ಕ್ರಯ\s*ಪ್ರತಿಫಲ|ಶುದ್ಧ\s*ಕ್ರಯ\s*ಮೊತ್ತ)\s*[:\s\-]*Rs\.?\s*([\d,]+)", raw)
        cons_amt = m_c.group(1) if m_c else None

        m_sy = re.search(r"(?:ಸರ್ವೆ\s*ನಂಬರ್|ಸ\.ನಂ\.?)\s*[:\s\-]*(\d+[\/\d\w\-]*)", raw)
        survey_no = m_sy.group(1) if m_sy else None

        m_vil = re.search(r"ಗ್ರಾಮ\s*[:\s\-]+([^\n,\.]{3,30})", raw)
        village = m_vil.group(1).strip() if m_vil else None

        m_e = re.search(r"ಪೂರ್ವಕ್ಕೆ\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_east = m_e.group(1).strip() if m_e else None
        m_w = re.search(r"ಪಶ್ಚಿಮಕ್ಕೆ\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_west = m_w.group(1).strip() if m_w else None
        m_n = re.search(r"ಉತ್ತರಕ್ಕೆ\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_north = m_n.group(1).strip() if m_n else None
        m_s = re.search(r"ದಕ್ಷಿಣಕ್ಕೆ\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_south = m_s.group(1).strip() if m_s else None

    elif lang == "marathi":
        m_v = re.search(r"(?:विकत\s*देणार|लिहून\s*देणार)\s*[:\s\-]+([^\n,\.]{3,40})", raw)
        vendor = m_v.group(1).strip() if m_v else None

        m_p = re.search(r"(?:विकत\s*घेणार|लिहून\s*घेणार)\s*[:\s\-]+([^\n,\.]{3,40})", raw)
        purchaser = m_p.group(1).strip() if m_p else None

        m_c = re.search(r"मोबदला\s*[:\s\-]*Rs\.?\s*([\d,]+)", raw)
        cons_amt = m_c.group(1) if m_c else None

        m_sy = re.search(r"(?:सर्व्हे\s*क्र\.?|सी\.टी\.एस\.?\s*क्र\.?)\s*[:\s\-]*(\d+[\/\d\w\-]*)", raw)
        survey_no = m_sy.group(1) if m_sy else None

        m_vil = re.search(r"गाव\s*[:\s\-]+([^\n,\.]{3,30})", raw)
        village = m_vil.group(1).strip() if m_vil else None

        m_e = re.search(r"पूर्वेस\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_east = m_e.group(1).strip() if m_e else None
        m_w = re.search(r"पश्चिमेस\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_west = m_w.group(1).strip() if m_w else None
        m_n = re.search(r"उत्तरेस\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_north = m_n.group(1).strip() if m_n else None
        m_s = re.search(r"दक्षिणेस\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_south = m_s.group(1).strip() if m_s else None

    elif lang == "hindi":
        m_v = re.search(r"(?:विक्रेता|प्रथम\s*पक्ष)\s*[:\s\-]+([^\n,\.]{3,40})", raw)
        vendor = m_v.group(1).strip() if m_v else None

        m_p = re.search(r"(?:क्रेता|द्वितीय\s*पक्ष)\s*[:\s\-]+([^\n,\.]{3,40})", raw)
        purchaser = m_p.group(1).strip() if m_p else None

        m_c = re.search(r"प्रतिफल\s*राशि\s*[:\s\-]*Rs\.?\s*([\d,]+)", raw)
        cons_amt = m_c.group(1) if m_c else None

        m_sy = re.search(r"(?:खसरा\s*(?:संख्या)?|गाटा\s*संख्या)\s*[:\s\-]*(\d+[\/\d\w\-]*)", raw)
        survey_no = m_sy.group(1) if m_sy else None

        m_vil = re.search(r"(?:ग्राम|मौजा)\s*[:\s\-]+([^\n,\.]{3,30})", raw)
        village = m_vil.group(1).strip() if m_vil else None

        m_e = re.search(r"पूरब\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_east = m_e.group(1).strip() if m_e else None
        m_w = re.search(r"पश्चिम\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_west = m_w.group(1).strip() if m_w else None
        m_n = re.search(r"उत्तर\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_north = m_n.group(1).strip() if m_n else None
        m_s = re.search(r"दक्षिण\s*[:\s\-]+([^\n,\.]{3,50})", raw)
        b_south = m_s.group(1).strip() if m_s else None

    fields = [
        _make_field("document_type", "SALE_DEED", blocks),
        _make_field("sale_deed_pattern", f"{PATTERN_VERNACULAR_REGIONAL}_{lang.upper()}", blocks),
        _make_field("vendor_name", vendor, blocks),
        _make_field("purchaser_name", purchaser, blocks),
        _make_field("sale_consideration_amount", cons_amt, blocks),
        _make_field("survey_number", survey_no, blocks),
        _make_field("village", village, blocks),
        _make_field("boundary_east", b_east, blocks),
        _make_field("boundary_west", b_west, blocks),
        _make_field("boundary_north", b_north, blocks),
        _make_field("boundary_south", b_south, blocks),
    ]
    return fields


def extract_multi_pattern_sale_deed(ocr_result: Dict[str, Any]) -> Dict[str, Any]:
    """Unified entry point for mock / deterministic sale deed extraction across all pattern families."""
    raw = ocr_result.get("concatenated_text") or ""
    family_info = detect_sale_deed_pattern_family(raw)
    family = family_info["family"]

    if family == PATTERN_URBAN_CTS:
        fields = extract_sale_deed_v2_fields(ocr_result)
    elif family == PATTERN_MODERN_ESTAMP:
        fields = extract_estamp_sale_deed_fields(ocr_result)
    elif family == PATTERN_VERNACULAR_REGIONAL:
        fields = extract_vernacular_sale_deed_fields(ocr_result, family_info.get("language", "kannada"))
    elif family == PATTERN_MULTI_PARTY_GPA:
        fields = extract_multi_party_gpa_fields(ocr_result)
    else:
        # Default rural agricultural variant 1
        # Handled in gemini_client._mock_gemini_extraction
        fields = []

    return {
        "document_type": {"value": "SALE_DEED", "confidence": family_info["confidence"]},
        "fields": fields,
        "additional_fields": [
            {"name": "sale_deed_pattern_family", "value": family, "confidence": family_info["confidence"], "status": "EXTRACTED", "source_block_ids": []},
            {"name": "pattern_description", "value": family_info["description"], "confidence": family_info["confidence"], "status": "EXTRACTED", "source_block_ids": []},
        ],
        "warnings": [],
    }


# -----------------------------------------------------------------------------
# Dynamic Prompt Block for Gemini
# -----------------------------------------------------------------------------

def multi_pattern_sale_deed_prompt_block() -> str:
    """Returns universal instructions and pattern taxonomy for Gemini LLM."""
    return (
        "\n--- SALE DEED MULTI-PATTERN ONTOLOGY & PATTERN RECOGNITION ---\n"
        "Sale deeds exhibit diverse layouts across Indian states and eras. Identify and extract accordingly:\n"
        "1. Pattern Families:\n"
        "   - URBAN CTS: Identified by CTS No., Corporation Limits, Sub-Registrar city, Age/Occ/R/o triplets, Pay Order tables.\n"
        "   - MODERN E-STAMP: Identified by e-Stamp Cert (IN-KA..., IN-MH...), Schedule A (parent property) + Schedule B (conveyed apartment/plot/UDS), RTGS/NEFT/Cheque payment references.\n"
        "   - MULTI-PARTY / GPA: Identified by multiple sellers/coparceners, General Power of Attorney (GPA) Holder 'represented by', Consenting/Confirming parties.\n"
        "   - VERNACULAR BILINGUAL:\n"
        "     * Kannada: ಮಾರಾಟಗಾರ (Vendor), ಖರೀದಿದಾರ (Purchaser), ಶುದ್ಧ ಕ್ರಯ (Consideration), ಚಕ್ಕುಬಂದಿ (Boundaries: ಪೂರ್ವಕ್ಕೆ, ಪಶ್ಚಿಮಕ್ಕೆ, ಉತ್ತರಕ್ಕೆ, ದಕ್ಷಿಣಕ್ಕೆ).\n"
        "     * Marathi: विकत देणार (Vendor), विकत घेणार (Purchaser), मोबदला (Consideration), चतुःसीमा (Boundaries: पूर्वेस, पश्चिमेस, उत्तरेस, दक्षिणेस).\n"
        "     * Hindi: विक्रेता (Vendor), क्रेता (Purchaser), प्रतिफल (Consideration), चौहद्दी (Boundaries: पूरब, पश्चिम, उत्तर, दक्षिण), खसरा/खतौनी.\n"
        "   - RURAL AGRICULTURAL: Survey Number, Hissa, Acre/Gunta, Village/Hobli/Taluk/District, Agricultural boundaries.\n"
        "2. Required Canonical Fields for ANY Sale Deed:\n"
        "   - vendor_names (string or list of all sellers/vendors)\n"
        "   - purchaser_names (string or list of all buyers/purchasers)\n"
        "   - gpa_holder_name (if executed by attorney holder, else null)\n"
        "   - sale_consideration_amount (in figures, e.g. 60,00,000/-)\n"
        "   - sale_consideration_in_words (e.g. Sixty Lakhs)\n"
        "   - survey_number (agricultural survey/sy no, or null if urban)\n"
        "   - cts_number (city survey CTS parcel no, or null if rural)\n"
        "   - area (measurement with unit: acre, sq. mtr, sq. ft, gunta)\n"
        "   - village, taluk, district, state\n"
        "   - boundary_east, boundary_west, boundary_north, boundary_south (cardinal directions)\n"
        "   - schedule_boundaries (concatenated boundaries text)\n"
        "   - execution_date (date of execution)\n"
        "   - document_number (registered deed or stamp cert number)\n"
        "   - registration_office (Sub-Registrar office name)\n"
        "   - stamp_duty_paid (amount paid on stamp duty)\n"
        "3. Critical Anti-Hallucination Rule:\n"
        "   Extract ONLY values visible in OCR text. Never invent survey numbers or party names.\n"
        f"{sale_deed_v2_prompt_block()}\n"
    )
