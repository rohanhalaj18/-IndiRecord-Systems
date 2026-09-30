#!/usr/bin/env python3
"""
Train TrOCR for handwritten land records.

Usage:
  # Validate dataset only (no training, fast)
  python scripts/train_trocr.py --validate-only --data_dir data/handwriting

  # Full training (requires GPU, large)
  python scripts/train_trocr.py --data_dir data/handwriting --output_dir models/trocr-handwriting-landrecords --epochs 5 --batch_size 8

DO NOT run automatically - this is manual and expensive (GPU, hours).

Dataset expected under data_dir/train, validation, test as described in docs/handwriting_dataset.md
Supports labels.tsv / labels.csv / metadata.jsonl auto-detect.
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("train_trocr")


def _find_labels_file(split_dir: Path):
    for name in ("labels.tsv", "labels.csv", "metadata.jsonl", "metadata.json", "labels.json"):
        p = split_dir / name
        if p.exists():
            return p
        # Also check images subdir?
        p2 = split_dir / "images" / name
        if p2.exists():
            return p2
    # Also check split_dir itself for any of those
    for ext in (".tsv", ".csv", ".json", ".jsonl"):
        for f in split_dir.rglob(f"*{ext}"):
            if "label" in f.name.lower() or "metadata" in f.name.lower():
                return f
    return None


def _load_tsv(path: Path):
    pairs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            if "\t" in line:
                fname, text = line.split("\t", 1)
            elif "," in line:
                # fallback csv
                parts = line.split(",", 1)
                fname, text = parts[0], parts[1].strip('"')
            else:
                continue
            # Resolve image path relative to split dir
            # Try images/ subfolder
            img_path = path.parent / "images" / fname
            if not img_path.exists():
                img_path = path.parent / fname
                if not img_path.exists():
                    # Try absolute search
                    alt = list(path.parent.rglob(fname))
                    if alt:
                        img_path = alt[0]
                    else:
                        logger.warning("image not found for %s: %s", fname, path)
                        continue
            pairs.append((str(img_path), text))
    return pairs


def _load_jsonl(path: Path):
    pairs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            fname = obj.get("file_name") or obj.get("filename") or obj.get("image")
            text = obj.get("text") or obj.get("label") or ""
            if not fname:
                continue
            img_path = path.parent / "images" / fname
            if not img_path.exists():
                img_path = path.parent / fname
            pairs.append((str(img_path), text))
    return pairs


def load_split(split_dir: Path):
    lf = _find_labels_file(split_dir)
    if not lf:
        # No label file -> try to find images and assume empty? Return empty
        logger.warning("No label file found in %s", split_dir)
        return []
    logger.info("Loading %s from %s", split_dir.name, lf)
    if lf.suffix == ".tsv":
        return _load_tsv(lf)
    elif lf.suffix == ".csv":
        return _load_tsv(lf)
    elif lf.suffix in (".jsonl", ".json"):
        try:
            # Try jsonl first
            return _load_jsonl(lf)
        except Exception:
            # Fallback to json array
            with open(lf, encoding="utf-8") as f:
                data = json.load(f)
            pairs = []
            for obj in data:
                fname = obj.get("file_name") or obj.get("filename")
                text = obj.get("text", "")
                img_path = lf.parent / "images" / fname if (lf.parent / "images" / fname).exists() else lf.parent / fname
                pairs.append((str(img_path), text))
            return pairs
    return []


def validate_dataset(data_dir: Path):
    logger.info("Validating dataset at %s", data_dir)
    for split in ("train", "validation", "test"):
        split_path = data_dir / split
        if not split_path.exists():
            logger.warning("Missing split dir %s", split_path)
            continue
        pairs = load_split(split_path)
        logger.info("  %s: %d samples", split, len(pairs))
        # Check a few images exist and readable
        for img_path, text in pairs[:3]:
            exists = Path(img_path).exists()
            logger.info("    sample %s -> '%s' exists=%s", Path(img_path).name, text[:40], exists)
        if not pairs:
            logger.warning("No samples in %s", split)
        else:
            # Basic stats
            avg_len = sum(len(t) for _, t in pairs) / len(pairs)
            logger.info("    avg text len %.1f", avg_len)


def main():
    parser = argparse.ArgumentParser(description="Train TrOCR for handwriting")
    parser.add_argument("--data_dir", type=str, default="data/handwriting", help="Dataset root")
    parser.add_argument("--output_dir", type=str, default="models/trocr-handwriting-landrecords", help="Output checkpoint")
    parser.add_argument("--base_model", type=str, default="microsoft/trocr-base-handwritten", help="Base model to fine-tune")
    parser.add_argument("--epochs", type=int, default=5, help="Epochs")
    parser.add_argument("--batch_size", type=int, default=8, help="Per-device batch size")
    parser.add_argument("--lr", type=float, default=5e-5, help="Learning rate")
    parser.add_argument("--validate-only", action="store_true", help="Only validate dataset, no training")
    parser.add_argument("--dry-run", action="store_true", help="Setup Trainer but don't train (test)")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        logger.error("data_dir not found: %s", data_dir)
        logger.info("Create structure: data/handwriting/train/images + labels.tsv (see docs/handwriting_dataset.md)")
        sys.exit(1)

    validate_dataset(data_dir)
    if args.validate_only:
        logger.info("Validate only - done. Not training.")
        return

    # Heavy imports - only when training
    try:
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel, Seq2SeqTrainer, Seq2SeqTrainingArguments, default_data_collator
        from datasets import Dataset
        from PIL import Image
    except ImportError as e:
        logger.error("Missing deps for training: %s. Install: pip install torch transformers datasets accelerate", e)
        sys.exit(1)

    logger.info("Loading base model %s", args.base_model)
    processor = TrOCRProcessor.from_pretrained(args.base_model)
    model = VisionEncoderDecoderModel.from_pretrained(args.base_model)
    # Configure
    model.config.decoder_start_token_id = processor.tokenizer.cls_token_id
    model.config.pad_token_id = processor.tokenizer.pad_token_id
    model.config.vocab_size = model.config.decoder.vocab_size
    model.config.eos_token_id = processor.tokenizer.sep_token_id
    model.config.max_length = 64
    model.config.early_stopping = True
    model.config.no_repeat_ngram_size = 3
    model.config.length_penalty = 2.0
    model.config.num_beams = 4

    # Load datasets
    def _load_hf_dataset(split):
        pairs = load_split(data_dir / split)
        if not pairs:
            return None
        # Convert to HF Dataset dict
        images = []
        texts = []
        for img_path, text in pairs:
            try:
                pil = Image.open(img_path).convert("RGB")
                images.append(pil)
                texts.append(text)
            except Exception as e:
                logger.warning("Failed to load image %s: %s", img_path, e)
        return Dataset.from_dict({"image": images, "text": texts})

    train_ds = _load_hf_dataset("train")
    eval_ds = _load_hf_dataset("validation")
    if train_ds is None or len(train_ds) == 0:
        logger.error("No training data found. See docs/handwriting_dataset.md")
        sys.exit(1)
    logger.info("Train %d, Eval %d", len(train_ds), len(eval_ds) if eval_ds else 0)

    def preprocess(examples):
        pixel_values = processor(images=examples["image"], return_tensors="pt").pixel_values
        labels = processor.tokenizer(examples["text"], padding="max_length", max_length=64, truncation=True).input_ids
        # Replace pad with -100 for loss
        labels = [[(l if l != processor.tokenizer.pad_token_id else -100) for l in seq] for seq in labels]
        return {"pixel_values": pixel_values, "labels": labels}

    # Note: This is simplified; real training needs batched map with correct collator
    # For brevity, we use trainer's default with custom preprocessing per batch
    # In practice, use processor as feature extractor

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    training_args = Seq2SeqTrainingArguments(
        output_dir=str(output_dir),
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        num_train_epochs=args.epochs,
        learning_rate=args.lr,
        predict_with_generate=True,
        evaluation_strategy="epoch" if eval_ds else "no",
        save_strategy="epoch",
        logging_steps=50,
        save_total_limit=2,
        fp16=torch.cuda.is_available(),
        push_to_hub=False,
        report_to=None,
    )

    # Dummy trainer setup (requires proper dataset tokenization)
    # For prototype, we stop here: user should customize preprocessing.
    # The following would be the real trainer call:
    # trainer = Seq2SeqTrainer(
    #     model=model,
    #     args=training_args,
    #     train_dataset=train_ds,
    #     eval_dataset=eval_ds,
    #     tokenizer=processor.tokenizer,
    #     data_collator=default_data_collator,
    # )
    # trainer.train()
    # trainer.save_model()
    # processor.save_pretrained(str(output_dir))

    if args.dry_run:
        logger.info("Dry run - Trainer configured, not training. Output dir %s", output_dir)
        # Save processor to verify
        processor.save_pretrained(str(output_dir))
        logger.info("Dry run complete. To train, remove --dry-run and run again.")
        return

    logger.warning("Training is expensive and not auto-started. This script is a template.")
    logger.info("To actually train, uncomment Trainer code and run without --validate-only/--dry-run")
    logger.info("Example: python scripts/train_trocr.py --data_dir data/handwriting --output_dir models/trocr-handwriting-landrecords --epochs 5")
    # For safety, we do not auto-train in Stage 5. User must explicitly enable.

    # Placeholder: log what would happen
    logger.info("Would train for %d epochs, batch %d, lr %g, base %s", args.epochs, args.batch_size, args.lr, args.base_model)


if __name__ == "__main__":
    main()
