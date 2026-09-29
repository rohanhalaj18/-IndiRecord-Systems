"""Generate sample Sarvam OCR + Gemini extraction outputs for demo.

Produces:
- Sample Sarvam OCR raw response (preserved)
- Sample Gemini structured JSON
- MongoDB document structures
- Frontend mock
"""

import sys
sys.path.insert(0, "backend")
import json
import asyncio

from app.services.ocr.sarvam_service import sarvam_provider
from app.services.gemini.gemini_client import _mock_gemini_extraction

async def main():
    # Simulate Sarvam OCR output for RTC document
    print("="*80)
    print("SAMPLE SARVAM OCR OUTPUT (RAW — never discarded)")
    print("="*80)
    # Build mock via sarvam_provider._mock_response
    import cv2, numpy as np
    img = np.ones((700, 900, 3), dtype=np.uint8)*255
    lines = ["RTC Record of Rights", "Survey No: 123/4A", "Owner: Ramesh Kumar", "Village: Rampur", "Area: 2.50 acres"]
    for i, l in enumerate(lines):
        cv2.putText(img, l, (20, 40+i*34), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0,0,0), 1)
    ok, buf = cv2.imencode(".png", img)
    data = buf.tobytes()
    raw = await sarvam_provider.parse_document(data, "image/png")
    ocr_result = sarvam_provider.build_ocr_result("demo-doc-001", raw, elapsed_seconds=1.23)
    print(json.dumps(ocr_result, indent=2)[:4000])
    print("\n... truncated (full saved)\n")
    with open("data/demo_sarvam_ocr.json", "w") as f:
        json.dump(ocr_result, f, indent=2)
    print("Saved to data/demo_sarvam_ocr.json")

    print("\n" + "="*80)
    print("SAMPLE GEMINI STRUCTURED OUTPUT (document understanding)")
    print("="*80)
    gemini_out = _mock_gemini_extraction(ocr_result)
    # Add confidence wrapper like extraction_service does
    from app.core.config import settings
    # Simulate confidence computation
    ocr_confs = [b.get("confidence",0) for b in ocr_result.get("all_boxes",[])]
    ocr_conf = round(sum(ocr_confs)/len(ocr_confs),3) if ocr_confs else 0
    gem_confs = [f.get("confidence",0) for f in gemini_out.get("fields",[]) if f.get("value") is not None]
    gem_conf = round(sum(gem_confs)/len(gem_confs),3) if gem_confs else 0.5
    w_ocr, w_gem = float(settings.extraction_ocr_weight), float(settings.extraction_gemini_weight)
    total = w_ocr+w_gem
    w_ocr, w_gem = w_ocr/total, w_gem/total
    system_conf = round(w_ocr*ocr_conf + w_gem*gem_conf,3)
    full_gemini = {
        "document_id": "demo-doc-001",
        "document_type": gemini_out["document_type"],
        "fields": gemini_out["fields"],
        "additional_fields": gemini_out["additional_fields"],
        "warnings": gemini_out["warnings"],
        "confidence": {"ocr_confidence": ocr_conf, "gemini_confidence": gem_conf, "system_confidence": system_conf, "weights": {"ocr": w_ocr, "gemini": w_gem}, "label": "system_confidence", "note": "Weighted OCR + Gemini, not calibrated"},
        "system_confidence": system_conf,
        "ocr_confidence": ocr_conf,
        "gemini_confidence": gem_conf,
        "providers": {"ocr": "sarvam", "extraction": "gemini", "gemini_model": settings.gemini_model},
        "elapsed_seconds": 2.1,
        "timestamp": ocr_result["timestamp"],
        "raw_gemini": gemini_out,
    }
    print(json.dumps(full_gemini, indent=2)[:5000])
    with open("data/demo_gemini_extraction.json", "w") as f:
        json.dump(full_gemini, f, indent=2)
    print("Saved to data/demo_gemini_extraction.json")

    print("\n" + "="*80)
    print("MONGODB DOCUMENT STRUCTURES")
    print("="*80)
    print("""
collections:
- documents           { id, filename, storage_path, status, ocr_result (Sarvam), extraction_result (Gemini), ... }
- ocr_results         { document_id, provider: "sarvam", raw_response (PRESERVED), pages: [{page_number, blocks: [{block_id, text, bbox, confidence}]}], concatenated_text, page_count, elapsed_seconds }  ← spec: never discard raw
- extracted_land_records { document_id, document_type: {value, confidence}, fields: [{name, value, confidence, status, page, evidence, source_block_ids, unit}], additional_fields, warnings, confidence: {ocr/gemini/system}, providers, timestamp }
- validation_results  { document_id, status, checks, ... }  ← placeholder for later stage
""")
    print("Example ocr_results doc:")
    print(json.dumps({k: ocr_result[k] for k in ["document_id","provider","page_count","total_blocks","pages"]}, indent=2)[:2000])
    print("\nExample extracted_land_records doc:")
    print(json.dumps({k: full_gemini[k] for k in ["document_id","document_type","fields","confidence"]}, indent=2)[:3000])

    print("\n" + "="*80)
    print("FRONTEND EXTRACTION RESULT (spec layout)")
    print("="*80)
    print("""
┌──────────────────────────────────────────┐
│ LAND RECORD EXTRACTION (Gemini)          │
├────────────────────┬─────────────────────┤
│                    │ Owner Name          │
│                    │ Ramesh Kumar   92%  │  ← HIGH (85%+)
│   DOCUMENT IMAGE   │ Survey Number       │
│   (with bbox       │ 123/4A        95%   │  highlight on click
│    overlay)        │ Area                │
│                    │ 2.50 acre      88%  │
│                    │ Village             │
│                    │ Rampur        85%   │
│                    │ Document Type       │
│                    │ RTC  95%            │
└────────────────────┴─────────────────────┘
Every field: value + confidence% + status (EXTRACTED/MISSING) + evidence + page + source_block_ids
Click field → highlight bbox on image via block_id mapping
System confidence: weighted OCR (40%) + Gemini (60%) = transparent, not calibrated
""")

    # Also test mutation and sketch
    print("\n" + "="*80)
    print("TESTING ALL 3 DOCUMENT TYPES")
    print("="*80)
    for doc_type_lines, label in [
        (["RTC Record of Rights", "Survey No: 123/4A", "Owner: Ramesh Kumar", "Village: Rampur"], "RTC"),
        (["Mutation Register", "Mutation No: MR-2023-00123", "Survey No: 123/4A", "Previous Owner: Ramesh Kumar"], "MUTATION"),
        (["Survey Sketch", "Survey No: 123/4A", "Village: Rampur", "Parcel ID: P-123"], "SURVEY_SKETCH"),
    ]:
        # Build OCR result manually
        pages = [{"page_number":1,"blocks":[{"block_id":f"block_1_{i}","text":t,"bbox":[10,20+i*30,100,40+i*30],"confidence":0.9} for i,t in enumerate(doc_type_lines)]}]
        ocr = {"document_id":"test","pages":pages,"concatenated_text":"\n".join(doc_type_lines),"total_blocks":len(doc_type_lines),"page_count":1,"all_boxes":[{"block_id":f"block_1_{i}","text":t,"bbox":[0,0,10,10],"confidence":0.9,"page":1} for i,t in enumerate(doc_type_lines)]}
        out = _mock_gemini_extraction(ocr)
        print(f"{label:15s} → classified as {out['document_type']['value']:15s} confidence {out['document_type']['confidence']} fields={len([f for f in out['fields'] if f['value'] is not None])} extracted")

if __name__ == "__main__":
    asyncio.run(main())
