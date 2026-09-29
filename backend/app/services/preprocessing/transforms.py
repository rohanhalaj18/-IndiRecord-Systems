"""OpenCV transforms for preprocessing pipeline.

Each function preserves input and returns new image, logs status, handles errors.
All operate on numpy arrays (BGR or grayscale) and are configurable via settings.
"""

import logging
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, ExifTags
import io
import os

logger = logging.getLogger("land_record.preprocessing.transforms")

_DOCUNET_SESSION = None

def docunet_unwarp(img: np.ndarray, enabled: bool = True) -> Tuple[np.ndarray, str]:
    """Deep-Learning based Unwarping using DocUNet via ONNX Runtime.
    
    Flattens curled, crumpled, or folded document images mathematically.
    """
    if not enabled:
        return img, "docunet_unwarp: skipped (disabled)"
    
    try:
        import onnxruntime as ort
        global _DOCUNET_SESSION
        # Expect model in models/docunet.onnx
        model_path = os.path.join(os.getcwd(), "models", "docunet.onnx")
        
        if not os.path.exists(model_path):
            return img, "docunet_unwarp: skipped (models/docunet.onnx not found)"
            
        if _DOCUNET_SESSION is None:
            _DOCUNET_SESSION = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])
            
        h, w = img.shape[:2]
        
        # 1. Resize and normalize image for the model (typically 256x256 or 512x512)
        input_size = (256, 256)
        resized = cv2.resize(img, input_size)
        resized = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        input_tensor = resized.astype(np.float32) / 255.0
        
        # HWC to CHW
        input_tensor = np.transpose(input_tensor, (2, 0, 1))
        # Add batch dimension
        input_tensor = np.expand_dims(input_tensor, axis=0)
        
        # 2. Run inference
        input_name = _DOCUNET_SESSION.get_inputs()[0].name
        output_name = _DOCUNET_SESSION.get_outputs()[0].name
        pred_map = _DOCUNET_SESSION.run([output_name], {input_name: input_tensor})[0]
        
        # 3. Post-process the displacement map
        pred_map = np.squeeze(pred_map)
        pred_map = np.transpose(pred_map, (1, 2, 0))
        
        # Upscale the map back to original image size
        map_x = cv2.resize(pred_map[:, :, 0], (w, h))
        map_y = cv2.resize(pred_map[:, :, 1], (w, h))
        
        # Convert normalized map [-1, 1] to absolute pixel coordinates
        map_x = ((map_x + 1) / 2.0) * (w - 1)
        map_y = ((map_y + 1) / 2.0) * (h - 1)
        
        map_x = map_x.astype(np.float32)
        map_y = map_y.astype(np.float32)
        
        # 4. Unwarp using cv2.remap
        unwarped = cv2.remap(img, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        
        return unwarped, "docunet_unwarp: applied ONNX inference"
    except Exception as e:
        logger.warning("docunet_unwarp failed: %s", e)
        return img, f"docunet_unwarp: error {e}, skipped"


def remove_stamps(img: np.ndarray, enabled: bool = True) -> Tuple[np.ndarray, str]:
    """Isolate and remove overlapping stamps/watermarks via segmentation.
    
    Uses a lightweight U-Net model trained on document artifacts.
    """
    if not enabled:
        return img, "remove_stamps: skipped (disabled)"
    
    try:
        # TODO: Apply stamp segmentation mask and inpaint background.
        # Stub implementation just returns the original image.
        return img, "remove_stamps: applied (stub)"
    except Exception as e:
        logger.warning("remove_stamps failed: %s", e)
        return img, f"remove_stamps: error {e}, skipped"


def _ensure_gray(img: np.ndarray) -> np.ndarray:
    if len(img.shape) == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def _ensure_bgr(img: np.ndarray) -> np.ndarray:
    if len(img.shape) == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    return img


def correct_orientation(img: np.ndarray, enabled: bool = True) -> Tuple[np.ndarray, str]:
    """Detect orientation via EXIF or aspect heuristic, correct if needed.

    Returns (image, log_message).
    """
    if not enabled:
        return img, "orientation: skipped (disabled)"

    try:
        # Try EXIF via Pillow for JPEGs (common for phone scans)
        # Convert BGR to RGB for PIL
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil = Image.fromarray(rgb)
        exif = pil._getexif()
        if exif:
            for tag, value in exif.items():
                decoded = ExifTags.TAGS.get(tag, tag)
                if decoded == "Orientation":
                    # 1=normal, 3=180, 6=90 CW, 8=270 CW
                    if value == 3:
                        img = cv2.rotate(img, cv2.ROTATE_180)
                        return img, "orientation: EXIF 180° corrected"
                    elif value == 6:
                        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
                        return img, "orientation: EXIF 90° CW corrected"
                    elif value == 8:
                        img = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
                        return img, "orientation: EXIF 270° CW corrected"
                    break
    except Exception as e:
        logger.debug("EXIF orientation check failed: %s", e)

    # Simple aspect heuristic for scanned PDFs that are landscape but should be portrait
    # Land records are typically portrait; if width >> height, rotate 90
    h, w = img.shape[:2]
    if w > h * 1.4:
        # Likely landscape scan that should be portrait — rotate 90 CW
        # But be conservative: only if confidence high and not already correct
        # For prototype, log but don't auto-rotate unless very wide
        if w > h * 1.8:
            img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
            return img, f"orientation: landscape {w}x{h} → rotated 90° CW"

    return img, "orientation: 0° (no correction)"


def deskew(img: np.ndarray, enabled: bool = True) -> Tuple[np.ndarray, str]:
    """Deskew via minAreaRect angle detection.

    Works best on binarized text. Returns (deskewed, log).
    """
    if not enabled:
        return img, "deskew: skipped (disabled)"

    try:
        gray = _ensure_gray(img)
        # Blur and threshold to find text region
        blurred = cv2.GaussianBlur(gray, (9, 9), 0)
        _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Dilate to connect text lines
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 5))
        dilated = cv2.dilate(thresh, kernel, iterations=1)

        # Find coordinates of non-zero
        coords = np.column_stack(np.where(dilated > 0))
        if len(coords) < 100:
            return img, "deskew: too few foreground pixels, skipped"

        rect = cv2.minAreaRect(coords)
        angle = rect[-1]
        # minAreaRect returns angle in [-90,0)
        # Adjust to [-45,45]
        if angle < -45:
            angle = 90 + angle

        # Only correct small skews (avoid 90° mis-detect)
        if abs(angle) < 0.5 or abs(angle) > 45:
            return img, f"deskew: angle {angle:.2f}° too small/large, skipped"

        (h, w) = img.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        # Use border replicate to avoid black corners
        deskewed = cv2.warpAffine(
            img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
        )
        return deskewed, f"deskew: corrected {angle:.2f}°"

    except Exception as e:
        logger.warning("deskew failed: %s", e, exc_info=True)
        return img, f"deskew: error {e}, skipped"


def denoise(img: np.ndarray, enabled: bool = True, h: int = 10) -> Tuple[np.ndarray, str]:
    """Denoise via fastNlMeansDenoising."""
    if not enabled:
        return img, "denoise: skipped (disabled)"
    try:
        # Work on grayscale then convert back if needed
        is_color = len(img.shape) == 3
        gray = _ensure_gray(img)
        # fastNlMeansDenoising expects uint8 gray
        denoised_gray = cv2.fastNlMeansDenoising(gray, None, h, 7, 21)
        if is_color:
            # Merge back to BGR for next steps (or keep color denoise)
            # Use colored denoise if original was color and we want to preserve
            # But grayscale path is fine for land records; convert back
            denoised = cv2.cvtColor(denoised_gray, cv2.COLOR_GRAY2BGR)
        else:
            denoised = denoised_gray
        return denoised, f"denoise: h={h} applied"
    except Exception as e:
        logger.warning("denoise failed: %s", e)
        return img, f"denoise: error {e}, skipped"


def enhance_contrast(
    img: np.ndarray, enabled: bool = True, clip_limit: float = 2.0, tile_grid: int = 8
) -> Tuple[np.ndarray, str]:
    """CLAHE contrast enhancement on grayscale."""
    if not enabled:
        return img, "clahe: skipped (disabled)"
    try:
        gray = _ensure_gray(img)
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_grid, tile_grid))
        enhanced = clahe.apply(gray)
        # Return as BGR for consistency if input was BGR, else gray
        if len(img.shape) == 3:
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
        return enhanced, f"clahe: clip={clip_limit} tile={tile_grid} applied"
    except Exception as e:
        logger.warning("clahe failed: %s", e)
        return img, f"clahe: error {e}, skipped"


def binarize(
    img: np.ndarray,
    enabled: bool = True,
    method: str = "adaptive",
    block_size: int = 11,
    c: int = 2,
) -> Tuple[np.ndarray, str]:
    """Binarization: adaptive Gaussian or Otsu."""
    if not enabled:
        return img, "binarize: skipped (disabled)"
    try:
        gray = _ensure_gray(img)
        # Ensure block_size is odd and >=3
        if block_size % 2 == 0:
            block_size += 1
        if block_size < 3:
            block_size = 3

        if method == "otsu":
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return binary, "binarize: Otsu"
        else:
            # Adaptive Gaussian
            binary = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block_size, c
            )
            return binary, f"binarize: adaptive block={block_size} C={c}"
    except Exception as e:
        logger.warning("binarize failed: %s", e)
        return img, f"binarize: error {e}, skipped"


def resize_if_large(img: np.ndarray, max_dim: int = 3000) -> np.ndarray:
    """Downscale if any dimension exceeds max_dim to keep processing fast."""
    h, w = img.shape[:2]
    if max(h, w) <= max_dim:
        return img
    scale = max_dim / max(h, w)
    new_w, new_h = int(w * scale), int(h * scale)
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)


def remove_borders(img: np.ndarray, border_ratio: float = 0.02) -> Tuple[np.ndarray, str]:
    """Remove black scanner borders and crop to content area.

    Uses contour analysis to find the largest content region,
    then crops to its bounding box. Handles black borders, punched holes,
    and stray marks outside the content area.
    """
    try:
        gray = _ensure_gray(img)
        h, w = gray.shape[:2]

        # Threshold to separate content from dark borders
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # Morphological closing to connect content regions
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (50, 50))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        # Find contours
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return img, "border_removal: no contours found, skipped"

        # Find largest contour by area
        largest = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(largest)

        # Only crop if the content area is meaningfully smaller than the full image
        image_area = h * w
        if area < image_area * 0.3:
            return img, f"border_removal: content area too small ({area}/{image_area}), skipped"

        if area > image_area * 0.95:
            return img, "border_removal: no significant borders detected"

        # Get bounding rect
        x, y, bw, bh = cv2.boundingRect(largest)

        # Add small padding (border_ratio of dimensions)
        pad_x = int(w * border_ratio)
        pad_y = int(h * border_ratio)
        x1 = max(0, x - pad_x)
        y1 = max(0, y - pad_y)
        x2 = min(w, x + bw + pad_x)
        y2 = min(h, y + bh + pad_y)

        cropped = img[y1:y2, x1:x2]
        if cropped.size == 0:
            return img, "border_removal: crop resulted in empty image, skipped"

        return cropped, f"border_removal: cropped {w}x{h} -> {x2-x1}x{y2-y1}"

    except Exception as e:
        logger.warning("border removal failed: %s", e)
        return img, f"border_removal: error {e}, skipped"


def remove_speckle(
    img: np.ndarray, min_area: int = 12, enabled: bool = True
) -> Tuple[np.ndarray, str]:
    """Remove small isolated noise components (speckle) via connected component filtering.

    Removes connected components smaller than min_area pixels.
    Preserves text strokes including thin matras and diacritics.
    """
    if not enabled:
        return img, "speckle_removal: skipped (disabled)"

    try:
        gray = _ensure_gray(img)

        # Binarize for CC analysis
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Connected component analysis
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
            binary, connectivity=8
        )

        if num_labels < 2:
            return img, "speckle_removal: no components found"

        # Create mask of tiny components to remove
        removed_count = 0
        mask = np.zeros_like(binary)
        for i in range(1, num_labels):  # skip background
            area = stats[i, cv2.CC_STAT_AREA]
            if area < min_area:
                mask[labels == i] = 255
                removed_count += 1

        if removed_count == 0:
            return img, "speckle_removal: no speckle found"

        # Set speckle pixels to white (background) in the original
        result = img.copy()
        if len(result.shape) == 3:
            result[mask == 255] = [255, 255, 255]
        else:
            result[mask == 255] = 255

        return result, f"speckle_removal: removed {removed_count} components < {min_area}px"

    except Exception as e:
        logger.warning("speckle removal failed: %s", e)
        return img, f"speckle_removal: error {e}, skipped"
