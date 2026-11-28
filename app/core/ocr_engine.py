import io
from typing import Any

import fitz
import numpy as np
from rapidocr_onnxruntime import RapidOCR

from app.core.pdf_engine import _font_kwargs, open_unlocked_pdf

_OCR_INSTANCE: RapidOCR | None = None


def _get_ocr() -> RapidOCR:
    global _OCR_INSTANCE
    if _OCR_INSTANCE is None:
        _OCR_INSTANCE = RapidOCR()
    return _OCR_INSTANCE


def ocr_pdf(pdf_bytes: bytes, dpi: int = 180) -> tuple[bytes, str]:
    """
    100% 離線純記憶體光學文字辨識（RapidOCR ONNX Runtime，內建支援繁中/簡中/英文）：
    - 將每一頁於記憶體內渲染為像素陣列並辨識文字與座標框
    - 在原頁面疊加不可見可搜尋文字層（render_mode=3），產出可全文搜尋與複製的 PDF
    - 同時回傳辨識出的純文字內容
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    safe_dpi = max(100, min(300, int(dpi)))

    ocr = _get_ocr()
    doc = open_unlocked_pdf(pdf_bytes)
    extracted_pages: list[str] = []
    try:
        scale = safe_dpi / 72.0
        for page_idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=safe_dpi, alpha=False)
            img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            )
            result: Any
            result, _ = ocr(img_np)

            page_lines: list[str] = []
            if result:
                for item in result:
                    box, text, _score = item[0], str(item[1]).strip(), item[2]
                    if not text:
                        continue
                    page_lines.append(text)

                    # box 為 4 個頂點 [[x0,y0], [x1,y1], [x2,y2], [x3,y3]]
                    xs = [pt[0] / scale for pt in box]
                    ys = [pt[1] / scale for pt in box]
                    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
                    box_h = max(6.0, y1 - y0)
                    fontsize = max(6.0, min(72.0, box_h * 0.85))
                    page.insert_text(
                        fitz.Point(x0, y1 - box_h * 0.15),
                        text,
                        fontsize=fontsize,
                        **_font_kwargs(text),
                        render_mode=3,  # 不可見但可選取、可搜尋文字層
                        overlay=True,
                    )

            extracted_pages.append(
                f"--- Page {page_idx} ---\n" + "\n".join(page_lines)
            )

        out = io.BytesIO()
        doc.save(out, garbage=4, deflate=True)
        return out.getvalue(), "\n\n".join(extracted_pages)
    finally:
        doc.close()
