"""Tests for the sealed/registered sale-deed variant (sale deed 2).

Covers:
- variant detection (variant 2 positive, variant 1 negative)
- field extraction for the variant-2 field set
- regression guard: the existing first sale-deed pattern is untouched
- the variant-2 prompt block is added to Gemini without altering the first one
"""

import re

import pytest

from app.services.gemini.gemini_client import (
    _build_user_prompt,
    _mock_gemini_extraction,
)
from app.services.gemini.sale_deed_v2 import (
    SALE_DEED_V2_FIELD_NAMES,
    detect_sale_deed_v2,
    extract_sale_deed_v2_fields,
    sale_deed_v2_prompt_block,
)

SALE_DEED_V2_TEXT = """1 Sheet of Document No 14178 Contains #19 Sheets
THIS DEED OF SALE is made and executed on this 11th day of January 2016 at Belagavi.
BETWEEN:
1. SMT.PRABHAVATI@SUNANDA W/o VAMANRAO JAHAGIRDAR, Age: 70 years, Occ: Housewife, R/o: Belgavi.
2. SMT. RAJANI W/o SHAMRAO KULKARNI, Age: 68 years, Occ: Housewife, R/o: Pune.
{Hereinafter referred to as the "SELLERS/VENDORS", which expression shall, unless it be
repugnant to the context or meaning thereof, mean and include her respective heirs,
executors, assigns and successors-in-interest} of the FIRST PART;
AND:
1. SHRI. ROHIT S/o SURESH PORWAL, Age: 31 years, Occ: Business, R/o: H. No. 1808,
Pipe Line Road, Vijaya Nagar, Belagavi.
{Hereinafter referred to as the "PURCHASER", which expression shall, unless it be
repugnant to the context or meaning thereof, mean and include her respective heirs,
executors, assigns and successors-in-interest} of the SECOND PART;
WHEREAS the Sellers is the full and absolute owner of the property bearing CTS No. 2537/A
measuring 256.69 Sq. Mtrs as per the CTS Records situated at Mirapur Galli, Shahapur, Belagavi
The Sellers has purchased the said property under a registered Sale Deed No. 4793 dated 22/01/1969.
NOW THIS DEED OF SALE WITNESSETH AS UNDER:
BY THIS DEED OF SALE the said Sellers/Vendors hereby convey transfer and assign unto the
Purchaser by way of Sale, all the right, title, interest, property claims and demands
whatsoever of the said Sellers into and upon the Schedule Property for a sale
consideration of Rs. 60,00,000/- (Rupees Sixty Lakhs only).
and the detail of payment made by the purchaser is mentioned hereunder in Schedule of Payment
SCHEDULE OF PAYMENT
1. That the purchaser has paid Rs. 60,00,000/- (Rupees Sixty Lakhs only) to the Sellers as under: -
<table><tr><td>Pay Order No.</td><td>Date</td><td>Drawn on</td><td>Amount</td><td>Names</td></tr><tr><td>113459</td><td>11.01.2016</td><td>ICICI Bank</td><td>Rs. 8,57,142/-</td><td>Sunanda Vamanrao Jahagirdar</td></tr><tr><td>740196</td><td>11.01.2016</td><td>ICICI Bank</td><td>Rs. 8,57,142/-</td><td>Rajani Shyam Kulkarni</td></tr></table>
All the expenses of this transaction such as Stamp Duty, Registration Charges, Writing Charges
and all such other expenses which are necessary for execution and Registration of Sale Deed
are borne by the Purchaser only.
SCHEDULE PROPERTY
ALL the piece and parcel of CTS No. 2537/A Old Residential House and open space measuring in
all measuring 256.69 Sq. Mtrs., as per CTS Records situated at Mirapur Galli, Shahapur,
Belagavi within the limits of Corporation of City of Belagavi and within the jurisdiction
of Sub-Registrar, Belagavi and bounded as under: -
To the East : CTS No. 2537/B Property of Rohit Suresh Porwal
To the West : CTS Property
To the North : 80' Mahatma Fule Road
To the South : Road
IN WITNESS WHEREOF the Sellers/Vendors and Purchaser have subscribed their respective
signatures unto this deed the day, the month and the year first above mentioned at Belagavi.
The said Schedule Property is granted along with a well therein and all appurtenances.
That the Stamp Duty is paid on the consideration amount of Rs. 60,00,000/- by the purchaser.
The 1% TDS has been paid by the Sellers/Vendors as required under law.
"""

SALE_DEED_V1_TEXT = """THIS DEED OF SALE is made and executed on this the 1st day of January 2016 at Belagavi.
This deed of sale is made between MR. Ramesh Kumar S/o Shyam Kumar, PAN ABCDE1234F
and M/s Skyline Builders Private Limited, a company registered under the Companies Act,
bearing sy.no. 45/2B corresponding to khata no. 88/1, admeasuring 1200 sq. yds.,
situated at Rampur village, Mysore taluk, Mysore district, bounded as under:
to the east is the property of Mr. Kumar
to the south is the main road
Document no. 556/2016
"""

VARIANT_1_FIELD_NAMES = [
    "vendor_name",
    "purchaser_name",
    "sale_consideration_amount",
    "survey_number",
    "cts_number",
    "village",
    "taluk",
    "district",
    "area",
    "schedule_boundaries",
    "document_number",
    "execution_date",
]


def _ocr(text: str) -> dict:
    return {
        "page_count": 1,
        "total_blocks": 1,
        "pages": [{
            "page_number": 1,
            "block_count": 1,
            "page_confidence": 0.95,
            "blocks": [{
                "block_id": "block_1_0",
                "text": text,
                "bbox": [0, 0, 10, 10],
                "confidence": 0.95,
            }],
        }],
        "all_boxes": [],
        "concatenated_text": text,
    }


def _by_name(fields):
    return {f["name"]: f for f in fields}


# --- detection -----------------------------------------------------------

def test_detects_variant_2_layout():
    assert detect_sale_deed_v2(SALE_DEED_V2_TEXT) is True


def test_does_not_detect_variant_1_layout():
    assert detect_sale_deed_v2(SALE_DEED_V1_TEXT) is False


def test_detect_handles_empty_and_noise():
    assert detect_sale_deed_v2("") is False
    assert detect_sale_deed_v2("Random scanned page with no deed text") is False


def test_shared_sentence_alone_is_not_enough_to_switch_variant():
    # "THIS DEED OF SALE is made and executed on this" and "Sub-Registrar" also
    # occur in the first pattern, so neither may flip the variant on its own.
    partial = (
        "THIS DEED OF SALE is made and executed on this the 4th day of May 2019 at Belgaum. "
        "Registered at the office of the Sub-Registrar, Belgaum."
    )
    assert detect_sale_deed_v2(partial) is False


# --- field extraction ----------------------------------------------------

def test_variant_2_field_set_is_returned_in_schema_order():
    fields = extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT))
    assert [f["name"] for f in fields] == SALE_DEED_V2_FIELD_NAMES


@pytest.mark.parametrize(
    "name,expected",
    [
        ("document_number", "14178"),
        ("document_sheet_count", "19"),
        ("registration_office", "Belagavi"),
        ("execution_date", "11th day of January 2016"),
        ("place_of_execution", "Belagavi"),
        ("transaction_type", "Sale"),
        ("vendor_count", "2"),
        ("purchaser_name", "ROHIT S/o SURESH PORWAL"),
        ("purchaser_age", "31"),
        ("purchaser_occupation", "Business"),
        ("cts_number", "2537/A"),
        ("property_type", "Old Residential House and open space"),
        ("area", "256.69"),
        ("locality", "Mirapur Galli"),
        ("village", "Shahapur"),
        ("district", "Belagavi"),
        ("municipal_limits", "Corporation of City of Belagavi"),
        ("appurtenances", "along with a well therein"),
        ("title_chain_reference", "Sale Deed No. 4793 dated 22/01/1969"),
        ("boundary_east", "CTS No. 2537/B Property of Rohit Suresh Porwal"),
        ("boundary_west", "CTS Property"),
        ("boundary_north", "80' Mahatma Fule Road"),
        ("boundary_south", "Road"),
        ("sale_consideration_amount", "60,00,000/-"),
        ("sale_consideration_in_words", "Sixty Lakhs"),
        ("tds_status", "The 1% TDS has been paid by the Sellers/Vendors"),
        ("expenses_borne_by", "Purchaser"),
        ("schedule_of_payment_count", "2"),
        ("first_party_designation", "SELLERS/VENDORS"),
        ("second_party_designation", "PURCHASER"),
    ],
)
def test_variant_2_field_values(name, expected):
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)))
    assert fields[name]["value"] == expected


def test_area_unit_is_preserved():
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)))
    assert fields["area"]["unit"] == "sq_mtrs"


def test_all_vendor_names_captured_in_order():
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)))
    names = [n.strip() for n in fields["vendor_names"]["value"].split(",")]
    assert names == [
        "PRABHAVATI@SUNANDA W/o VAMANRAO JAHAGIRDAR",
        "RAJANI W/o SHAMRAO KULKARNI",
    ]


def test_survey_number_is_null_not_inferred():
    # This layout identifies the parcel by CTS No.; survey_number must stay null.
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)))
    assert fields["survey_number"]["value"] is None
    assert fields["survey_number"]["status"] == "MISSING"
    assert fields["survey_number"]["confidence"] == 0.0


def test_values_are_traceable_to_ocr_text():
    """Every scalar value must be recoverable from the OCR text."""
    text_norm = re.sub(r"\s+", "", SALE_DEED_V2_TEXT)
    for field in extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)):
        if field["value"] is None or field["name"] in ("vendor_names", "vendor_count"):
            continue
        value_norm = re.sub(r"\s+", "", str(field["value"]))
        assert value_norm in text_norm, f"{field['name']} is not traceable to OCR"


def test_each_vendor_name_is_traceable_to_ocr_text():
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)))
    for name in fields["vendor_names"]["value"].split(","):
        assert re.sub(r"\s+", "", name.strip()) in re.sub(r"\s+", "", SALE_DEED_V2_TEXT)


def test_missing_field_is_null_with_zero_confidence():
    text = SALE_DEED_V2_TEXT.replace(
        "The 1% TDS has been paid by the Sellers/Vendors as required under law.", ""
    )
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(text)))
    assert fields["tds_status"]["value"] is None
    assert fields["tds_status"]["status"] == "MISSING"
    assert fields["tds_status"]["confidence"] == 0.0
    assert fields["tds_status"]["evidence"] is None


def test_empty_ocr_yields_all_fields_missing():
    fields = extract_sale_deed_v2_fields(_ocr(""))
    assert fields
    for field in fields:
        assert field["value"] is None
        assert field["status"] == "MISSING"
        assert field["confidence"] == 0.0


def test_evidence_and_page_are_populated():
    fields = _by_name(extract_sale_deed_v2_fields(_ocr(SALE_DEED_V2_TEXT)))
    for name in ("cts_number", "purchaser_name", "municipal_limits"):
        assert fields[name]["page"] == 1
        assert fields[name]["source_block_ids"] == ["block_1_0"]
        assert fields[name]["evidence"]


# --- mock routing --------------------------------------------------------

def test_mock_routes_variant_2_to_the_new_field_set():
    result = _mock_gemini_extraction(_ocr(SALE_DEED_V2_TEXT))
    assert result["document_type"]["value"] == "SALE_DEED"
    assert [f["name"] for f in result["fields"]] == SALE_DEED_V2_FIELD_NAMES


def test_mock_keeps_variant_1_field_set_unchanged():
    """Regression guard for the pre-existing first sale-deed pattern."""
    result = _mock_gemini_extraction(_ocr(SALE_DEED_V1_TEXT))
    assert result["document_type"]["value"] == "SALE_DEED"
    names = [f["name"] for f in result["fields"]]
    assert names == VARIANT_1_FIELD_NAMES
    for field in result["fields"]:
        if field["value"] is None:
            assert field["status"] == "MISSING"
            assert field["confidence"] == 0.0


def test_mock_variant_1_still_extracts_its_known_fields():
    """The first pattern's behaviour must be bit-for-bit unchanged.

    Note the lowercase survey number: the pre-existing extractor searches the
    lower-cased OCR concatenation, so this asserts today's behaviour on purpose.
    """
    result = _mock_gemini_extraction(_ocr(SALE_DEED_V1_TEXT))
    fields = _by_name(result["fields"])
    assert fields["survey_number"]["value"] == "45/2b"
    assert fields["cts_number"]["value"] is None
    assert fields["document_number"]["value"] == "556/2016"
    assert "PURCHASER" not in [f["name"] for f in result["fields"]]


# --- prompt --------------------------------------------------------------

def test_prompt_keeps_first_sale_deed_field_line_verbatim():
    prompt = _build_user_prompt(_ocr(SALE_DEED_V2_TEXT))
    assert (
        "- SALE_DEED: vendor_name, purchaser_name, sale_consideration_amount, survey_number, "
        "cts_number, area, village, taluk, district, schedule_boundaries, execution_date, "
        "document_number" in prompt
    )


def test_prompt_includes_variant_2_field_contract():
    prompt = _build_user_prompt(_ocr(SALE_DEED_V2_TEXT))
    assert "SALE_DEED_VARIANT2" in prompt
    for name in SALE_DEED_V2_FIELD_NAMES:
        assert name in prompt


def test_prompt_block_mentions_cts_and_no_inference():
    block = sale_deed_v2_prompt_block()
    assert "CTS No." in block
    assert "must be null, not inferred" in block
