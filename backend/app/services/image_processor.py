"""
Image Processing Pipeline — 6-stage pipeline with PIL-only fallbacks.
cv2 and skimage are used if available; missing imports degrade gracefully.
"""
import io
import os
import base64
import logging
import traceback
from typing import Any, Dict, Optional

log = logging.getLogger(__name__)

# ── Optional imports ───────────────────────────────────────────────────────────
try:
    import cv2
    _HAS_CV2 = True
except ImportError:
    cv2 = None  # type: ignore
    _HAS_CV2 = False

try:
    import numpy as np
    _HAS_NP = True
except ImportError:
    np = None  # type: ignore
    _HAS_NP = False

try:
    from skimage.feature import hog, local_binary_pattern
    _HAS_SKIMAGE = True
except ImportError:
    _HAS_SKIMAGE = False

try:
    import pandas as pd
    _HAS_PD = True
except ImportError:
    pd = None  # type: ignore
    _HAS_PD = False

from PIL import Image, ImageFilter


# ── Helpers ───────────────────────────────────────────────────────────────────

def _img_to_b64(img: Image.Image, max_px: int = 300) -> str:
    """Resize image to max_px on longest side, return base64 PNG string."""
    w, h = img.size
    if max(w, h) > max_px:
        scale = max_px / max(w, h)
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _arr_to_b64(arr: "np.ndarray", max_px: int = 300) -> str:
    """Convert numpy uint8 array to base64 PNG."""
    if not _HAS_NP:
        return ""
    if arr.ndim == 2:
        img = Image.fromarray(arr.astype("uint8"), mode="L")
    else:
        img = Image.fromarray(arr.astype("uint8"))
    return _img_to_b64(img, max_px)


# ── Stage 1 — Acquisition ─────────────────────────────────────────────────────

def stage_acquisition(path: str) -> Dict[str, Any]:
    img = Image.open(path)
    img.load()
    orig_w, orig_h = img.size
    fmt = img.format or "UNKNOWN"
    mode = img.mode

    preview = _img_to_b64(img)

    return {
        "status": "done",
        "stats": {
            "width": orig_w,
            "height": orig_h,
            "format": fmt,
            "mode": mode,
            "file_size_bytes": os.path.getsize(path),
        },
        "preview": preview,
        "img": img,
    }


# ── Stage 2 — Preprocessing ───────────────────────────────────────────────────

def stage_preprocessing(img: Image.Image, cfg: Dict[str, Any]) -> Dict[str, Any]:
    target_w = int(cfg.get("resize_width", 224))
    target_h = int(cfg.get("resize_height", 224))
    noise_method = str(cfg.get("noise_method", "gaussian")).lower()
    kernel = int(cfg.get("noise_kernel", 5))
    color_space = str(cfg.get("color_space", "rgb")).lower()

    # Ensure RGB base
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    elif img.mode == "RGBA":
        img = img.convert("RGB")

    orig_w, orig_h = img.size

    # Resize
    img = img.resize((target_w, target_h), Image.LANCZOS)

    # Noise removal
    if _HAS_CV2 and _HAS_NP:
        arr = np.array(img)
        k = kernel if kernel % 2 == 1 else kernel + 1
        if noise_method == "gaussian":
            arr = cv2.GaussianBlur(arr, (k, k), 0)
        elif noise_method == "median":
            arr = cv2.medianBlur(arr, k)
        elif noise_method == "bilateral":
            arr = cv2.bilateralFilter(arr, k, 75, 75)
        img = Image.fromarray(arr)
    else:
        # PIL fallback
        if noise_method in ("gaussian", "bilateral"):
            img = img.filter(ImageFilter.GaussianBlur(radius=kernel // 2))
        elif noise_method == "median":
            img = img.filter(ImageFilter.MedianFilter(size=kernel if kernel % 2 == 1 else kernel + 1))

    # Color space conversion
    if color_space == "grayscale":
        img = img.convert("L")
    elif color_space in ("hsv", "lab") and _HAS_CV2 and _HAS_NP:
        arr = np.array(img)
        code = cv2.COLOR_RGB2HSV if color_space == "hsv" else cv2.COLOR_RGB2LAB
        arr = cv2.cvtColor(arr, code)
        img = Image.fromarray(arr)
    # else stay RGB

    preview = _img_to_b64(img)
    arr_out = np.array(img) if _HAS_NP else None

    return {
        "status": "done",
        "stats": {
            "original_size": [orig_w, orig_h],
            "resized_to": [target_w, target_h],
            "noise_method": noise_method,
            "color_space": color_space,
        },
        "preview": preview,
        "img": img,
        "arr": arr_out,
    }


# ── Stage 3 — Segmentation ────────────────────────────────────────────────────

def stage_segmentation(arr: Optional["np.ndarray"], img: Image.Image, cfg: Dict[str, Any]) -> Dict[str, Any]:
    method = str(cfg.get("segmentation_method", "otsu")).lower()

    if not _HAS_CV2 or not _HAS_NP or arr is None:
        # PIL fallback: simple threshold
        gray = img.convert("L")
        gray_arr = np.array(gray) if _HAS_NP else None
        return {
            "status": "done",
            "stats": {"method": "pil_threshold", "segment_count": 1, "edge_density": 0.0},
            "mask_preview": _img_to_b64(gray) if gray_arr is None else _arr_to_b64(gray_arr),
            "edge_preview": None,
        }

    # Convert to grayscale for segmentation
    if arr.ndim == 3:
        gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    else:
        gray = arr.copy()

    mask = None
    edges = None
    segment_count = 0

    if method in ("otsu", "both"):
        _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        n_labels, _, _, _ = cv2.connectedComponentsWithStats(mask)
        segment_count = max(0, n_labels - 1)

    if method in ("canny", "both"):
        edges = cv2.Canny(gray, 100, 200)

    edge_density = float(np.mean(edges > 0)) if edges is not None else 0.0

    mask_preview = _arr_to_b64(mask) if mask is not None else None
    edge_preview = _arr_to_b64(edges) if edges is not None else None

    return {
        "status": "done",
        "stats": {
            "method": method,
            "segment_count": int(segment_count),
            "edge_density": round(edge_density, 4),
        },
        "mask_preview": mask_preview,
        "edge_preview": edge_preview,
        "mask": mask,
        "edges": edges,
    }


# ── Stage 4 — Feature Extraction ─────────────────────────────────────────────

def stage_features(arr: Optional["np.ndarray"], img: Image.Image, cfg: Dict[str, Any]) -> Dict[str, Any]:
    features_to_extract = cfg.get("features", ["pixel", "color_histogram", "statistical"])
    feature_vec: Dict[str, Any] = {}
    feature_count = 0

    if not _HAS_NP:
        return {
            "status": "skipped",
            "stats": {"reason": "numpy not available", "feature_count": 0},
            "preview": None,
            "features": {},
        }

    if arr is None:
        arr = np.array(img)

    # Ensure we have a displayable array
    display_arr = arr.copy()

    # ── Pixel vector ──────────────────────────────────────────────────────────
    if "pixel" in features_to_extract:
        flat = arr.flatten().astype("float32") / 255.0
        for i, v in enumerate(flat[:500]):  # cap at 500 for storage
            feature_vec[f"pixel_{i}"] = round(float(v), 6)
        feature_count += len(flat)

    # ── Color histogram ───────────────────────────────────────────────────────
    histogram_data: Dict[str, Any] = {}
    if "color_histogram" in features_to_extract:
        if _HAS_CV2 and arr.ndim == 3:
            for ch_idx, ch_name in enumerate(["r", "g", "b"]):
                hist = cv2.calcHist([arr], [ch_idx], None, [32], [0, 256])
                hist_norm = (hist.flatten() / hist.sum()).tolist()
                histogram_data[ch_name] = [round(v, 6) for v in hist_norm]
                for i, v in enumerate(hist_norm):
                    feature_vec[f"hist_{ch_name}_{i}"] = round(v, 6)
                feature_count += 32
        elif arr.ndim == 2:
            hist, _ = np.histogram(arr, bins=32, range=(0, 256))
            hist_norm = (hist / hist.sum()).tolist()
            histogram_data["gray"] = [round(v, 6) for v in hist_norm]
            for i, v in enumerate(hist_norm):
                feature_vec[f"hist_gray_{i}"] = round(v, 6)
            feature_count += 32

    # ── Statistical moments ───────────────────────────────────────────────────
    stats_data: Dict[str, Any] = {}
    if "statistical" in features_to_extract:
        try:
            from scipy import stats as sp_stats
            _HAS_SCIPY = True
        except ImportError:
            _HAS_SCIPY = False

        channels = []
        if arr.ndim == 3:
            channels = [("r", arr[:, :, 0]), ("g", arr[:, :, 1]), ("b", arr[:, :, 2])]
        else:
            channels = [("gray", arr)]

        for ch_name, ch_data in channels:
            flat = ch_data.flatten().astype("float32")
            mean = float(np.mean(flat))
            std = float(np.std(flat))
            skew = float(sp_stats.skew(flat)) if _HAS_SCIPY else 0.0
            kurt = float(sp_stats.kurtosis(flat)) if _HAS_SCIPY else 0.0
            stats_data[ch_name] = {"mean": round(mean, 4), "std": round(std, 4),
                                   "skew": round(skew, 4), "kurtosis": round(kurt, 4)}
            feature_vec[f"stat_{ch_name}_mean"] = round(mean, 4)
            feature_vec[f"stat_{ch_name}_std"] = round(std, 4)
            feature_vec[f"stat_{ch_name}_skew"] = round(skew, 4)
            feature_vec[f"stat_{ch_name}_kurtosis"] = round(kurt, 4)
            feature_count += 4

    # ── HOG ───────────────────────────────────────────────────────────────────
    if "hog" in features_to_extract and _HAS_SKIMAGE:
        try:
            gray_arr = arr if arr.ndim == 2 else np.mean(arr, axis=2).astype("uint8")
            hog_feats = hog(gray_arr, pixels_per_cell=(16, 16), cells_per_block=(2, 2),
                            feature_vector=True)
            for i, v in enumerate(hog_feats[:200]):
                feature_vec[f"hog_{i}"] = round(float(v), 6)
            feature_count += len(hog_feats)
        except Exception as e:
            log.warning(f"HOG extraction failed: {e}")

    # ── LBP ───────────────────────────────────────────────────────────────────
    if "lbp" in features_to_extract and _HAS_SKIMAGE:
        try:
            gray_arr = arr if arr.ndim == 2 else np.mean(arr, axis=2).astype("uint8")
            lbp = local_binary_pattern(gray_arr, P=8, R=1, method="uniform")
            hist_lbp, _ = np.histogram(lbp, bins=10, range=(0, 10))
            hist_norm = (hist_lbp / hist_lbp.sum()).tolist()
            for i, v in enumerate(hist_norm):
                feature_vec[f"lbp_{i}"] = round(v, 6)
            feature_count += 10
        except Exception as e:
            log.warning(f"LBP extraction failed: {e}")

    # ── Sobel gradient magnitude ──────────────────────────────────────────────
    if _HAS_CV2 and _HAS_NP:
        gray_s = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY) if arr.ndim == 3 else arr
        sx = cv2.Sobel(gray_s.astype("float32"), cv2.CV_64F, 1, 0, ksize=3)
        sy = cv2.Sobel(gray_s.astype("float32"), cv2.CV_64F, 0, 1, ksize=3)
        mag = np.sqrt(sx ** 2 + sy ** 2)
        feature_vec["sobel_mean"] = round(float(np.mean(mag)), 4)
        feature_vec["sobel_std"] = round(float(np.std(mag)), 4)
        feature_count += 2

    return {
        "status": "done",
        "stats": {
            "feature_count": feature_count,
            "extracted": features_to_extract,
        },
        "histogram_data": histogram_data,
        "stats_data": stats_data,
        "preview": None,
        "features": feature_vec,
    }


# ── Stage 5 — Object Detection ────────────────────────────────────────────────

def stage_detection(arr: Optional["np.ndarray"], img: Image.Image, cfg: Dict[str, Any]) -> Dict[str, Any]:
    detect_faces = cfg.get("detect_faces", True)
    detect_contours = cfg.get("detect_contours", True)
    dominant_colors = cfg.get("dominant_colors", True)

    result: Dict[str, Any] = {
        "status": "done",
        "stats": {},
        "preview": None,
    }

    if not _HAS_CV2 or not _HAS_NP or arr is None:
        result["status"] = "skipped"
        result["stats"]["reason"] = "cv2/numpy not available"
        return result

    # ── Face detection ────────────────────────────────────────────────────────
    face_count = 0
    if detect_faces:
        try:
            cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            if os.path.exists(cascade_path):
                face_cascade = cv2.CascadeClassifier(cascade_path)
                gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY) if arr.ndim == 3 else arr
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
                face_count = len(faces) if hasattr(faces, "__len__") else 0
        except Exception as e:
            log.warning(f"Face detection failed: {e}")
        result["stats"]["face_count"] = face_count

    # ── Contour analysis ──────────────────────────────────────────────────────
    contours_info: list = []
    if detect_contours:
        try:
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY) if arr.ndim == 3 else arr
            _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in contours[:10]:  # top 10
                area = float(cv2.contourArea(c))
                if area > 50:
                    x, y, w, h = cv2.boundingRect(c)
                    contours_info.append({"area": round(area, 1), "bbox": [int(x), int(y), int(w), int(h)]})
        except Exception as e:
            log.warning(f"Contour detection failed: {e}")
        result["stats"]["contour_count"] = len(contours_info)
        result["contours"] = contours_info

    # ── Dominant colours (K-Means k=5) ────────────────────────────────────────
    dominant_colour_list: list = []
    if dominant_colors and arr.ndim == 3:
        try:
            pixels = arr.reshape(-1, 3).astype("float32")
            # subsample to max 2000 pixels for speed
            if len(pixels) > 2000:
                idx = np.random.choice(len(pixels), 2000, replace=False)
                pixels = pixels[idx]
            criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
            _, labels, centers = cv2.kmeans(pixels, 5, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
            counts = np.bincount(labels.flatten())
            total = counts.sum()
            for i in np.argsort(counts)[::-1]:
                r, g, b = centers[i].astype(int).tolist()
                hex_col = "#{:02x}{:02x}{:02x}".format(r, g, b)
                dominant_colour_list.append({
                    "hex": hex_col,
                    "rgb": [r, g, b],
                    "pct": round(float(counts[i]) / total * 100, 1),
                })
        except Exception as e:
            log.warning(f"Dominant colour extraction failed: {e}")
        result["dominant_colours"] = dominant_colour_list

    return result


# ── Stage 6 — Post-processing ─────────────────────────────────────────────────

def stage_postprocess(features: Dict[str, Any], job_id: int, upload_dir: str) -> Dict[str, Any]:
    if not _HAS_PD:
        return {
            "status": "skipped",
            "stats": {"reason": "pandas not available", "feature_count": 0},
        }

    try:
        row = {k: v for k, v in features.items() if isinstance(v, (int, float, str, bool))}
        row["job_id"] = job_id
        df = pd.DataFrame([row])
        csv_path = os.path.join(upload_dir, f"{job_id}_image_features.csv")
        df.to_csv(csv_path, index=False)
        return {
            "status": "done",
            "stats": {
                "feature_count": len(row) - 1,
                "csv_path": csv_path,
            },
            "csv_path": csv_path,
        }
    except Exception as e:
        log.error(f"Post-processing failed: {e}")
        return {"status": "error", "stats": {"error": str(e)}}


# ── Orchestrator ──────────────────────────────────────────────────────────────

def run_image_pipeline(job_id: int, db_url: str) -> None:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.models.image_job import ImageJob, ImageJobStatus
    from app.config import settings

    logger = logging.getLogger("image_pipeline")
    logger.info(f"[IMG-{job_id}] Background pipeline started")

    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
        pool_pre_ping=True,
    )
    if "sqlite" in db_url:
        with engine.connect() as conn:
            conn.execute(text("PRAGMA journal_mode=WAL"))
            conn.execute(text("PRAGMA busy_timeout=15000"))
            conn.commit()

    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()

    def _save(progress: int, stage_results: dict, status=None, error=None, csv_path=None):
        try:
            job = db.query(ImageJob).filter(ImageJob.id == job_id).first()
            if not job:
                return
            job.progress = progress
            job.stage_results = stage_results
            if status:
                job.status = status
            if error:
                job.error_message = error[:500]
            if csv_path:
                job.output_csv_path = csv_path
            db.commit()
        except Exception as e:
            logger.error(f"[IMG-{job_id}] DB save error: {e}")
            db.rollback()

    stage_results: Dict[str, Any] = {}

    try:
        job = db.query(ImageJob).filter(ImageJob.id == job_id).first()
        if not job:
            logger.error(f"[IMG-{job_id}] Job not found")
            return

        job.status = ImageJobStatus.running
        job.progress = 5
        db.commit()

        from app.models.dataset import Dataset
        ds = db.query(Dataset).filter(Dataset.id == job.dataset_id).first()
        if not ds:
            raise ValueError(f"Dataset {job.dataset_id} not found")

        image_path = ds.file_path
        if not image_path or not os.path.exists(image_path):
            raise ValueError(f"Image file not found at '{image_path}'")

        cfg = job.pipeline_config or {}

        # ── Stage 1: Acquisition ──────────────────────────────────────────────
        logger.info(f"[IMG-{job_id}] Stage 1: Acquisition")
        try:
            acq = stage_acquisition(image_path)
            orig_img = acq.pop("img")
            stage_results["acquisition"] = {k: v for k, v in acq.items()}
        except Exception as e:
            logger.warning(f"[IMG-{job_id}] Stage 1 error: {e}")
            stage_results["acquisition"] = {"status": "error", "stats": {"error": str(e)}, "preview": None}
            orig_img = Image.open(image_path).convert("RGB")
        _save(20, stage_results)

        # ── Stage 2: Preprocessing ────────────────────────────────────────────
        logger.info(f"[IMG-{job_id}] Stage 2: Preprocessing")
        try:
            pre = stage_preprocessing(orig_img, cfg)
            processed_img = pre.pop("img")
            processed_arr = pre.pop("arr", None)
            stage_results["preprocessing"] = {k: v for k, v in pre.items()}
        except Exception as e:
            logger.warning(f"[IMG-{job_id}] Stage 2 error: {e}")
            stage_results["preprocessing"] = {"status": "error", "stats": {"error": str(e)}, "preview": None}
            processed_img = orig_img.convert("RGB") if orig_img.mode != "RGB" else orig_img
            processed_arr = np.array(processed_img) if _HAS_NP else None
        _save(40, stage_results)

        # ── Stage 3: Segmentation ─────────────────────────────────────────────
        logger.info(f"[IMG-{job_id}] Stage 3: Segmentation")
        try:
            seg = stage_segmentation(processed_arr, processed_img, cfg)
            seg.pop("mask", None)
            seg.pop("edges", None)
            stage_results["segmentation"] = seg
        except Exception as e:
            logger.warning(f"[IMG-{job_id}] Stage 3 error: {e}")
            stage_results["segmentation"] = {"status": "error", "stats": {"error": str(e)}}
        _save(55, stage_results)

        # ── Stage 4: Feature Extraction ───────────────────────────────────────
        logger.info(f"[IMG-{job_id}] Stage 4: Features")
        all_features: Dict[str, Any] = {}
        try:
            feat = stage_features(processed_arr, processed_img, cfg)
            all_features.update(feat.get("features", {}))
            stage_results["features"] = {
                "status": feat["status"],
                "stats": feat["stats"],
                "histogram_data": feat.get("histogram_data", {}),
                "stats_data": feat.get("stats_data", {}),
            }
        except Exception as e:
            logger.warning(f"[IMG-{job_id}] Stage 4 error: {e}")
            stage_results["features"] = {"status": "error", "stats": {"error": str(e)}}
        _save(70, stage_results)

        # ── Stage 5: Detection ────────────────────────────────────────────────
        logger.info(f"[IMG-{job_id}] Stage 5: Detection")
        try:
            det = stage_detection(processed_arr, processed_img, cfg)
            stage_results["detection"] = det
        except Exception as e:
            logger.warning(f"[IMG-{job_id}] Stage 5 error: {e}")
            stage_results["detection"] = {"status": "error", "stats": {"error": str(e)}}
        _save(85, stage_results)

        # ── Stage 6: Post-processing ──────────────────────────────────────────
        logger.info(f"[IMG-{job_id}] Stage 6: Post-processing")
        csv_path = None
        try:
            post = stage_postprocess(all_features, job_id, settings.UPLOAD_DIR)
            csv_path = post.get("csv_path")
            stage_results["postprocess"] = {"status": post["status"], "stats": post["stats"]}
        except Exception as e:
            logger.warning(f"[IMG-{job_id}] Stage 6 error: {e}")
            stage_results["postprocess"] = {"status": "error", "stats": {"error": str(e)}}

        _save(100, stage_results, status=ImageJobStatus.done, csv_path=csv_path)
        logger.info(f"[IMG-{job_id}] Pipeline complete")

    except Exception as e:
        logger.error(f"[IMG-{job_id}] FATAL: {e}\n{traceback.format_exc()}")
        try:
            db.rollback()
            job = db.query(ImageJob).filter(ImageJob.id == job_id).first()
            if job:
                job.status = ImageJobStatus.error
                job.error_message = str(e)[:500]
                job.stage_results = stage_results
                db.commit()
        except Exception as inner:
            logger.error(f"[IMG-{job_id}] Could not save error state: {inner}")
    finally:
        db.close()
        engine.dispose()
