# Handwriting Dataset — Detailed Specification

## 1. Directory Layout

```
data/handwriting/
  train/
    images/
      line_00001.png
      line_00002.png
      ...
    labels.tsv
  validation/
    images/
    labels.tsv
  test/
    images/
    labels.tsv
  README.md
```

`.gitkeep` placeholders keep structure in git; actual images ignored via `.gitignore: data/handwriting/**/images/*`.

## 2. Label Files

### Primary: `labels.tsv`
- UTF-8, tab-separated, no header
- `filename<TAB>text`
- Text is raw transcription, preserves script
- Example:
```
train_001.png<TAB>Survey No: 123/4A
train_002.png<TAB>Owner: Test Owner 1
train_003.png<TAB>ಸರ್ವೆ ನಂ: ೧೨೩/೪ಎ
train_004.png<TAB>सर्वे नं: 123/4A
```

### Alternatives (auto-detected)
- `labels.csv` — header `filename,text`
- `metadata.jsonl` — `{"file_name": "...", "text": "..."}`
- `labels.json` — `[{"file_name": "...", "text": "..."}]`

Training script (`scripts/train_trocr.py`) auto-detects any of these.

## 3. Image Requirements

| Property | Value |
|----------|-------|
| Content | One handwritten text line, deskewed, denoised (Stage 2 output) |
| Format | PNG (preferred) or JPG/TIFF, RGB or BGR |
| Height | 32–64 px (TrOCR resizes to 384 internally) |
| Width | 100–800 px, aspect preserved |
| Color | Color or grayscale; TrOCR converts to RGB |
| DPI | 200 (from Stage 2) |
| Naming | `line_{idx:05d}.png` or `{doc_id}_p{page}_l{line}.png` |

## 4. Annotation Rules

- **Script**: Keep native script (Kannada `ಸರ್ವೆ`, Devanagari `सर्वे`, Latin `Survey`)
- **Numbers**: Preserve as written `೧೨೩` vs `123` per script
- **Punctuation**: Keep `:` `/` `.`, but normalize only if clearly noise
- **Unclear**: If illegible, use `<?>` and later human review; do not guess
- **Multilingual**: Mix languages in same split to avoid bias

## 5. Splits

- `train` 70-80% — augmentation allowed (rotation ±2°, noise)
- `validation` 10-15% — no augmentation, for early stopping
- `test` 10-15% — held out, CER/WER reporting

## 6. Evaluation Metrics

- **CER** (Character Error Rate) — primary
- **WER** (Word Error Rate) — secondary
- Per-script breakdown (en/kn/hi) to ensure regional fairness

## 7. Preparation Workflow

```bash
# 1. Collect scans -> upload -> preprocess
curl -F file=@scan.jpg http://localhost:8000/api/documents/upload
curl -X POST http://localhost:8000/api/documents/{id}/preprocess

# 2. Auto-extract lines via service
python -c "
from app.services.ocr.handwriting_service import detect_text_lines
import cv2, pathlib
img = cv2.imread('data/processed/<id>/page_001_processed.png')
lines = detect_text_lines(img)
for i, (crop, bbox) in enumerate(lines):
    cv2.imwrite(f'data/handwriting/train/images/line_{i:05d}.png', crop)
"

# 3. Bootstrap labels via inference then correct
curl -F file=@data/handwriting/train/images/line_00001.png http://localhost:8000/api/ocr/handwriting?language=kn
# -> {"text": "...", "confidence": 0.72}  # correct and write to labels.tsv

# 4. Validate
python scripts/train_trocr.py --validate-only --data_dir data/handwriting

# 5. Train (manual, not auto)
python scripts/train_trocr.py --data_dir data/handwriting --output_dir models/trocr-handwriting-landrecords --epochs 5
```

## 8. Output Model

- `models/trocr-handwriting-landrecords/` — `config.json`, `pytorch_model.bin`, `preprocessor_config.json`, `tokenizer.json`
- Set in `.env`:
  ```
  TROCR_MODEL_NAME=models/trocr-handwriting-landrecords
  ```
- Service `HandwritingOCRService` loads new checkpoint on restart, no code change (replaceable).

## 9. Versioning

- Keep dataset version in `data/handwriting/dataset_version.txt` (e.g. `v1.0 2026-09-22 1200 lines`)
- Training script logs `wandb` or `tensorboard` under `models/.../runs/`

## 10. Licensing

- Land records may be sensitive: store locally, do not push to public HF hub without anonymization.
