import base64
import difflib
import io
from typing import Any

import fitz
from PIL import Image, ImageChops

from app.core.pdf_engine import _font_kwargs


def _hex_to_rgb01(
    hex_color: str | None,
    default: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[float, float, float]:
    if not hex_color:
        return default
    s = hex_color.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return default
    try:
        return (
            int(s[0:2], 16) / 255.0,
            int(s[2:4], 16) / 255.0,
            int(s[4:6], 16) / 255.0,
        )
    except ValueError:
        return default


def _decode_data_uri_bytes(data_uri: str) -> bytes:
    if not data_uri:
        raise ValueError("圖片資料為空")
    if "," in data_uri:
        data_uri = data_uri.split(",", 1)[1]
    return base64.b64decode(data_uri)


def get_pdf_info(
    pdf_bytes: bytes,
    include_thumbnails: bool = True,
    thumb_width: int = 180,
) -> dict[str, Any]:
    """回傳 PDF 頁數、Metadata 與每頁縮圖（純記憶體 Base64 Data URI）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        pages_info: list[dict[str, Any]] = []
        for idx, page in enumerate(doc):
            rect = page.rect
            item: dict[str, Any] = {
                "page": idx + 1,
                "width": round(rect.width, 2),
                "height": round(rect.height, 2),
                "rotation": page.rotation,
            }
            if include_thumbnails:
                scale = max(0.1, min(1.5, thumb_width / max(rect.width, 1.0)))
                pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
                item["thumbnail"] = f"data:image/png;base64,{b64}"
            pages_info.append(item)

        return {
            "page_count": len(doc),
            "is_encrypted": bool(doc.is_encrypted),
            "metadata": doc.metadata or {},
            "pages": pages_info,
        }
    finally:
        doc.close()


def render_page_png(pdf_bytes: bytes, page_num: int = 1, zoom: float = 1.5) -> bytes:
    """渲染單一頁面（1-indexed）為 PNG 位元組（供閱讀器與互動編輯器使用）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    safe_zoom = max(0.3, min(4.0, float(zoom)))

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        total = len(doc)
        if page_num < 1 or page_num > total:
            raise ValueError(f"頁碼超出範圍：{page_num}（共 {total} 頁）")
        pix = doc[page_num - 1].get_pixmap(
            matrix=fitz.Matrix(safe_zoom, safe_zoom), alpha=False
        )
        return pix.tobytes("png")
    finally:
        doc.close()


def search_pdf_text(pdf_bytes: bytes, query: str) -> list[dict[str, Any]]:
    """搜尋 PDF 全文並回傳每頁命中的正規化座標（0~1）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    clean_q = (query or "").strip()
    if not clean_q:
        raise ValueError("請輸入搜尋關鍵字")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        hits: list[dict[str, Any]] = []
        for idx, page in enumerate(doc):
            rects = page.search_for(clean_q)
            if rects:
                pw = max(page.rect.width, 1.0)
                ph = max(page.rect.height, 1.0)
                norm_rects = [
                    [
                        round(r.x0 / pw, 4),
                        round(r.y0 / ph, 4),
                        round(r.x1 / pw, 4),
                        round(r.y1 / ph, 4),
                    ]
                    for r in rects
                ]
                hits.append(
                    {
                        "page": idx + 1,
                        "count": len(rects),
                        "rects": norm_rects,
                    }
                )
        return hits
    finally:
        doc.close()


def apply_annotations(pdf_bytes: bytes, annotations: list[dict[str, Any]]) -> bytes:
    """
    將前端互動編輯器／電子簽名產生的標註永久寫入 PDF（純記憶體）。
    座標皆採相對頁面寬高的正規化比例（0.0 ~ 1.0）。
    支援 type: text, highlight, rect, draw, signature, image, redact_rect
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not annotations:
        raise ValueError("尚未新增任何編輯標註或簽名")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        total = len(doc)
        pages_to_apply_redact: set[int] = set()

        for ann in annotations:
            page_num = int(ann.get("page", 1))
            if page_num < 1 or page_num > total:
                raise ValueError(f"標註頁碼超出範圍：{page_num}")
            page = doc[page_num - 1]
            pw, ph = page.rect.width, page.rect.height
            ann_type = (ann.get("type") or "").strip().lower()

            if ann_type == "text":
                text = str(ann.get("text", "")).strip()
                if not text:
                    continue
                x = float(ann.get("x", 0.1)) * pw
                y = float(ann.get("y", 0.1)) * ph
                fontsize = max(6, min(96, int(ann.get("fontsize", 16))))
                color = _hex_to_rgb01(ann.get("color"), (0.05, 0.05, 0.05))
                page.insert_text(
                    fitz.Point(x, y + fontsize),
                    text,
                    fontsize=fontsize,
                    **_font_kwargs(text),
                    color=color,
                    overlay=True,
                )

            elif ann_type == "highlight":
                x = float(ann.get("x", 0)) * pw
                y = float(ann.get("y", 0)) * ph
                w = float(ann.get("w", 0.1)) * pw
                h = float(ann.get("h", 0.03)) * ph
                color = _hex_to_rgb01(ann.get("color"), (1.0, 0.92, 0.23))
                opacity = max(0.1, min(0.8, float(ann.get("opacity", 0.38))))
                shape = page.new_shape()
                shape.draw_rect(fitz.Rect(x, y, x + w, y + h))
                shape.finish(color=None, fill=color, fill_opacity=opacity)
                shape.commit(overlay=True)

            elif ann_type == "rect":
                x = float(ann.get("x", 0)) * pw
                y = float(ann.get("y", 0)) * ph
                w = float(ann.get("w", 0.1)) * pw
                h = float(ann.get("h", 0.1)) * ph
                color = _hex_to_rgb01(ann.get("color"), (0.94, 0.27, 0.27))
                stroke_w = max(0.5, min(12.0, float(ann.get("width", 2.0))))
                shape = page.new_shape()
                shape.draw_rect(fitz.Rect(x, y, x + w, y + h))
                shape.finish(color=color, width=stroke_w)
                shape.commit(overlay=True)

            elif ann_type == "draw":
                pts = ann.get("points") or []
                if len(pts) < 2:
                    continue
                color = _hex_to_rgb01(ann.get("color"), (0.05, 0.05, 0.05))
                stroke_w = max(0.5, min(16.0, float(ann.get("width", 2.5))))
                fitz_pts = [fitz.Point(float(px) * pw, float(py) * ph) for px, py in pts]
                shape = page.new_shape()
                shape.draw_polyline(fitz_pts)
                shape.finish(color=color, width=stroke_w, lineCap=1, lineJoin=1)
                shape.commit(overlay=True)

            elif ann_type in ("signature", "image"):
                img_bytes = _decode_data_uri_bytes(str(ann.get("image_b64", "")))
                x = float(ann.get("x", 0.1)) * pw
                y = float(ann.get("y", 0.1)) * ph
                w = float(ann.get("w", 0.25)) * pw
                h = float(ann.get("h", 0.1)) * ph
                page.insert_image(
                    fitz.Rect(x, y, x + w, y + h), stream=img_bytes, overlay=True
                )

            elif ann_type == "redact_rect":
                x = float(ann.get("x", 0)) * pw
                y = float(ann.get("y", 0)) * ph
                w = float(ann.get("w", 0.1)) * pw
                h = float(ann.get("h", 0.05)) * ph
                page.add_redact_annot(fitz.Rect(x, y, x + w, y + h), fill=(0, 0, 0))
                pages_to_apply_redact.add(page_num - 1)

        for p_idx in pages_to_apply_redact:
            doc[p_idx].apply_redactions()

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True, clean=True)
        return output.getvalue()
    finally:
        doc.close()


def compare_pdfs(pdf_bytes_a: bytes, pdf_bytes_b: bytes, dpi: int = 100) -> dict[str, Any]:
    """
    雙檔並排比對：逐頁產生文字 Diff 與視覺像素差異紅框標記圖（全程純記憶體）。
    """
    if not pdf_bytes_a or not pdf_bytes_b:
        raise ValueError("請上傳兩個有效的 PDF 檔案進行比對")

    doc_a = fitz.open(stream=pdf_bytes_a, filetype="pdf")
    doc_b = fitz.open(stream=pdf_bytes_b, filetype="pdf")
    try:
        len_a, len_b = len(doc_a), len(doc_b)
        max_pages = max(len_a, len_b)
        page_results: list[dict[str, Any]] = []
        total_added = 0
        total_removed = 0

        for idx in range(max_pages):
            text_a = doc_a[idx].get_text() if idx < len_a else ""
            text_b = doc_b[idx].get_text() if idx < len_b else ""
            diff_lines = list(
                difflib.unified_diff(
                    text_a.splitlines(),
                    text_b.splitlines(),
                    fromfile=f"A (p.{idx + 1})",
                    tofile=f"B (p.{idx + 1})",
                    lineterm="",
                )
            )
            added = sum(
                1
                for ln in diff_lines
                if ln.startswith("+") and not ln.startswith("+++")
            )
            removed = sum(
                1
                for ln in diff_lines
                if ln.startswith("-") and not ln.startswith("---")
            )
            total_added += added
            total_removed += removed

            img_a = (
                Image.open(
                    io.BytesIO(doc_a[idx].get_pixmap(dpi=dpi, alpha=False).tobytes("png"))
                ).convert("RGB")
                if idx < len_a
                else None
            )
            img_b = (
                Image.open(
                    io.BytesIO(doc_b[idx].get_pixmap(dpi=dpi, alpha=False).tobytes("png"))
                ).convert("RGB")
                if idx < len_b
                else None
            )

            if img_a is None and img_b is not None:
                img_a = Image.new("RGB", img_b.size, (255, 255, 255))
            elif img_b is None and img_a is not None:
                img_b = Image.new("RGB", img_a.size, (255, 255, 255))

            assert img_a is not None and img_b is not None
            if img_a.size != img_b.size:
                img_b = img_b.resize(img_a.size, Image.Resampling.BILINEAR)

            diff_img = ImageChops.difference(img_a, img_b).convert("L")
            mask = diff_img.point(lambda p: 255 if p > 18 else 0)
            diff_pixels = mask.histogram()[255]
            total_pixels = max(1, mask.size[0] * mask.size[1])
            diff_percent = round(diff_pixels * 100.0 / total_pixels, 2)

            highlight = img_b.copy()
            red_overlay = Image.new("RGB", img_b.size, (239, 68, 68))
            blended_red = Image.blend(img_b, red_overlay, 0.55)
            highlight.paste(blended_red, mask=mask)

            def _to_b64(im: Image.Image) -> str:
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                return "data:image/png;base64," + base64.b64encode(
                    buf.getvalue()
                ).decode("ascii")

            page_results.append(
                {
                    "page": idx + 1,
                    "added_lines": added,
                    "removed_lines": removed,
                    "diff_percent": diff_percent,
                    "has_diff": diff_percent > 0.0 or added > 0 or removed > 0,
                    "text_diff": "\n".join(diff_lines[:120]),
                    "img_a": _to_b64(img_a),
                    "img_b": _to_b64(img_b),
                    "img_diff": _to_b64(highlight),
                }
            )

        return {
            "pages_a": len_a,
            "pages_b": len_b,
            "total_added_lines": total_added,
            "total_removed_lines": total_removed,
            "identical": all(not p["has_diff"] for p in page_results),
            "pages": page_results,
        }
    finally:
        doc_a.close()
        doc_b.close()
