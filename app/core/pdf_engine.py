import io
import math
import os
import re
import zipfile
from typing import Any

import fitz
import pymupdf4llm
from PIL import Image

_CJK_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\msjh.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\mingliu.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansTC-Regular.ttf",
)
_DETECTED_CJK_FONT: str | None = next(
    (p for p in _CJK_FONT_CANDIDATES if os.path.isfile(p)), None
)


def _has_non_ascii(text: str) -> bool:
    return any(ord(ch) > 127 for ch in text)


def _select_fontname(text: str) -> str:
    """若含非 ASCII（如繁體中文）改用比例中文字型或 china-t，否則使用 helv。"""
    if not _has_non_ascii(text):
        return "helv"
    return "cjkprop" if _DETECTED_CJK_FONT else "china-t"


def _font_kwargs(text: str) -> dict[str, str]:
    """回傳適用於 PyMuPDF insert_text / insert_textbox 的字型參數，兼顧中英混排比例美觀。"""
    if not _has_non_ascii(text):
        return {"fontname": "helv"}
    if _DETECTED_CJK_FONT:
        return {"fontname": "cjkprop", "fontfile": _DETECTED_CJK_FONT}
    return {"fontname": "china-t"}


def open_unlocked_pdf(pdf_bytes: bytes) -> fitz.Document:
    """開啟 PDF 位元組流並驗證未受密碼鎖定，避免底層拋出模糊的 500 錯誤。"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"無法解析 PDF 檔案，檔案可能已損毀或格式不正確：{exc}") from exc
    if doc.needs_pass:
        doc.close()
        raise ValueError("此 PDF 受密碼保護，請先使用「解除密碼保護 (Unlock PDF)」解鎖後再處理")
    return doc


def parse_page_range(page_range: str, total_pages: int) -> list[int]:
    """
    將 1-indexed 頁碼範圍字串（如 '1-3, 5, 7-9' 或 'all'）解析為 0-indexed 頁碼清單。
    """
    if total_pages <= 0:
        raise ValueError("PDF 檔案沒有任何頁面")
    if not page_range or not page_range.strip():
        raise ValueError("請輸入頁碼範圍（例如：1-3, 5）")

    cleaned = page_range.strip().lower()
    if cleaned == "all":
        return list(range(total_pages))

    selected_pages: list[int] = []
    for raw_part in page_range.split(","):
        part = raw_part.strip()
        if not part:
            continue
        if "-" in part:
            pieces = part.split("-", 1)
            start_str, end_str = pieces[0].strip(), pieces[1].strip()
            if not start_str.isdigit() or not end_str.isdigit():
                raise ValueError(f"無效的頁碼範圍格式：'{part}'")
            start = max(1, int(start_str))
            end = min(total_pages, int(end_str))
            if start > end:
                raise ValueError(f"起始頁碼大於結束頁碼：'{part}'")
            selected_pages.extend(range(start - 1, end))
        else:
            if not part.isdigit():
                raise ValueError(f"無效的頁碼：'{part}'")
            p = int(part)
            if 1 <= p <= total_pages:
                selected_pages.append(p - 1)

    if not selected_pages:
        raise ValueError(f"頁碼超出範圍（本檔案共 {total_pages} 頁）")
    return selected_pages


def merge_pdfs(pdf_bytes_list: list[bytes]) -> bytes:
    """合併多個 PDF 檔案（全程記憶體內處理）"""
    if not pdf_bytes_list or len(pdf_bytes_list) < 2:
        raise ValueError("請至少提供 2 個 PDF 檔案進行合併")

    merged_doc = fitz.open()
    try:
        for idx, pdf_bytes in enumerate(pdf_bytes_list, start=1):
            if not pdf_bytes:
                raise ValueError(f"第 {idx} 個檔案為空")
            doc = open_unlocked_pdf(pdf_bytes)
            try:
                merged_doc.insert_pdf(doc)
            finally:
                doc.close()

        output = io.BytesIO()
        merged_doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        merged_doc.close()


def split_pdf(pdf_bytes: bytes, page_range: str) -> bytes:
    """
    提取指定頁碼範圍（支援格式如 '1-3, 5, 7-9'，頁碼從 1 開始）
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not page_range or not page_range.strip():
        raise ValueError("請輸入頁碼範圍（例如：1-3, 5）")

    src_doc = open_unlocked_pdf(pdf_bytes)
    new_doc = fitz.open()
    try:
        selected_pages = parse_page_range(page_range, len(src_doc))
        for page_idx in selected_pages:
            new_doc.insert_pdf(src_doc, from_page=page_idx, to_page=page_idx)

        output = io.BytesIO()
        new_doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        new_doc.close()
        src_doc.close()


def split_pdf_to_zip(pdf_bytes: bytes, chunk_size: int = 1) -> bytes:
    """依固定頁數（預設每 1 頁）拆分為多份 PDF 並以純記憶體 ZIP 打包回傳"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if chunk_size < 1:
        raise ValueError("每檔頁數必須大於或等於 1")

    src_doc = open_unlocked_pdf(pdf_bytes)
    try:
        total = len(src_doc)
        if total == 0:
            raise ValueError("PDF 檔案沒有任何頁面")

        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            part_idx = 1
            for start in range(0, total, chunk_size):
                end = min(start + chunk_size - 1, total - 1)
                part_doc = fitz.open()
                try:
                    part_doc.insert_pdf(src_doc, from_page=start, to_page=end)
                    pdf_out = io.BytesIO()
                    part_doc.save(pdf_out, garbage=4, deflate=True)
                    fname = (
                        f"page_{start + 1:03d}.pdf"
                        if start == end
                        else f"part_{part_idx:03d}_p{start + 1}-{end + 1}.pdf"
                    )
                    zf.writestr(fname, pdf_out.getvalue())
                    part_idx += 1
                finally:
                    part_doc.close()
        return zip_buf.getvalue()
    finally:
        src_doc.close()


def remove_pages(pdf_bytes: bytes, page_range: str) -> bytes:
    """刪除指定頁碼範圍（例如 '2, 4-5'）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not page_range or not page_range.strip():
        raise ValueError("請輸入要刪除的頁碼範圍（例如：2, 4-5）")

    src_doc = open_unlocked_pdf(pdf_bytes)
    new_doc = fitz.open()
    try:
        total = len(src_doc)
        to_remove = set(parse_page_range(page_range, total))
        kept = [i for i in range(total) if i not in to_remove]
        if not kept:
            raise ValueError("不可刪除全部頁面，請至少保留 1 頁")

        for idx in kept:
            new_doc.insert_pdf(src_doc, from_page=idx, to_page=idx)

        output = io.BytesIO()
        new_doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        new_doc.close()
        src_doc.close()


def rotate_pdf(pdf_bytes: bytes, angle: int = 90, page_range: str = "all") -> bytes:
    """旋轉指定頁面或全部頁面（角度必須為 90 的倍數）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if angle % 90 != 0:
        raise ValueError("旋轉角度必須為 90 的倍數（90、180、270）")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        target_pages = set(parse_page_range(page_range or "all", len(doc)))
        for idx in target_pages:
            page = doc[idx]
            page.set_rotation((page.rotation + angle) % 360)

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        doc.close()


def organize_pdf(pdf_bytes: bytes, page_ops: list[dict[str, Any]]) -> bytes:
    """
    依指定順序重排、複製、刪除與旋轉頁面。
    page_ops 範例：[{"page": 3, "rotate": 90}, {"page": 1, "rotate": 0}]（1-indexed）
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not page_ops:
        raise ValueError("至少須保留 1 個頁面")

    src_doc = open_unlocked_pdf(pdf_bytes)
    new_doc = fitz.open()
    try:
        total = len(src_doc)
        for op in page_ops:
            page_num = int(op.get("page", 0))
            rotate_delta = int(op.get("rotate", 0))
            if page_num < 1 or page_num > total:
                raise ValueError(f"無效的頁碼：{page_num}（共 {total} 頁）")
            if rotate_delta % 90 != 0:
                raise ValueError(f"無效的旋轉角度：{rotate_delta}")

            new_doc.insert_pdf(src_doc, from_page=page_num - 1, to_page=page_num - 1)
            if rotate_delta % 360 != 0:
                inserted_page = new_doc[-1]
                inserted_page.set_rotation((inserted_page.rotation + rotate_delta) % 360)

        output = io.BytesIO()
        new_doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        new_doc.close()
        src_doc.close()


def add_page_numbers(
    pdf_bytes: bytes,
    position: str = "bottom-center",
    start_number: int = 1,
    fmt: str = "{n} / {total}",
    fontsize: int = 11,
    margin: float = 28.0,
) -> bytes:
    """在每一頁指定位置加上頁碼（支援自訂格式如 '第 {n} 頁 / 共 {total} 頁'）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if fontsize < 6 or fontsize > 72:
        raise ValueError("字體大小須介於 6 至 72 之間")

    valid_positions = {
        "bottom-center",
        "bottom-right",
        "bottom-left",
        "top-center",
        "top-right",
        "top-left",
    }
    pos = (position or "bottom-center").strip().lower()
    if pos not in valid_positions:
        raise ValueError(f"不支援的頁碼位置：{position}")

    template = fmt if fmt and fmt.strip() else "{n} / {total}"

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        total = len(doc)
        for idx, page in enumerate(doc):
            num = start_number + idx
            label = template.replace("{n}", str(num)).replace("{total}", str(total))
            rect = page.rect

            if "top" in pos:
                y0, y1 = margin * 0.5, margin * 0.5 + fontsize * 2.0
            else:
                y0, y1 = rect.height - margin - fontsize * 1.4, rect.height - margin * 0.3

            box = fitz.Rect(margin, y0, rect.width - margin, y1)
            align = (
                fitz.TEXT_ALIGN_LEFT
                if "left" in pos
                else fitz.TEXT_ALIGN_RIGHT
                if "right" in pos
                else fitz.TEXT_ALIGN_CENTER
            )
            page.insert_textbox(
                box,
                label,
                fontsize=fontsize,
                **_font_kwargs(label),
                color=(0.25, 0.25, 0.25),
                align=align,
                overlay=True,
            )

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        doc.close()


def encrypt_pdf(
    pdf_bytes: bytes,
    password: str,
    owner_password: str | None = None,
    allow_print: bool = True,
    allow_copy: bool = False,
) -> bytes:
    """使用 AES-256 演算法加密 PDF"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not password:
        raise ValueError("請輸入加密密碼")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        perms = fitz.PDF_PERM_ACCESSIBILITY
        if allow_print:
            perms |= fitz.PDF_PERM_PRINT
        if allow_copy:
            perms |= fitz.PDF_PERM_COPY

        output = io.BytesIO()
        doc.save(
            output,
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=owner_password or password,
            permissions=perms,
        )
        return output.getvalue()
    finally:
        doc.close()


def unlock_pdf(pdf_bytes: bytes, password: str) -> bytes:
    """輸入已知開啟密碼，解除 PDF 加密保護並輸出無密碼版本"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        if doc.needs_pass:
            if not password:
                raise ValueError("此 PDF 受密碼保護，請輸入開啟密碼")
            if doc.authenticate(password) == 0:
                raise ValueError("密碼錯誤，無法解鎖此 PDF")

        output = io.BytesIO()
        doc.save(output, encryption=fitz.PDF_ENCRYPT_NONE, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        doc.close()


def redact_and_sanitize_pdf(
    pdf_bytes: bytes, keywords: list[str], scrub_metadata: bool = True
) -> bytes:
    """
    不可逆密文塗黑 (True Redaction) + Metadata 清除
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        clean_keywords = [k.strip() for k in keywords if k and k.strip()]
        for page in doc:
            for kw in clean_keywords:
                areas = page.search_for(kw)
                for rect in areas:
                    page.add_redact_annot(rect, fill=(0, 0, 0))
            if clean_keywords:
                page.apply_redactions()

        if scrub_metadata:
            doc.set_metadata({})
            doc.del_xml_metadata()

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True, clean=True)
        return output.getvalue()
    finally:
        doc.close()


def add_watermark(
    pdf_bytes: bytes,
    watermark_text: str = "",
    opacity: float = 0.35,
    angle: float = -45.0,
    fontsize: int = 36,
    position: str = "center",
    color: tuple[float, float, float] = (0.55, 0.55, 0.55),
    watermark_image_bytes: bytes | None = None,
) -> bytes:
    """在每一頁加上斜向半透明文字或圖片浮水印（使用 Matrix 旋轉矩陣，支援繁體中文）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if watermark_image_bytes is None and (not watermark_text or not watermark_text.strip()):
        raise ValueError("請輸入浮水印文字")

    safe_opacity = max(0.05, min(1.0, float(opacity)))
    safe_fontsize = max(8, min(144, int(fontsize)))

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        if watermark_image_bytes:
            # 圖片浮水印：於純記憶體套用透明度並縮放貼上
            img = Image.open(io.BytesIO(watermark_image_bytes)).convert("RGBA")
            alpha = img.getchannel("A")
            alpha = alpha.point(lambda a: int(a * safe_opacity))
            img.putalpha(alpha)
            if angle % 360 != 0:
                img = img.rotate(-angle, expand=True, resample=Image.Resampling.BICUBIC)
            img_buf = io.BytesIO()
            img.save(img_buf, format="PNG")
            wm_png = img_buf.getvalue()
            iw, ih = img.size

            for page in doc:
                rect = page.rect
                target_w = rect.width * 0.45
                target_h = target_w * (ih / max(iw, 1))
                cx, cy = rect.width * 0.5, rect.height * 0.5
                if position == "top-left":
                    cx, cy = rect.width * 0.25, rect.height * 0.2
                elif position == "top-right":
                    cx, cy = rect.width * 0.75, rect.height * 0.2
                elif position == "bottom-left":
                    cx, cy = rect.width * 0.25, rect.height * 0.8
                elif position == "bottom-right":
                    cx, cy = rect.width * 0.75, rect.height * 0.8

                box = fitz.Rect(
                    cx - target_w / 2,
                    cy - target_h / 2,
                    cx + target_w / 2,
                    cy + target_h / 2,
                )
                page.insert_image(box, stream=wm_png, overlay=True)
        else:
            clean_text = watermark_text.strip()
            fkwargs = _font_kwargs(clean_text)
            for page in doc:
                rect = page.rect
                if position == "tile":
                    points = [
                        fitz.Point(rect.width * fx, rect.height * fy)
                        for fx in (0.15, 0.55)
                        for fy in (0.28, 0.58, 0.85)
                    ]
                elif position == "top-left":
                    points = [fitz.Point(rect.width * 0.1, rect.height * 0.2)]
                elif position == "top-right":
                    points = [fitz.Point(rect.width * 0.55, rect.height * 0.2)]
                elif position == "bottom-left":
                    points = [fitz.Point(rect.width * 0.1, rect.height * 0.85)]
                elif position == "bottom-right":
                    points = [fitz.Point(rect.width * 0.55, rect.height * 0.85)]
                else:
                    points = [fitz.Point(rect.width * 0.22, rect.height * 0.65)]

                for text_point in points:
                    page.insert_text(
                        text_point,
                        clean_text,
                        fontsize=safe_fontsize,
                        **fkwargs,
                        color=color,
                        fill_opacity=safe_opacity,
                        morph=(text_point, fitz.Matrix(angle)),
                        overlay=True,
                    )

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        doc.close()


def compress_pdf(pdf_bytes: bytes, level: str = "medium") -> bytes:
    """
    壓縮 PDF 檔案大小（全程純記憶體處理）。
    level: 'low'（無損結構清理）、'medium'（平衡重採樣）、'high'（極致壓縮）
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    lvl = (level or "medium").strip().lower()
    if lvl not in {"low", "medium", "high"}:
        raise ValueError("壓縮等級僅支援 low、medium、high")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        if lvl in {"medium", "high"}:
            max_dim = 1600 if lvl == "medium" else 1000
            jpeg_quality = 75 if lvl == "medium" else 48
            processed_xrefs: set[int] = set()

            for page in doc:
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    smask = img_info[1]
                    if xref in processed_xrefs or smask != 0:
                        continue
                    processed_xrefs.add(xref)
                    try:
                        base_img = doc.extract_image(xref)
                        raw_bytes = base_img.get("image")
                        if not raw_bytes:
                            continue
                        pil_img = Image.open(io.BytesIO(raw_bytes))
                        if pil_img.mode not in ("RGB", "L"):
                            pil_img = pil_img.convert("RGB")
                        w, h = pil_img.size
                        if max(w, h) > max_dim:
                            scale = max_dim / float(max(w, h))
                            pil_img = pil_img.resize(
                                (max(1, int(w * scale)), max(1, int(h * scale))),
                                Image.Resampling.LANCZOS,
                            )
                        re_buf = io.BytesIO()
                        pil_img.save(re_buf, format="JPEG", quality=jpeg_quality, optimize=True)
                        new_bytes = re_buf.getvalue()
                        if len(new_bytes) < len(raw_bytes):
                            page.replace_image(xref, stream=new_bytes)
                    except Exception:
                        continue

        output = io.BytesIO()
        doc.save(
            output,
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
        )
        return output.getvalue()
    finally:
        doc.close()


def repair_pdf(pdf_bytes: bytes) -> bytes:
    """修復損壞的 PDF 結構與交叉參考表（純記憶體重建）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    src_doc = open_unlocked_pdf(pdf_bytes)
    try:
        output = io.BytesIO()
        try:
            src_doc.save(output, garbage=4, deflate=True, clean=True)
            return output.getvalue()
        except Exception:
            rebuilt = fitz.open()
            try:
                rebuilt.insert_pdf(src_doc)
                out2 = io.BytesIO()
                rebuilt.save(out2, garbage=4, deflate=True, clean=True)
                return out2.getvalue()
            finally:
                rebuilt.close()
    finally:
        src_doc.close()


def pdf_to_images_zip(
    pdf_bytes: bytes,
    img_format: str = "jpg",
    dpi: int = 150,
    page_range: str = "all",
) -> bytes:
    """將 PDF 頁面轉為高解析 JPG 或 PNG 圖片並以純記憶體 ZIP 打包"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    fmt = (img_format or "jpg").strip().lower()
    if fmt == "jpeg":
        fmt = "jpg"
    if fmt not in {"jpg", "png"}:
        raise ValueError("圖片格式僅支援 jpg 或 png")
    if dpi < 50 or dpi > 600:
        raise ValueError("DPI 解析度須介於 50 至 600 之間")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        pages = parse_page_range(page_range or "all", len(doc))
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for idx in pages:
                pix = doc[idx].get_pixmap(dpi=dpi, alpha=False)
                if fmt == "png":
                    img_bytes = pix.tobytes("png")
                else:
                    img_bytes = pix.tobytes("jpeg", jpg_quality=90)
                zf.writestr(f"page_{idx + 1:03d}.{fmt}", img_bytes)
        return zip_buf.getvalue()
    finally:
        doc.close()


def images_to_pdf(
    images_bytes_list: list[bytes],
    page_size: str = "fit",
    margin: float = 0.0,
) -> bytes:
    """將多張圖片（JPG/PNG/WebP/TIFF/BMP）於純記憶體合併轉換為單一 PDF"""
    if not images_bytes_list:
        raise ValueError("請至少上傳 1 張圖片")

    mode = (page_size or "fit").strip().lower()
    if mode not in {"fit", "a4", "letter"}:
        raise ValueError("頁面尺寸僅支援 fit、a4、letter")

    doc = fitz.open()
    try:
        for idx, raw in enumerate(images_bytes_list, start=1):
            if not raw:
                raise ValueError(f"第 {idx} 張圖片內容為空")
            pil_img = Image.open(io.BytesIO(raw))
            if pil_img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", pil_img.size, (255, 255, 255))
                if pil_img.mode == "P":
                    pil_img = pil_img.convert("RGBA")
                bg.paste(pil_img, mask=pil_img.split()[-1] if "A" in pil_img.mode else None)
                pil_img = bg
            elif pil_img.mode != "RGB":
                pil_img = pil_img.convert("RGB")

            iw, ih = pil_img.size
            img_buf = io.BytesIO()
            pil_img.save(img_buf, format="JPEG", quality=92)
            jpeg_bytes = img_buf.getvalue()

            if mode == "fit":
                pw = float(iw) + margin * 2
                ph = float(ih) + margin * 2
                page = doc.new_page(width=pw, height=ph)
                rect = fitz.Rect(margin, margin, pw - margin, ph - margin)
            else:
                base_rect = fitz.paper_rect(mode)
                pw, ph = base_rect.width, base_rect.height
                if iw > ih:
                    pw, ph = ph, pw
                page = doc.new_page(width=pw, height=ph)
                avail_w = max(10.0, pw - margin * 2)
                avail_h = max(10.0, ph - margin * 2)
                scale = min(avail_w / max(iw, 1), avail_h / max(ih, 1))
                dw, dh = iw * scale, ih * scale
                x0 = (pw - dw) / 2
                y0 = (ph - dh) / 2
                rect = fitz.Rect(x0, y0, x0 + dw, y0 + dh)

            page.insert_image(rect, stream=jpeg_bytes)

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        doc.close()


def pdf_to_markdown(pdf_bytes: bytes) -> str:
    """將 PDF 轉換為 Markdown"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        return pymupdf4llm.to_markdown(doc, show_progress=False)
    finally:
        doc.close()


def run_pipeline(pdf_bytes: bytes, steps: list[dict[str, Any]]) -> bytes:
    """
    串聯任務管線（Chained Tasks）：依序在純記憶體中執行多個 PDF 操作。
    支援 op: rotate, remove_pages, split, page_numbers, watermark, redact, compress, repair, encrypt
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not steps:
        raise ValueError("請至少新增 1 個串聯處理步驟")

    current = pdf_bytes
    for idx, step in enumerate(steps, start=1):
        op = (step.get("op") or "").strip().lower()
        params = step.get("params") or {}

        if op == "rotate":
            current = rotate_pdf(
                current,
                angle=int(params.get("angle", 90)),
                page_range=str(params.get("page_range", "all")),
            )
        elif op == "remove_pages":
            current = remove_pages(current, str(params.get("page_range", "")))
        elif op == "split":
            current = split_pdf(current, str(params.get("page_range", "")))
        elif op == "page_numbers":
            current = add_page_numbers(
                current,
                position=str(params.get("position", "bottom-center")),
                start_number=int(params.get("start_number", 1)),
                fmt=str(params.get("fmt", "{n} / {total}")),
                fontsize=int(params.get("fontsize", 11)),
            )
        elif op == "watermark":
            current = add_watermark(
                current,
                watermark_text=str(params.get("text", "")),
                opacity=float(params.get("opacity", 0.35)),
                angle=float(params.get("angle", -45)),
                fontsize=int(params.get("fontsize", 36)),
                position=str(params.get("position", "center")),
            )
        elif op == "redact":
            raw_kw = params.get("keywords", "")
            kw_list = (
                raw_kw
                if isinstance(raw_kw, list)
                else [k.strip() for k in str(raw_kw).split(",") if k.strip()]
            )
            current = redact_and_sanitize_pdf(
                current,
                keywords=kw_list,
                scrub_metadata=bool(params.get("scrub_metadata", True)),
            )
        elif op == "compress":
            current = compress_pdf(current, level=str(params.get("level", "medium")))
        elif op == "repair":
            current = repair_pdf(current)
        elif op == "encrypt":
            current = encrypt_pdf(current, password=str(params.get("password", "")))
        else:
            raise ValueError(f"第 {idx} 步包含不支援的操作類型：'{op}'")

    return current


def crop_pdf(
    pdf_bytes: bytes,
    top: float = 0.0,
    right: float = 0.0,
    bottom: float = 0.0,
    left: float = 0.0,
    unit: str = "percent",
    page_range: str = "all",
) -> bytes:
    """
    裁切 PDF 頁面邊距（支援百分比 percent 或點數 pt，全程純記憶體）。
    適合去除掃描黑邊或過寬白邊。
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    u = (unit or "percent").strip().lower()
    if u not in {"percent", "pt"}:
        raise ValueError("裁切單位僅支援 percent（百分比）或 pt（點數）")
    for name, val in (("上", top), ("右", right), ("下", bottom), ("左", left)):
        if val < 0:
            raise ValueError(f"{name}邊裁切數值不可小於 0")
        if u == "percent" and val >= 48:
            raise ValueError(f"{name}邊裁切百分比不可大於或等於 48%")

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        targets = set(parse_page_range(page_range or "all", len(doc)))
        for idx in targets:
            page = doc[idx]
            rect = page.cropbox
            pw, ph = rect.width, rect.height
            if u == "percent":
                dx_l = pw * (left / 100.0)
                dx_r = pw * (right / 100.0)
                dy_t = ph * (top / 100.0)
                dy_b = ph * (bottom / 100.0)
            else:
                dx_l, dx_r, dy_t, dy_b = left, right, top, bottom

            new_x0 = rect.x0 + dx_l
            new_y0 = rect.y0 + dy_t
            new_x1 = rect.x1 - dx_r
            new_y1 = rect.y1 - dy_b
            if (new_x1 - new_x0) < 20.0 or (new_y1 - new_y0) < 20.0:
                raise ValueError(f"第 {idx + 1} 頁裁切範圍過大，剩餘寬高不可小於 20 pt")
            page.set_cropbox(fitz.Rect(new_x0, new_y0, new_x1, new_y1))

        out = io.BytesIO()
        doc.save(out, garbage=4, deflate=True)
        return out.getvalue()
    finally:
        doc.close()


def nup_pdf(
    pdf_bytes: bytes,
    pages_per_sheet: int = 2,
    orientation: str = "auto",
    margin: float = 18.0,
    add_border: bool = True,
) -> bytes:
    """
    多頁合一（N-up 省紙排版，支援 2/4/6/9 合 1，採用向量無損 show_pdf_page）。
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    grid_map = {
        2: (2, 1, "landscape"),
        4: (2, 2, "portrait"),
        6: (3, 2, "landscape"),
        9: (3, 3, "portrait"),
    }
    if pages_per_sheet not in grid_map:
        raise ValueError("每張頁數僅支援 2、4、6 或 9")
    orient = (orientation or "auto").strip().lower()
    if orient not in {"auto", "portrait", "landscape"}:
        raise ValueError("紙張方向僅支援 auto、portrait、landscape")
    safe_margin = max(0.0, min(72.0, float(margin)))

    cols, rows, auto_orient = grid_map[pages_per_sheet]
    final_orient = auto_orient if orient == "auto" else orient
    a4 = fitz.paper_rect("a4")
    sheet_w, sheet_h = (a4.height, a4.width) if final_orient == "landscape" else (a4.width, a4.height)

    src_doc = open_unlocked_pdf(pdf_bytes)
    out_doc = fitz.open()
    try:
        total = len(src_doc)
        if total == 0:
            raise ValueError("PDF 檔案沒有任何頁面")
        gap = max(6.0, safe_margin * 0.5)
        cell_w = (sheet_w - safe_margin * 2 - gap * (cols - 1)) / cols
        cell_h = (sheet_h - safe_margin * 2 - gap * (rows - 1)) / rows
        if cell_w < 20.0 or cell_h < 20.0:
            raise ValueError("邊距設定過大，無法容納多頁排版")

        total_sheets = math.ceil(total / pages_per_sheet)
        for s_idx in range(total_sheets):
            out_page = out_doc.new_page(width=sheet_w, height=sheet_h)
            for slot in range(pages_per_sheet):
                src_idx = s_idx * pages_per_sheet + slot
                if src_idx >= total:
                    break
                r_i = slot // cols
                c_i = slot % cols
                x0 = safe_margin + c_i * (cell_w + gap)
                y0 = safe_margin + r_i * (cell_h + gap)
                cell_rect = fitz.Rect(x0, y0, x0 + cell_w, y0 + cell_h)
                out_page.show_pdf_page(cell_rect, src_doc, src_idx, keep_proportion=True)
                if add_border:
                    shape = out_page.new_shape()
                    shape.draw_rect(cell_rect)
                    shape.finish(color=(0.75, 0.78, 0.82), width=0.5)
                    shape.commit()

        out = io.BytesIO()
        out_doc.save(out, garbage=4, deflate=True)
        return out.getvalue()
    finally:
        out_doc.close()
        src_doc.close()


def _safe_zip_stem(filename: str, fallback: str) -> str:
    base = os.path.basename(filename or "").strip()
    stem = os.path.splitext(base)[0] if base else fallback
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", stem).strip(" ._")
    return cleaned or fallback


def batch_process_pdfs_zip(
    files_list: list[tuple[str, bytes]],
    action: str,
    params: dict[str, Any] | None = None,
) -> bytes:
    """
    批次處理多份 PDF 並於純記憶體打包為單一 ZIP。
    支援 action: compress, watermark, encrypt, redact, page_numbers, rotate, pdfa
    """
    if not files_list:
        raise ValueError("請至少上傳 1 個 PDF 檔案進行批次處理")

    act = (action or "").strip().lower()
    valid_actions = {"compress", "watermark", "encrypt", "redact", "page_numbers", "rotate", "pdfa"}
    if act not in valid_actions:
        raise ValueError(f"不支援的批次操作類型：'{action}'")

    p = params or {}
    zip_buf = io.BytesIO()
    used_names: set[str] = set()

    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, (fname, raw) in enumerate(files_list, start=1):
            if not raw:
                raise ValueError(f"第 {idx} 個檔案（{fname or '未命名'}）內容為空")
            try:
                if act == "compress":
                    out_bytes = compress_pdf(raw, level=str(p.get("level", "medium")))
                elif act == "watermark":
                    out_bytes = add_watermark(
                        raw,
                        watermark_text=str(p.get("text", "")),
                        opacity=float(p.get("opacity", 0.35)),
                        angle=float(p.get("angle", -45)),
                        fontsize=int(p.get("fontsize", 36)),
                        position=str(p.get("position", "center")),
                    )
                elif act == "encrypt":
                    out_bytes = encrypt_pdf(
                        raw,
                        password=str(p.get("password", "")),
                        allow_print=bool(p.get("allow_print", True)),
                        allow_copy=bool(p.get("allow_copy", False)),
                    )
                elif act == "redact":
                    raw_kw = p.get("keywords", "")
                    kw_list = (
                        raw_kw
                        if isinstance(raw_kw, list)
                        else [k.strip() for k in str(raw_kw).split(",") if k.strip()]
                    )
                    out_bytes = redact_and_sanitize_pdf(
                        raw,
                        keywords=kw_list,
                        scrub_metadata=bool(p.get("scrub_metadata", True)),
                    )
                elif act == "page_numbers":
                    out_bytes = add_page_numbers(
                        raw,
                        position=str(p.get("position", "bottom-center")),
                        start_number=int(p.get("start_number", 1)),
                        fmt=str(p.get("fmt", "{n} / {total}")),
                        fontsize=int(p.get("fontsize", 11)),
                    )
                elif act == "rotate":
                    out_bytes = rotate_pdf(
                        raw,
                        angle=int(p.get("angle", 90)),
                        page_range=str(p.get("page_range", "all")),
                    )
                elif act == "pdfa":
                    from app.core.office_engine import pdf_to_pdfa

                    out_bytes = pdf_to_pdfa(raw, conformance=str(p.get("conformance", "2b")))
                else:
                    raise ValueError(f"不支援的批次操作：{act}")
            except ValueError as exc:
                raise ValueError(f"處理「{fname or f'file_{idx}'}」失敗：{exc}") from exc

            stem = _safe_zip_stem(fname, f"file_{idx:03d}")
            out_name = f"{stem}_{act}.pdf"
            counter = 2
            while out_name.lower() in used_names:
                out_name = f"{stem}_{act}_{counter}.pdf"
                counter += 1
            used_names.add(out_name.lower())
            zf.writestr(out_name, out_bytes)

    return zip_buf.getvalue()
