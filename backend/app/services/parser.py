"""
Unified file parser service.
Handles: CSV, Excel, TSV, JSON, JSONL, XML, YAML, PDF, TXT, DOCX, Images, ZIP
"""
import os
import json
import io
from typing import Dict, Any, Optional, Tuple
import pandas as pd
import numpy as np


def detect_file_type(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    mapping = {
        "csv": "csv", "tsv": "tsv",
        "xlsx": "excel", "xls": "excel",
        "json": "json", "jsonl": "jsonl",
        "xml": "xml", "yaml": "yaml", "yml": "yaml",
        "pdf": "pdf", "txt": "txt",
        "docx": "docx",
        "png": "image", "jpg": "image", "jpeg": "image",
        "tiff": "image", "tif": "image", "bmp": "image", "webp": "image",
        "zip": "zip",
    }
    return mapping.get(ext, "unknown")


def infer_column_types(df: pd.DataFrame) -> Dict[str, str]:
    types = {}
    for col in df.columns:
        dtype = df[col].dtype
        if pd.api.types.is_numeric_dtype(dtype):
            types[col] = "numeric"
        elif pd.api.types.is_datetime64_any_dtype(dtype):
            types[col] = "datetime"
        else:
            sample = df[col].dropna().head(20).astype(str)
            try:
                pd.to_datetime(sample)
                types[col] = "datetime"
            except Exception:
                n_unique = df[col].nunique()
                n_total = len(df[col].dropna())
                if n_total > 0 and n_unique / n_total < 0.1 and n_unique < 50:
                    types[col] = "categorical"
                else:
                    types[col] = "text"
    return types


def build_schema_info(df: pd.DataFrame) -> list:
    col_types = infer_column_types(df)
    schema = []
    for col in df.columns:
        col_data = df[col]
        info: Dict[str, Any] = {
            "name": col,
            "dtype": col_types.get(col, "text"),
            "null_count": int(col_data.isna().sum()),
            "null_pct": round(float(col_data.isna().mean() * 100), 2),
            "unique_count": int(col_data.nunique()),
            "sample_values": [str(v) for v in col_data.dropna().unique()[:5].tolist()],
        }
        if col_types.get(col) == "numeric":
            numeric = pd.to_numeric(col_data, errors="coerce")
            info["min"] = round(float(numeric.min()), 4) if not numeric.isna().all() else None
            info["max"] = round(float(numeric.max()), 4) if not numeric.isna().all() else None
            info["mean"] = round(float(numeric.mean()), 4) if not numeric.isna().all() else None
            info["std"] = round(float(numeric.std()), 4) if not numeric.isna().all() else None
        schema.append(info)
    return schema


def parse_csv(file_path: str, delimiter: str = ",") -> Tuple[pd.DataFrame, Dict]:
    try:
        import chardet
        with open(file_path, "rb") as f:
            raw = f.read(100_000)
        detected = chardet.detect(raw)
        encoding = detected.get("encoding") or "utf-8"
    except ImportError:
        encoding = "utf-8"

    df = pd.read_csv(file_path, encoding=encoding, sep=delimiter, on_bad_lines="skip")
    df.columns = [str(c).strip() for c in df.columns]
    meta = {"encoding": encoding, "delimiter": delimiter}
    return df, meta


def parse_excel(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    xl = pd.ExcelFile(file_path)
    sheets = xl.sheet_names
    if len(sheets) == 1:
        df = xl.parse(sheets[0])
    else:
        frames = []
        for sheet in sheets:
            frame = xl.parse(sheet)
            frame["_sheet"] = sheet
            frames.append(frame)
        df = pd.concat(frames, ignore_index=True)
    df.columns = [str(c).strip() for c in df.columns]
    return df, {"sheets": sheets}


def flatten_json(data: Any, prefix: str = "", separator: str = "_") -> Dict:
    """Recursively flatten nested JSON using separator (default underscore)."""
    result = {}
    if isinstance(data, dict):
        for key, value in data.items():
            new_key = f"{prefix}{separator}{key}" if prefix else str(key)
            if isinstance(value, (dict, list)):
                result.update(flatten_json(value, new_key, separator))
            else:
                result[new_key] = value
    elif isinstance(data, list):
        for i, item in enumerate(data):
            new_key = f"{prefix}{separator}{i}" if prefix else str(i)
            if isinstance(item, (dict, list)):
                result.update(flatten_json(item, new_key, separator))
            else:
                result[new_key] = item
    else:
        result[prefix] = data
    return result


def parse_json(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        if not data:
            df = pd.DataFrame()
        else:
            df = pd.json_normalize(data, sep="_")
    elif isinstance(data, dict):
        if not data:
            df = pd.DataFrame([{}])
        else:
            df = pd.DataFrame([flatten_json(data)])
    else:
        df = pd.DataFrame([{"value": data}])
    return df, {"original_type": type(data).__name__, "record_count": len(df)}


def parse_jsonl(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    records = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except Exception:
                    pass
    if records:
        df = pd.json_normalize(records, sep="_")
    else:
        df = pd.DataFrame()
    return df, {"line_count": len(records)}


def parse_xml(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    try:
        df = pd.read_xml(file_path)
        return df, {"method": "pandas"}
    except Exception:
        try:
            from lxml import etree
            tree = etree.parse(file_path)
            root = tree.getroot()
            records = []
            for child in root:
                record = {}
                for c in child:
                    tag = c.tag.split("}")[-1]  # strip namespace
                    record[tag] = c.text
                if record:
                    records.append(record)
            if records:
                df = pd.DataFrame(records)
            else:
                # Try to parse root attributes or text
                attrs = dict(root.attrib)
                if attrs:
                    df = pd.DataFrame([attrs])
                else:
                    df = pd.DataFrame([{"tag": root.tag.split("}")[-1], "text": root.text or ""}])
            return df, {"method": "lxml"}
        except Exception as e:
            raise ValueError(f"XML parsing failed: {e}")


def parse_yaml(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    try:
        import yaml
    except ImportError:
        raise ValueError("PyYAML not installed. Run: pip install pyyaml")
    with open(file_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if data is None:
        return pd.DataFrame([{"value": "empty"}]), {}
    if isinstance(data, list):
        if not data:
            df = pd.DataFrame()
        else:
            df = pd.json_normalize(data, sep="_")
    elif isinstance(data, dict):
        df = pd.DataFrame([flatten_json(data)])
    else:
        df = pd.DataFrame([{"value": data}])
    return df, {"original_type": type(data).__name__}


def parse_txt(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    lines = [l for l in text.splitlines() if l.strip()]
    df = pd.DataFrame({"line_number": range(1, len(lines) + 1), "text": lines})
    return df, {"total_lines": len(lines), "total_chars": len(text)}


def parse_pdf(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            pages.append({"page": i + 1, "text": text.strip(), "char_count": len(text)})
        df = pd.DataFrame(pages)
        return df, {"page_count": len(reader.pages)}
    except Exception as e:
        df = pd.DataFrame([{"page": 1, "text": f"Could not parse PDF: {e}", "char_count": 0}])
        return df, {"error": str(e)}


def parse_docx(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    try:
        from docx import Document
        doc = Document(file_path)
        paras = [
            {"paragraph": i + 1, "text": p.text.strip()}
            for i, p in enumerate(doc.paragraphs)
            if p.text.strip()
        ]
        if not paras:
            paras = [{"paragraph": 1, "text": ""}]
        df = pd.DataFrame(paras)
        return df, {"paragraph_count": len(doc.paragraphs)}
    except Exception as e:
        df = pd.DataFrame([{"paragraph": 1, "text": f"Error: {e}"}])
        return df, {"error": str(e)}


def parse_image(file_path: str) -> Tuple[pd.DataFrame, Dict]:
    """
    Convert an image into an ML-ready feature DataFrame.

    Output columns (one row per image):
      - r_0000 … r_N, g_0000 … g_N, b_0000 … b_N  — normalised [0,1] pixel values
        from a TARGET_SIZE×TARGET_SIZE RGB resize (N = TARGET_SIZE²)
      - orig_width, orig_height, orig_format, color_mode, file_size_kb
      - brightness, contrast, red_mean, green_mean, blue_mean (channel stats)
      - ocr_text  (if pytesseract is available and text is detected)
    """
    TARGET_SIZE = 64  # resize to 64×64 → 4 096 pixels × 3 channels = 12 288 features

    try:
        from PIL import Image as PILImage
    except ImportError:
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        df = pd.DataFrame([{
            "filename": os.path.basename(file_path),
            "file_size_kb": round(file_size / 1024, 1),
            "error": "Pillow not installed — run: pip install Pillow",
        }])
        return df, {"error": "Pillow not installed"}

    try:
        img = PILImage.open(file_path)
        width, height = img.size
        mode = img.mode
        fmt = (img.format or os.path.splitext(file_path)[1].upper().lstrip(".")).upper()
        file_size = os.path.getsize(file_path)

        # ── ML feature extraction ──────────────────────────────────────────────
        img_rgb = img.convert("RGB")
        img_resized = img_rgb.resize((TARGET_SIZE, TARGET_SIZE), PILImage.LANCZOS)
        arr = np.array(img_resized, dtype=np.float32) / 255.0  # shape (64, 64, 3), values in [0, 1]

        n_pixels = TARGET_SIZE * TARGET_SIZE
        r_flat = arr[:, :, 0].flatten()
        g_flat = arr[:, :, 1].flatten()
        b_flat = arr[:, :, 2].flatten()

        record: Dict[str, Any] = {}
        for i in range(n_pixels):
            record[f"r_{i:04d}"] = round(float(r_flat[i]), 5)
            record[f"g_{i:04d}"] = round(float(g_flat[i]), 5)
            record[f"b_{i:04d}"] = round(float(b_flat[i]), 5)

        # ── Metadata / image-level features ───────────────────────────────────
        record.update({
            "orig_width":    int(width),
            "orig_height":   int(height),
            "orig_format":   fmt,
            "color_mode":    mode,
            "file_size_kb":  round(file_size / 1024, 1),
            "aspect_ratio":  round(width / height, 4) if height > 0 else None,
            "megapixels":    round(width * height / 1_000_000, 4),
            "brightness":    round(float(arr.mean()), 5),
            "contrast":      round(float(arr.std()), 5),
            "red_mean":      round(float(r_flat.mean()), 5),
            "green_mean":    round(float(g_flat.mean()), 5),
            "blue_mean":     round(float(b_flat.mean()), 5),
            "red_std":       round(float(r_flat.std()), 5),
            "green_std":     round(float(g_flat.std()), 5),
            "blue_std":      round(float(b_flat.std()), 5),
        })

        # ── Optional OCR ───────────────────────────────────────────────────────
        ocr_text = ""
        try:
            import pytesseract
            ocr_text = pytesseract.image_to_string(img).strip()
        except Exception:
            pass
        if ocr_text:
            record["ocr_text"] = ocr_text[:2000]

        df = pd.DataFrame([record])
        meta = {
            "width": width,
            "height": height,
            "format": fmt,
            "color_mode": mode,
            "has_ocr": bool(ocr_text),
            "file_size_bytes": file_size,
            "ml_feature_count": n_pixels * 3,
            "target_size": TARGET_SIZE,
        }
        return df, meta

    except Exception as e:
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        df = pd.DataFrame([{
            "filename": os.path.basename(file_path),
            "file_size_kb": round(file_size / 1024, 1),
            "error": str(e),
        }])
        return df, {"error": str(e)}


def parse_file(file_path: str, original_filename: str) -> Dict[str, Any]:
    """Main entry point. Returns dict with df (serializable), meta, schema, etc."""
    file_type = detect_file_type(original_filename)
    meta: Dict[str, Any] = {"file_type": file_type}
    error = None

    try:
        if file_type == "csv":
            df, m = parse_csv(file_path)
        elif file_type == "tsv":
            df, m = parse_csv(file_path, delimiter="\t")
        elif file_type == "excel":
            df, m = parse_excel(file_path)
        elif file_type == "json":
            df, m = parse_json(file_path)
        elif file_type == "jsonl":
            df, m = parse_jsonl(file_path)
        elif file_type == "xml":
            df, m = parse_xml(file_path)
        elif file_type == "yaml":
            df, m = parse_yaml(file_path)
        elif file_type == "txt":
            df, m = parse_txt(file_path)
        elif file_type == "pdf":
            df, m = parse_pdf(file_path)
        elif file_type == "docx":
            df, m = parse_docx(file_path)
        elif file_type == "image":
            df, m = parse_image(file_path)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")

        meta.update(m)

        # Guard: empty DataFrame
        if df.empty or len(df.columns) == 0:
            df = pd.DataFrame([{"_note": "No data could be extracted from this file"}])

        # Replace inf/nan
        df = df.replace([np.inf, -np.inf], np.nan)

        schema = build_schema_info(df)
        preview = df.head(100).fillna("").astype(str).to_dict(orient="records")

        return {
            "success": True,
            "file_type": file_type,
            "row_count": len(df),
            "column_count": len(df.columns),
            "columns": df.columns.tolist(),
            "schema_info": schema,
            "preview_data": preview,
            "meta": meta,
            "df": df,
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_type": file_type,
            "row_count": 0,
            "column_count": 0,
            "columns": [],
            "schema_info": [],
            "preview_data": [],
            "meta": meta,
            "df": pd.DataFrame(),
        }
