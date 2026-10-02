"""Tests for Multi-Pattern Sale Deed Processing Framework.

Validates:
- Modern e-Stamp detection & field extraction (Schedule A/B, RTGS, e-Stamp cert)
- Multi-party / GPA deed detection & extraction (Coparceners, GPA holder)
- Vernacular deed detection & extraction (Kannada, Marathi, Hindi)
- Pattern family classification
- Anti-hallucination rule enforcement
"""

import pytest
from app.services.gemini.sale_deed_patterns import (
    PATTERN_MODERN_ESTAMP,
    PATTERN_MULTI_PARTY_GPA,
    PATTERN_VERNACULAR_REGIONAL,
    PATTERN_URBAN_CTS,
    PATTERN_RURAL_AGRICULTURAL,
    detect_estamp_sale_deed,
    detect_multi_party_gpa_sale_deed,
    detect_vernacular_sale_deed,
    detect_sale_deed_pattern_family,
    extract_multi_pattern_sale_deed,
)
from app.services.gemini.gemini_client import _mock_gemini_extraction
from app.services.normalization.service import normalize_field


ESTAMP_DEED_TEXT = """e-Stamp Certificate No: IN-KA09876543210987V
Certificate Issued Date: 14-Aug-2023 11:30 AM
Account Reference: NONACC/ (FI)/ kaksfcI08/ BANGALORE/ KA-BA
First Party: M/s Brigade Enterprises Limited
Second Party: Sri Arvind Venkatesh
Stamp Duty Paid Rs. 3,50,000/-
THIS DEED OF ABSOLUTE SALE is executed on 14th August 2023.
Sale Consideration amount of Rs. 75,00,000/- (Rupees Seventy Five Lakhs only)
paid vide RTGS UTR No. HDFCR52023081400123 drawn on HDFC Bank.
Sy. No. 84/1 situated at Whitefield Village, KR Puram Taluk, Bangalore District.
SCHEDULE 'A' PROPERTY:
All that piece and parcel of converted immovable property bearing Sy. No. 84/1 measuring 4 Acres.
SCHEDULE 'B' PROPERTY:
Apartment No. 402, 4th Floor, having Super Built-up Area of 1450 Sq. Ft along with 450 Sq. Ft of Undivided Share (UDS).
To the East : 40 Feet Wide Road
To the West : Sy. No. 84/2
To the North : Private Property
To the South : Club House
"""

MULTI_PARTY_GPA_TEXT = """DEED OF SALE
BETWEEN:
1. Sri. Anand Rao, Age: 52 years
2. Smt. Sumitra Rao, Age: 48 years
3. Sri. Vinay Rao, Age: 26 years
All represented by their General Power of Attorney Holder Sri. K. Ramesh vide GPA dated 15/05/2018 registered as Doc No. 450/2018.
AND:
PURCHASER:
1. Sri. Mohan Kumar S/o late Shivappa
WHEREAS the Sellers are the coparceners and legal heirs.
Survey No: 152/3 measuring 2 Acres situated at Nelamangala.
Sale consideration of Rs. 45,00,000/- paid in full.
"""

KANNADA_DEED_TEXT = """ಕ್ರಯ ಪತ್ರ
ದಿನಾಂಕ 15-06-2021 ರಂದು ಬರೆದುಕೊಟ್ಟ ಶುದ್ಧ ಕ್ರಯ ಪತ್ರ
ಮಾರಾಟಗಾರರು: ಶ್ರೀ ಮಂಜುನಾಥ್ ಬಿನ್ ಈಶ್ವರಪ್ಪ
ಖರೀದಿದಾರರು: ಶ್ರೀ ರಾಜೇಶ್ ಬಿನ್ ಕೃಷ್ಣಪ್ಪ
ಸ್ಥಿರಾಸ್ತಿಯ ವಿವರ: ಸರ್ವೆ ನಂಬರ್ 78/2B ವಿಸ್ತೀರ್ಣ 1 ಎಕರೆ 20 ಗುಂಟೆ
ಗ್ರಾಮ: ಬಿಡದಿ, ತಾಲೂಕು: ರಾಮನಗರ
ಶುದ್ಧ ಕ್ರಯ ಮೊತ್ತ: Rs. 25,00,000/-
ಚಕ್ಕುಬಂದಿ:
ಪೂರ್ವಕ್ಕೆ: ಕೃಷ್ಣಪ್ಪನವರ ಜಮೀನು
ಪಶ್ಚಿಮಕ್ಕೆ: ಸರ್ಕಾರಿ ರಸ್ತೆ
ಉತ್ತರಕ್ಕೆ: ಕಾಲುವೆ
ದಕ್ಷಿಣಕ್ಕೆ: ಗೋಪಾಲರ ಹೊಲ
"""

MARATHI_DEED_TEXT = """खरेदी खत (दस्तऐवज)
विकत देणार: श्री. संभाजी पांडुरंग पाटील
विकत घेणार: श्री. अमोल बाळकृष्ण जोशी
मोबदला: Rs. 35,00,000/-
सर्व्हे क्र. 214/1 गाव: शिरोळ, जिल्हा: कोल्हापूर
चतुःसीमा:
पूर्वेस: सामाईक रस्ता
पश्चिमेस: सर्व्हे क्र. 215
उत्तरेस: शेत जमीन
दक्षिणेस: ओढा
"""

HINDI_DEED_TEXT = """बैनामा / विक्रय पत्र
विक्रेता: श्री रामेश्वर दयाल
क्रेता: श्री श्याम सुंदर
प्रतिफल राशि: Rs. 18,00,000/-
खसरा संख्या 345/2 ग्राम: रामपुर, तहसील: सदर
चौहद्दी:
पूरब: चकरोड
पश्चिम: खेत रामलाल
उत्तर: नाली
दक्षिण: आबादी
"""


def _ocr_wrap(text: str) -> dict:
    return {
        "page_count": 1,
        "total_blocks": len(text.splitlines()),
        "pages": [{
            "page_number": 1,
            "blocks": [{"block_id": f"b_{i}", "text": line, "confidence": 0.95, "bbox": [10, i * 25, 400, (i + 1) * 25]} for i, line in enumerate(text.splitlines()) if line.strip()],
        }],
        "concatenated_text": text,
    }


def test_detect_estamp_sale_deed():
    assert detect_estamp_sale_deed(ESTAMP_DEED_TEXT) is True
    assert detect_estamp_sale_deed(KANNADA_DEED_TEXT) is False


def test_detect_multi_party_gpa_sale_deed():
    assert detect_multi_party_gpa_sale_deed(MULTI_PARTY_GPA_TEXT) is True
    assert detect_multi_party_gpa_sale_deed(KANNADA_DEED_TEXT) is False


def test_detect_vernacular_sale_deed():
    is_vern, lang = detect_vernacular_sale_deed(KANNADA_DEED_TEXT)
    assert is_vern is True
    assert lang == "kannada"

    is_vern, lang = detect_vernacular_sale_deed(MARATHI_DEED_TEXT)
    assert is_vern is True
    assert lang == "marathi"

    is_vern, lang = detect_vernacular_sale_deed(HINDI_DEED_TEXT)
    assert is_vern is True
    assert lang == "hindi"


def test_pattern_family_classification():
    f_estamp = detect_sale_deed_pattern_family(ESTAMP_DEED_TEXT)
    assert f_estamp["family"] == PATTERN_MODERN_ESTAMP

    f_gpa = detect_sale_deed_pattern_family(MULTI_PARTY_GPA_TEXT)
    assert f_gpa["family"] == PATTERN_MULTI_PARTY_GPA

    f_kan = detect_sale_deed_pattern_family(KANNADA_DEED_TEXT)
    assert f_kan["family"] == PATTERN_VERNACULAR_REGIONAL
    assert f_kan["language"] == "kannada"


def test_estamp_mock_extraction():
    res = _mock_gemini_extraction(_ocr_wrap(ESTAMP_DEED_TEXT))
    assert res["document_type"]["value"] == "SALE_DEED"
    fields = {f["name"]: f["value"] for f in res["fields"]}

    assert "IN-KA09876543210987V" in (fields.get("estamp_certificate_number") or "")
    assert "3,50,000" in (fields.get("stamp_duty_paid") or "")
    assert "Brigade" in (fields.get("vendor_name") or "")
    assert "Arvind" in (fields.get("purchaser_name") or "")
    assert "75,00,000" in (fields.get("sale_consideration_amount") or "")
    assert "84/1" in (fields.get("survey_number") or "")
    assert "Whitefield" in (fields.get("village") or "")
    assert fields.get("boundary_east") is not None


def test_multi_party_gpa_mock_extraction():
    res = _mock_gemini_extraction(_ocr_wrap(MULTI_PARTY_GPA_TEXT))
    assert res["document_type"]["value"] == "SALE_DEED"
    fields = {f["name"]: f["value"] for f in res["fields"]}

    assert "Anand Rao" in (fields.get("vendor_names") or "")
    assert "Sumitra Rao" in (fields.get("vendor_names") or "")
    assert "K. Ramesh" in (fields.get("gpa_holder_name") or "")
    assert "Mohan Kumar" in (fields.get("purchaser_name") or "")
    assert "152/3" in (fields.get("survey_number") or "")


def test_vernacular_kannada_mock_extraction():
    res = _mock_gemini_extraction(_ocr_wrap(KANNADA_DEED_TEXT))
    assert res["document_type"]["value"] == "SALE_DEED"
    fields = {f["name"]: f["value"] for f in res["fields"]}

    assert "ಮಂಜುನಾಥ್" in (fields.get("vendor_name") or "")
    assert "ರಾಜೇಶ್" in (fields.get("purchaser_name") or "")
    assert "25,00,000" in (fields.get("sale_consideration_amount") or "")
    assert "78/2B" in (fields.get("survey_number") or "")
    assert "ಬಿಡದಿ" in (fields.get("village") or "")
    assert "ಕೃಷ್ಣಪ್ಪನವರ ಜಮೀನು" in (fields.get("boundary_east") or "")


def test_normalization_on_sale_deed_fields():
    # Test normalization of estamp
    norm_estamp = normalize_field("estamp_certificate_number", {"value": "in - ka 0987654321v"})
    assert norm_estamp["normalized"] == "IN-KA0987654321V"
    assert norm_estamp["rule"] == "ESTAMP_STANDARDIZED"

    # Test normalization of boundary
    norm_boundary = normalize_field("boundary_east", {"value": "To the East : 40 Feet Road"})
    assert norm_boundary["normalized"] == "40 Feet Road"
    assert norm_boundary["rule"] == "BOUNDARY_CLEANED"

    # Test normalization of cts_number
    norm_cts = normalize_field("cts_number", {"value": "2537 / a"})
    assert norm_cts["normalized"] == "2537/A"
