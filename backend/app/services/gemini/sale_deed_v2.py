"""Sale Deed (sealed / registered format) — variant 2 extraction.

This module handles the SECOND sale-deed layout, which is structurally
different from the first sale-deed pattern already implemented in
`gemini_client._mock_gemini_extraction`. That first pattern is left untouched.

Layout markers of variant 2 (registered sub-registrar deed):

- Execution clause:  "THIS DEED OF SALE is made and executed on this
  11th day of January 2016 at Belagavi."
- Numbered party list under "BETWEEN:" where every party carries
  "Age: NN years, Occ: <occupation>, R/o: <address>"
- Purchaser under "AND:" with the same Age/Occ/R/o triplet
- Party designations: {Hereinafter referred to as the "SELLERS/VENDORS" ...}
  of the FIRST PART / "PURCHASER" ... of the SECOND PART
- Parcel identified by CTS No. (not sy.no / r.s. no)
- "situated at <locality>, <village>, <city>" locality chain
- "within the limits of Corporation of City of <city>" and
  "within the jurisdiction of Sub-Registrar, <city>"
- Bounded as: "To the East : ... / To the West : ... / To the North : ... /
  To the South : ..."
- "SCHEDULE OF PAYMENT" table of pay orders
- Stamp-paper header: "Sheet of Document No 14178 Contains #19 Sheets"
- Title chain: "registered Sale Deed No. 4793 dated 22/01/1969"
- "Total stamp duty paid Rs." and "The 1% TDS has been paid by the Sellers/Vendors"

All values are extracted as verbatim substrings of the OCR text wherever
possible, so the anti-hallucination contract (value must be traceable to
OCR) is preserved. Fields not present are returned with value None,
confidence 0.0 and status MISSING.
"""

import re
from typing import Any, Dict, List, Optional

SALE_DEED_V2_DOC_TYPE = "SALE_DEED"
SALE_DEED_V2_VARIANT = "sealed_registered"

# Markers unique to the sealed/registered layout. None of these appear in the
# first sale-deed pattern, whose parties are written as "MR. <name>, PAN <id>"
# and whose parcel is identified by sy.no / r.s. no.
_DEFINITIVE_MARKERS = [
    r"within\s+the\s+limits\s+of\s+(?:the\s+)?Corporation\s+of\s+City\s+of",
    r"\d{1,2}\s*[\.\]]\s*[\W_]{0,3}(?:SMT|SHRI|Smt|Shri|Mr|Mrs|Dr)\b[^\n]{0,140}?Age\s*:\s*(?:\d{1,3}|Major)",
    r"\{Hereinafter\s+referred\s+to\s+as\s+the\s+\"SELLERS?/VENDORS?\"",
]

# Markers that corroborate the layout. Two or more are required. Markers that
# also occur in the first pattern ("Sub-Registrar", "IN WITNESS WHEREOF" and
# "THIS DEED OF SALE is made and executed on this ...") are deliberately left
# out, otherwise a first-pattern deed would be misrouted.
_SUPPORTING_MARKERS = [
    r"Schedule\s+of\s+Payment",
    r"SCHEDULE\s+PROPERTY|Schedule\s+Property",
    r"Contains\s+#?\s*\d{1,3}\s*Sheets",
    r"[Tt]otal\s+stamp\s+duty\s+paid",
    r"\bOcc\s*:",
    r"\bR/o\s*[:\.]",
    r"Sellers/Vendors",
    r"of\s+the\s+SECOND\s+PART",
    r"\{Hereinafter\s+referred\s+to\s+as\s+the",
]

SALE_DEED_V2_FIELDS: List[Dict[str, str]] = [
    {"name": "document_number", "description": "Stamp-paper / registered document number, e.g. from 'Sheet of Document No 14178'"},
    {"name": "document_sheet_count", "description": "Total sheet count of the registered document, e.g. from 'Contains #19 Sheets'"},
    {"name": "registration_office", "description": "Sub-Registrar office where registered, e.g. 'Belagavi'"},
    {"name": "execution_date", "description": "Date of execution exactly as written, e.g. '11th day of January 2016'"},
    {"name": "place_of_execution", "description": "Place of execution from the execution clause, e.g. 'Belagavi'"},
    {"name": "transaction_type", "description": "Nature of conveyance from 'by way of <X>', e.g. 'Sale'"},
    {"name": "vendor_names", "description": "All sellers named in the BETWEEN list, in order, separated by ', '"},
    {"name": "vendor_count", "description": "Number of sellers/vendors"},
    {"name": "vendor_details", "description": "Each seller with Age, Occupation and R/o as written"},
    {"name": "purchaser_name", "description": "Purchaser name from the AND clause"},
    {"name": "purchaser_age", "description": "Purchaser age or 'Major'"},
    {"name": "purchaser_occupation", "description": "Purchaser occupation"},
    {"name": "purchaser_address", "description": "Purchaser residence (R/o)"},
    {"name": "first_party_designation", "description": "Designation of sellers in the deed, e.g. 'SELLERS/VENDORS'"},
    {"name": "second_party_designation", "description": "Designation of purchaser in the deed, e.g. 'PURCHASER'"},
    {"name": "cts_number", "description": "CTS parcel number, e.g. '2537/A'"},
    {"name": "survey_number", "description": "Survey number when stated (often absent in this format; null if not present)"},
    {"name": "property_type", "description": "Nature of property, e.g. 'Old Residential House and open space'"},
    {"name": "area", "description": "Area measurement of the schedule property"},
    {"name": "area_dimensions", "description": "East-West and North-South dimensions when stated"},
    {"name": "locality", "description": "Locality / galli from the 'situated at' chain, e.g. 'Mirapur Galli'"},
    {"name": "village", "description": "Village from the 'situated at' chain, e.g. 'Shahapur'"},
    {"name": "taluk", "description": "Taluk / city from the 'situated at' chain, e.g. 'Belagavi'"},
    {"name": "district", "description": "District / city from the 'situated at' chain, e.g. 'Belagavi'"},
    {"name": "municipal_limits", "description": "Municipal body from 'within the limits of ...'"},
    {"name": "appurtenances", "description": "Appurtenances granted with the property, e.g. 'along with a well therein'"},
    {"name": "title_chain_reference", "description": "Prior registered document establishing title, e.g. 'Sale Deed No. 4793 dated 22/01/1969'"},
    {"name": "schedule_boundaries", "description": "Full four-directional boundary description of the schedule property"},
    {"name": "boundary_east", "description": "Eastern boundary"},
    {"name": "boundary_west", "description": "Western boundary"},
    {"name": "boundary_north", "description": "Northern boundary"},
    {"name": "boundary_south", "description": "Southern boundary"},
    {"name": "sale_consideration_amount", "description": "Sale consideration in figures, e.g. '60,00,000/-'"},
    {"name": "sale_consideration_in_words", "description": "Sale consideration in words, e.g. 'Sixty Lakhs'"},
    {"name": "schedule_of_payment", "description": "Schedule of payment pay-order table as written"},
    {"name": "schedule_of_payment_count", "description": "Number of pay-order rows in the schedule of payment"},
    {"name": "stamp_duty_amount", "description": "Stamp duty as recorded on the stamp paper, e.g. 'Total stamp duty paid Rs.'"},
    {"name": "tds_status", "description": "TDS statement as written, e.g. 'The 1% TDS has been paid by the Sellers/Vendors'"},
    {"name": "expenses_borne_by", "description": "Party bearing stamp duty, registration, writing and other expenses"},
    {"name": "possession_delivered", "description": "Possession handover clause as written"},
]

SALE_DEED_V2_FIELD_NAMES = [f["name"] for f in SALE_DEED_V2_FIELDS]

_PARTY_TITLE = r"(?:SMT|SHRI|Smt|Shri|Mr|Mrs|Miss|Dr|M/S|M/s)"
_PARTY_ENTRY_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:\d{1,2}\s*[\.\]]\s*[\W_]{0,3})" + _PARTY_TITLE + r"\.?[ \t]*(?P<entry>.+?)"
    r"(?=(?:\n[ \t]*\d{1,2}\s*[\.\]]\s*[\W_]{0,3}" + _PARTY_TITLE + r"\b)|(?:\{?\s*Hereinafter)|$)",
    re.IGNORECASE | re.DOTALL,
)
_BETWEEN_RE = re.compile(
    r"\bBETWEE*N\s*:\s*(?P<body>.+?)(?:\{\s*)?Hereinafter\s*,?\s*(?:referred\s+to\s+as\s+the\s+[\"']?(?:SELLERS?|VENDORS?)|called\s+the\s+[\"']?(?:SELLERS?|VENDORS?))",
    re.IGNORECASE | re.DOTALL,
)
_PURCHASER_RE = re.compile(
    r"\bAND\s*:\s*(?P<body>.+?)(?:\{\s*)?Hereinafter\s*,?\s*(?:(?:Jointly\s+)?referred\s+to\s+as\s+the\s+[\"']?(?:PURCHASERS?|BUYERS?)|called\s+the\s+[\"']?(?:PURCHASERS?|BUYERS?))",
    re.IGNORECASE | re.DOTALL,
)
_LOCATIONS_RE = re.compile(
    r"situated\s+at\s+(?P<chain>[A-Za-z0-9][^.\n]{3,160}?)"
    r"(?=\n|\s+within\s+the\s+limits\s+of\s+|\s+and\s+within\s+the\s+|\s+which\s+is\s+fully|"
    r"\s+as\s+per\s+CTS\b|\s+and\s+bounded\s+as\b)",
    re.IGNORECASE,
)
_BOUNDARY_RE = re.compile(
    r"(?:To\s*the|Towards)\s*East\s*:(?P<block>.+?(?:To\s*the|Towards)\s*South\s*:.*?)(?=\n\s*(?:The\s+said|IN\s+WITNESS|NOW\s+THIS)|\Z)",
    re.IGNORECASE | re.DOTALL,
)
_AREA_RE = re.compile(
    r"measuring\s+(?:in\s+all\s+)?([0-9]+(?:\.[0-9]+)?)\s*,?\s*"
    r"((?:Sq\.?\s*)?(?:mtrs?|mts?|sq\.?\s*fts?|sq\.?\s*yards?|sq\.?\s*yd|sq\.?\s*ft))",
    re.IGNORECASE,
)

_UNIT_CANON = {
    "mtr": "sq_mtrs",
    "mtrs": "sq_mtrs",
    "mt": "sq_mtrs",
    "mts": "sq_mtrs",
    "sq mtrs": "sq_mtrs",
    "sq. mtrs": "sq_mtrs",
    "sq mtr": "sq_mtrs",
    "sq. mtr": "sq_mtrs",
    "sq.fts": "sq_ft",
    "sq.fts.": "sq_ft",
    "sqfts": "sq_ft",
    "sq.ft": "sq_ft",
    "sq.ft.": "sq_ft",
    "sq ft": "sq_ft",
    "sq ft.": "sq_ft",
    "sq. ft": "sq_ft",
    "sq. ft.": "sq_ft",
    "sq.yards": "sq_yd",
    "sq.yds": "sq_yd",
    "sq.yards.": "sq_yd",
    "sq.yds.": "sq_yd",
    "sq. yd": "sq_yd",
    "sq yd": "sq_yd",
}


def _canon_unit(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    key = re.sub(r"\s+", " ", raw.strip().lower().replace(",", ""))
    key = key.replace("sq.", "sq").replace("sq ", "sq ")
    if key in _UNIT_CANON:
        return _UNIT_CANON[key]
    collapsed = key.replace(" ", "")
    for candidate, canon in _UNIT_CANON.items():
        if candidate.replace(" ", "") == collapsed:
            return canon
    return key or None


def _collapse(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _strip_edge_punct(value: str) -> str:
    return value.strip().strip(",;:. \t")


def detect_sale_deed_v2(text: str) -> bool:
    """True when OCR text matches the sealed/registered sale-deed layout."""
    if not text:
        return False
    for marker in _DEFINITIVE_MARKERS:
        if re.search(marker, text, re.IGNORECASE):
            return True
    supporting = sum(1 for marker in _SUPPORTING_MARKERS if re.search(marker, text, re.IGNORECASE))
    return supporting >= 2


def sale_deed_v2_prompt_block() -> str:
    """Prompt section describing the variant-2 field contract for Gemini."""
    lines = [
        "- SALE_DEED_VARIANT2 (sealed/registered sub-registrar deed, use when the text shows a "
        "numbered BETWEEN party list with 'Age:/Occ:/R/o:', 'THIS DEED OF SALE is made and executed "
        "on this ... at ...', 'within the limits of Corporation of City of ...', 'Sub-Registrar', "
        "'Sellers/Vendors' of the FIRST PART and 'PURCHASER' of the SECOND PART):",
    ]
    for field in SALE_DEED_V2_FIELDS:
        lines.append(f"    - {field['name']}: {field['description']}")
    lines.append(
        "  Variant-2 rules: the parcel identifier is CTS No. (survey_number is usually absent and "
        "must be null, not inferred). Area may be in Sq. Mtrs or Sq. Fts — keep the stated unit. "
        "The BETWEEN list contains multiple sellers: put every seller name in vendor_names and the "
        "count in vendor_count. Copy boundary directions and payment tables verbatim. "
        "Never derive a field that the text does not state."
    )
    return "\n".join(lines)


def _find_block(blocks: List[Dict[str, Any]], needle: str) -> Optional[Dict[str, Any]]:
    needle_l = needle.lower()
    for block in blocks:
        if needle_l in (block.get("text") or "").lower():
            return block
    return None


def _page_of(block: Optional[Dict[str, Any]]) -> Optional[int]:
    if not block:
        return None
    if "page_number" in block:
        return block.get("page_number")
    return block.get("page")


def _split_locations(chain: str) -> Dict[str, str]:
    parts = [_strip_edge_punct(p) for p in chain.split(",")]
    parts = [p for p in parts if p]
    out: Dict[str, str] = {}
    if not parts:
        return out
    out["locality"] = parts[0]
    if len(parts) == 1:
        return out
    last = parts[-1].split()
    out["district"] = last[-1]
    if len(last) > 1:
        out["taluk"] = " ".join(last[:-1])
    else:
        out["taluk"] = last[-1]
    if len(parts) > 2:
        out["village"] = ", ".join(parts[1:-1])
    return out


def _party_entries(block_body: str) -> List[str]:
    return [_collapse(m.group("entry")) for m in _PARTY_ENTRY_RE.finditer(block_body)]


def _split_party(entry: str) -> Dict[str, Optional[str]]:
    age = re.search(r",?\s*Age\s*:\s*([^\s,]+(?:\s+\d{1,3})?)", entry, re.IGNORECASE)
    occ = re.search(r"Occ\s*:\s*([^,]+?)(?:\s*,?\s*R/o\s*[:\.]|\s*$)", entry, re.IGNORECASE)
    ro = re.search(r"R/o\s*[:\.]\s*(.+?)\s*$", entry, re.IGNORECASE)
    head = re.split(r",?\s*Age\s*:", entry, maxsplit=1, flags=re.IGNORECASE)[0]
    return {
        "name": _strip_edge_punct(head) or None,
        "age": _strip_edge_punct(age.group(1)) if age else None,
        "occupation": _strip_edge_punct(occ.group(1)) if occ else None,
        "address": _strip_edge_punct(ro.group(1)) if ro else None,
    }


class _FieldBuilder:
    def __init__(self, text: str, blocks: List[Dict[str, Any]]):
        self.text = text
        self.blocks = blocks

    def add(self, name: str, patterns, unit: Optional[str] = None, group: int = 1) -> Dict[str, Any]:
        if isinstance(patterns, str):
            patterns = [patterns]
        raw: Optional[str] = None
        for pattern in patterns:
            match = re.search(pattern, self.text, re.IGNORECASE | re.DOTALL)
            if not match:
                continue
            try:
                candidate = match.group(group)
            except (IndexError, re.error):
                candidate = match.group(0)
            if candidate is None:
                continue
            candidate = _collapse(candidate)
            if candidate:
                raw = candidate
                break
        if raw is None:
            return {
                "name": name,
                "value": None,
                "confidence": 0.0,
                "status": "MISSING",
                "page": None,
                "evidence": None,
                "source_block_ids": [],
            }
        block = _find_block(self.blocks, raw)
        confidence = 0.93 if block and (block.get("confidence") or 0) > 0.8 else 0.8
        return {
            "name": name,
            "value": raw,
            "confidence": confidence,
            "status": "EXTRACTED",
            "page": _page_of(block),
            "evidence": (block.get("text") if block else raw)[:300],
            "source_block_ids": [block.get("block_id")] if block and block.get("block_id") else [],
            "unit": unit,
        }

    def add_derived(self, name: str, value: Optional[str], unit: Optional[str] = None,
                    method: str = "rule") -> Dict[str, Any]:
        if value is None or value == "":
            return {
                "name": name,
                "value": None,
                "confidence": 0.0,
                "status": "MISSING",
                "page": None,
                "evidence": None,
                "source_block_ids": [],
            }
        block = _find_block(self.blocks, value)
        return {
            "name": name,
            "value": value,
            "confidence": 0.9 if block else 0.75,
            "status": "EXTRACTED",
            "page": _page_of(block),
            "evidence": (block.get("text") if block else value)[:300],
            "source_block_ids": [block.get("block_id")] if block and block.get("block_id") else [],
            "unit": unit,
        }


def extract_sale_deed_v2_fields(ocr_result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract the variant-2 field set from Sarvam OCR output."""
    text = ocr_result.get("concatenated_text") or ""
    blocks: List[Dict[str, Any]] = []
    for page in ocr_result.get("pages", []) or []:
        for block in page.get("blocks", []) or []:
            enriched = dict(block)
            enriched.setdefault("page_number", page.get("page_number"))
            blocks.append(enriched)
    if not blocks:
        blocks = [dict(block) for block in (ocr_result.get("all_boxes") or [])]

    builder = _FieldBuilder(text, blocks)
    add = builder.add
    derived = builder.add_derived

    fields: List[Dict[str, Any]] = [
        add("document_number", r"[Ss]heet\s+of\s+Document\s+No\s*\.{0,2}\s*\.?\s*([0-9]{1,6}(?:\s*/\s*[0-9]{1,6})?)"),
        add("document_sheet_count", r"[Cc]ontains\s+#?\s*(\d{1,3})\s*[Ss]heets"),
        add("registration_office", r"Sub-?Registrar\s*,?\s*([A-Za-z][A-Za-z\s]{2,30}?)(?=\s+and\b|\s*\.|\s*,|\s*$)"),
        add("execution_date", r"executed\s+on\s+this\s+(\d{1,2}.{0,8}?day\s+of\s+[A-Za-z]+\s*,?\s*\d{4})"),
        add("place_of_execution", r"executed\s+on\s+this\s+\d{1,2}.{0,8}?day\s+of\s+[A-Za-z]+\s*,?\s*\d{4}\s*at\s+([A-Za-z][A-Za-z\s]{2,30}?)(?=\s*\.|\s*,|\s*$)"),
        add("transaction_type", r"by\s+way\s+of\s+([A-Za-z]+)"),
    ]

    between = _BETWEEN_RE.search(text)
    vendor_entries = _party_entries(between.group("body")) if between else []
    vendor_names: List[str] = []
    for entry in vendor_entries:
        name = _split_party(entry)["name"]
        if name:
            vendor_names.append(name)
    fields.append(derived("vendor_names", ", ".join(vendor_names) or None))
    fields.append(derived("vendor_count", str(len(vendor_names)) if vendor_names else None))
    fields.append(derived("vendor_details", _collapse(between.group("body")) if between else None))

    purchaser_body = _PURCHASER_RE.search(text)
    purchaser_entry = ""
    if purchaser_body:
        entries = _party_entries(purchaser_body.group("body"))
        purchaser_entry = entries[0] if entries else _collapse(purchaser_body.group("body"))
    purchaser = _split_party(purchaser_entry) if purchaser_entry else {}
    fields.append(derived("purchaser_name", purchaser.get("name")))
    fields.append(derived("purchaser_age", purchaser.get("age")))
    fields.append(derived("purchaser_occupation", purchaser.get("occupation")))
    fields.append(derived("purchaser_address", purchaser.get("address")))

    fields.append(add("first_party_designation", r"referred\s+to\s+as\s+the\s+\"(SELLERS?/VENDORS?)\""))
    fields.append(add("second_party_designation", r"referred\s+to\s+as\s+the\s+\"(PURCHASER)\""))

    fields.append(add("cts_number", [
        r"CTS\s*\.?\s*No\s*\.{0,2}\s*\.?\s*([0-9]{1,6}\s*/\s*[0-9]{0,4}\s*[A-Za-z]{0,3})",
        r"CTS\s*\.?\s*No\s*\.{0,2}\s*\.?\s*([0-9]{1,6})",
    ]))
    fields.append(add("survey_number", [
        r"[Ss]y\s*\.?\s*No\s*\.?\s*([0-9]+(?:\s*/\s*[0-9A-Za-z]+)+)",
    ]))
    fields.append(add("property_type", [
        r"CTS\s*\.?\s*No\s*\.{0,2}\s*\.?\s*[0-9]{1,6}\s*/\s*[0-9]{0,4}\s*[A-Za-z]{0,3}\s+"
        r"([A-Za-z][A-Za-z\s\-]{4,60}?)\s+measuring",
    ]))

    area_match = _AREA_RE.search(text)
    if area_match:
        fields.append({
            "name": "area",
            "value": _collapse(area_match.group(1)),
            "confidence": 0.9,
            "status": "EXTRACTED",
            "page": None,
            "evidence": _collapse(area_match.group(0))[:300],
            "source_block_ids": [],
            "unit": _canon_unit(area_match.group(2)),
        })
    else:
        fields.append({"name": "area", "value": None, "confidence": 0.0, "status": "MISSING",
                       "page": None, "evidence": None, "source_block_ids": [], "unit": None})

    fields.append(add("area_dimensions", [
        r"(East\s*-?\s*West\s*[:\-]?\s*[\d\.'\"]+)\s*and\s*(North\s*-?\s*South\s*[:\-]?\s*[\d\.'\"]+)",
    ], group=0))

    locations = _LOCATIONS_RE.search(text)
    chain_parts = _split_locations(_collapse(locations.group("chain"))) if locations else {}
    fields.append(derived("locality", chain_parts.get("locality")))
    fields.append(derived("village", chain_parts.get("village")))
    fields.append(derived("taluk", chain_parts.get("taluk")))
    fields.append(derived("district", chain_parts.get("district")))

    fields.append(add("municipal_limits", [
        r"within\s+the\s+limits\s+of\s+(?:the\s+)?(Corporation\s+of\s+City\s+of\s+[A-Za-z]+)",
        r"within\s+the\s+limits\s+of\s+(?:the\s+)?([A-Za-z][A-Za-z\s]{4,60}?)(?=\s*,|\s+and\b)",
    ]))
    fields.append(add("appurtenances", [
        r"(along\s+with\s+a\s+well\s+therein)",
    ]))
    fields.append(add("title_chain_reference", [
        r"(Sale\s*Deed\s*No\s*\.{0,2}\s*[0-9]+\s*dated\s*[0-9]{1,2}\s*[/.\-]\s*[0-9]{1,2}\s*[/.\-]\s*[0-9]{2,4})",
        r"((?:a\s+)?registered\s+Sale\s*Deed\s*No\s*\.{0,2}\s*[0-9]+\s*dated\s*[0-9]{1,2}\s*[/.\-]\s*[0-9]{1,2}\s*[/.\-]\s*[0-9]{2,4})",
    ]))

    boundary = _BOUNDARY_RE.search(text)
    boundary_block = _collapse(boundary.group(0)) if boundary else None
    fields.append(derived("schedule_boundaries", boundary_block))
    for name, direction in (("boundary_east", "East"), ("boundary_west", "West"),
                            ("boundary_north", "North"), ("boundary_south", "South")):
        fields.append(add(name, r"(?:To\s*the|Towards)\s*" + direction + r"\s*:\s*([^\n]+)"))

    fields.append(add("sale_consideration_amount", [
        r"sale\s+consideration\s+of\s+R[s\.]*\.?\s*([0-9][0-9,\.]*(?:\s*/\s*-)?|\b[0-9][0-9,\.\=\-]*)",
        r"R[s\.]*\.?\s*([0-9][0-9,]{3,}(?:\s*/\s*-)?)",
    ]))
    fields.append(add("sale_consideration_in_words", [
        r"[\[\(]\s*Rupees\s+([A-Za-z][A-Za-z\s\-]{2,60}?)\s+only\s*[\]\)]",
    ]))

    payment_table = re.search(r"(<table>.*?</table>)", text, re.IGNORECASE | re.DOTALL)
    fields.append(derived("schedule_of_payment", _collapse(payment_table.group(1)) if payment_table else None))
    row_count = len(re.findall(r"<tr>", payment_table.group(1), re.IGNORECASE)) - 1 if payment_table else 0
    fields.append(derived("schedule_of_payment_count", str(row_count) if row_count > 0 else None))

    fields.append(add("stamp_duty_amount", [
        r"([Tt]otal\s+stamp\s+duty\s+paid\s*Rs\s*\.?\s*[0-9,]*)",
        r"([Tt]otal\s+stamp\s+duty\s+paid)",
    ]))
    fields.append(add("tds_status", [
        r"(The\s+1\s*%\s*TDS\s+has\s+been\s+paid\s+by\s+the\s+Sellers?/Vendors?)",
        r"(TDS\s+has\s+been\s+paid[^\n.]{0,80})",
    ]))
    fields.append(add("expenses_borne_by", [
        r"(?:expenses|charges)[^.]{0,240}?are\s+borne\s+by\s+the\s+([A-Za-z]+)\s+only",
    ]))
    fields.append(add("possession_delivered", [
        r"(put\s+the\s+Purchaser\s+in\s+actual\s+physical\s+possession\s+of\s+the\s+Schedule\s+Property)",
    ]))

    for field in fields:
        if field.get("value") is None:
            field["status"] = "MISSING"
            field["confidence"] = 0.0
        if field.get("unit") is None:
            field.pop("unit", None)
    return fields
