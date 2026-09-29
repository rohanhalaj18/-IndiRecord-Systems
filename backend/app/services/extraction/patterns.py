"""Regex patterns for land-record fields.

Hybrid: regex + dict + rules. Each pattern returns match + confidence.
Not LLM-dependent.
"""

import re

# Common helpers
def _kw_pattern(keywords):
    # Build regex alternation for keywords, longest first
    esc = sorted([re.escape(k) for k in keywords], key=len, reverse=True)
    return r"(?:" + "|".join(esc) + r")"

# Import dicts
from app.services.extraction.dictionaries import (
    SURVEY_KEYWORDS,
    KHATA_KEYWORDS,
    AREA_KEYWORDS,
    MUTATION_KEYWORDS,
    VILLAGE_KEYWORDS,
    TALUK_KEYWORDS,
    DISTRICT_KEYWORDS,
    STATE_KEYWORDS,
    LAND_TYPES,
)

# Survey number: e.g. 123, 123/4A, 123/4A/1, 45/2B, 99-1, 123/4-5
SURVEY_REGEX = re.compile(
    rf"{_kw_pattern(SURVEY_KEYWORDS)}\s*[:\-.]?\s*([0-9]+(?:/[0-9A-Za-z]+)*(?:\s*[-,]\s*[0-9A-Za-z/]+)*)",
    re.IGNORECASE,
)

# More permissive survey fallback: standalone like 123/4A near survey context
SURVEY_FALLBACK_REGEX = re.compile(r"\b([0-9]{1,4}/[0-9]{1,4}[A-Za-z]{0,2}(?:/[0-9]{1,3})?)\b")

# Khata number: similar but often larger
KHATA_REGEX = re.compile(
    rf"{_kw_pattern(KHATA_KEYWORDS)}\s*[:\-.]?\s*([0-9A-Za-z\/\-]{2,20})",
    re.IGNORECASE,
)
KHATA_FALLBACK_REGEX = re.compile(r"\bKhata\b[^0-9A-Za-z]*([0-9A-Za-z\/\-]{2,20})", re.IGNORECASE)

# Area: number + unit, e.g. 2.5 Acre, 10 Gunta, 0.5 Hectare, 1200 sq ft
AREA_UNIT_ALTERNATION = r"acre|acres|ac|acr|gunta|guntas|gta|hectare|hectares|hec|ha|cent|cents|sq\s*ft|sqft|bigha|bighas|guntha|gunthas|are|ares"
AREA_REGEX = re.compile(
    rf"{_kw_pattern(AREA_KEYWORDS)}\s*[:\-.]?\s*([0-9]+(?:\.[0-9]+)?)\s*({AREA_UNIT_ALTERNATION})?",
    re.IGNORECASE,
)
# Fallback: number + unit without keyword (e.g., "2.5 Acre" standalone)
AREA_FALLBACK_REGEX = re.compile(
    rf"\b([0-9]+(?:\.[0-9]+)?)\s*({AREA_UNIT_ALTERNATION})\b",
    re.IGNORECASE,
)

# Village: capture after keyword
VILLAGE_REGEX = re.compile(
    rf"{_kw_pattern(VILLAGE_KEYWORDS)}\s*[:\-.]?\s*([A-Za-z][A-Za-z\s\-\.']{{2,40}})",
    re.IGNORECASE,
)

TALUK_REGEX = re.compile(
    rf"{_kw_pattern(TALUK_KEYWORDS)}\s*[:\-.]?\s*([A-Za-z][A-Za-z\s\-\.']{{2,40}})",
    re.IGNORECASE,
)

DISTRICT_REGEX = re.compile(
    rf"{_kw_pattern(DISTRICT_KEYWORDS)}\s*[:\-.]?\s*([A-Za-z][A-Za-z\s\-\.']{{2,40}})",
    re.IGNORECASE,
)

STATE_REGEX = re.compile(
    rf"{_kw_pattern(STATE_KEYWORDS)}\s*[:\-.]?\s*([A-Za-z][A-Za-z\s\-\.']{{2,30}})",
    re.IGNORECASE,
)

# Mutation number
MUTATION_REGEX = re.compile(
    rf"{_kw_pattern(MUTATION_KEYWORDS)}\s*[:\-.]?\s*([0-9A-Za-z\/\-]{{2,20}})",
    re.IGNORECASE,
)

# Mutation date: DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY, YYYY-MM-DD
MUTATION_DATE_REGEX = re.compile(
    r"\b(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\d{4}[\/\-\.]\d{1,2}[\/\-\.]\d{1,2})\b"
)
# With keyword
MUTATION_DATE_KW_REGEX = re.compile(
    rf"(?:mutation\s*date|date\s*of\s*mutation|mut\s*date)[\s:]*(\d{{1,2}}[\/\-\.]\d{{1,2}}[\/\-\.]\d{{2,4}})",
    re.IGNORECASE,
)

# Land type: dictionary matching
LAND_TYPE_REGEX = re.compile(
    r"\b(" + "|".join([re.escape(t) for t in sorted(LAND_TYPES, key=len, reverse=True)]) + r")\b",
    re.IGNORECASE,
)

# Owner name: after Owner: capture 2-4 capitalized words or with titles
OWNER_REGEX = re.compile(
    r"(?:owner|pattedar|holder|name|applicant)\s*[:\-.]?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})",
    re.IGNORECASE,
)
# Fallback owner: S/O, D/O, W/O patterns
OWNER_REL_REGEX = re.compile(
    r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\s*(?:S\/O|D\/O|W\/O|C\/O)\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})",
    re.IGNORECASE,
)
# More permissive: two capitalized words
OWNER_SIMPLE_REGEX = re.compile(r"\b([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b")

# For NLP light: use this to validate owner names (at least 2 words, no digits)
