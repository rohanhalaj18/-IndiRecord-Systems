# Handwriting Dataset — TrOCR Fine-tuning

This directory holds the dataset for fine-tuning TrOCR on Indian land-record handwriting.

```
data/handwriting/
  train/
    images/          # line crops: *.png / *.jpg
    labels.tsv       # or labels.csv / labels.json
  validation/
    images/
    labels.tsv
  test/
    images/
    labels.tsv
```

## Expected Format

### Option A — TSV (recommended, simple)
`labels.tsv` — tab-separated, no header: `<image_filename>\t<transcription>`

Example:
```
line_001.png    Survey No: 123/4A
line_002.png    Owner: Test Owner 1
line_003_kn.png ಸರ್ವೆ ನಂ: ೧೨೩/೪ಎ
```

### Option B — CSV
`labels.csv` with header `filename,text`:
```csv
filename,text
line_001.png,"Survey No: 123/4A"
```

### Option C — JSON (Hugging Face style)
`metadata.jsonl` — one JSON per line:
```json
{"file_name": "line_001.png", "text": "Survey No: 123/4A"}
```

### Images
- One text line per image (cropped, deskewed via Stage 2 pipeline)
- Recommended size: height 32-64 px, width 100-800 px, RGB/BGR
- Allowed: PNG, JPG, TIFF (same as upload)
- Naming: `{doc_id}_page{page}_line{idx}.png` e.g. `7e8b..._p1_l03.png`

### Splits
- `train` — 70-80% (~500-2000 lines minimum for meaningful fine-tune)
- `validation` — 10-15%
- `test` — 10-15% (held out, no augmentation)

### Annotation Guidelines for Land Records
- Preserve original script (Latin, Devanagari, Kannada, etc.)
- Keep punctuation, numbers, survey symbols: `123/4A`, `2.5 Acre`
- Hard cases: overwrite with best guess + low confidence will be flagged for review (Stage 6+)
- Multilingual: tag language per file if needed (`line_003_kn.png` hint, but training uses `text` only)

### How to Prepare

1. **Collect**: Scan handwritten land records (or use data/samples/ + synthetic augmentation).
2. **Preprocess**: Run `POST /api/documents/{id}/preprocess` → `data/processed/{id}/` → manual line segmentation or use `HandwritingOCRService.detect_text_lines()` to auto-crop.
   ```python
   from app.services.ocr.handwriting_service import detect_text_lines
   import cv2
   img = cv2.imread("data/processed/abc/page_001_processed.png")
   lines = detect_text_lines(img)  # [(crop, bbox), ...]
   for i, (crop, bbox) in enumerate(lines):
       cv2.imwrite(f"data/handwriting/train/images/line_{i:03d}.png", crop)
   ```
3. **Label**: Create `labels.tsv` via Label Studio, manual entry, or bootstrap with `POST /api/ocr/handwriting` predictions then correct.
4. **Validate**: `python scripts/train_trocr.py --validate-only --data_dir data/handwriting`

### Future Fine-tuned Model
- Training will output to `models/trocr-handwriting-landrecords/`
- Replace `TROCR_MODEL_NAME` in `.env`:
  ```
  TROCR_MODEL_NAME=models/trocr-handwriting-landrecords
  ```
- Service auto-loads new checkpoint (replaceable, no code change).

### Notes
- Do **not** commit large images to git — use `.gitignore` (`data/handwriting/**/*` ignored except `.gitkeep`).
- Keep `train/validation/test` balanced by script (Kannada, Hindi, English) for multilingual robustness.
- See `docs/handwriting_dataset.md` for detailed schema and `scripts/train_trocr.py` for training.
