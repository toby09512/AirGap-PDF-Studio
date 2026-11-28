import io
import fitz
import pymupdf4llm


def merge_pdfs(pdf_bytes_list: list[bytes]) -> bytes:
    """合併多個 PDF 檔案（全程記憶體內處理）"""
    if not pdf_bytes_list or len(pdf_bytes_list) < 2:
        raise ValueError("請至少提供 2 個 PDF 檔案進行合併")

    merged_doc = fitz.open()
    try:
        for idx, pdf_bytes in enumerate(pdf_bytes_list, start=1):
            if not pdf_bytes:
                raise ValueError(f"第 {idx} 個檔案為空")
            with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
                merged_doc.insert_pdf(doc)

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

    src_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    new_doc = fitz.open()
    try:
        total_pages = len(src_doc)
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

        for page_idx in selected_pages:
            new_doc.insert_pdf(src_doc, from_page=page_idx, to_page=page_idx)

        output = io.BytesIO()
        new_doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        new_doc.close()
        src_doc.close()


def encrypt_pdf(pdf_bytes: bytes, password: str) -> bytes:
    """使用 AES-256 演算法加密 PDF"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not password:
        raise ValueError("請輸入加密密碼")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        output = io.BytesIO()
        doc.save(
            output,
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password,
            permissions=fitz.PDF_PERM_PRINT | fitz.PDF_PERM_ACCESSIBILITY,
        )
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

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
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


def add_watermark(pdf_bytes: bytes, watermark_text: str) -> bytes:
    """在每一頁加上斜向半透明浮水印（使用 Matrix 旋轉矩陣）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")
    if not watermark_text or not watermark_text.strip():
        raise ValueError("請輸入浮水印文字")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        clean_text = watermark_text.strip()
        for page in doc:
            rect = page.rect
            text_point = fitz.Point(rect.width * 0.22, rect.height * 0.65)
            page.insert_text(
                text_point,
                clean_text,
                fontsize=36,
                color=(0.72, 0.72, 0.72),
                morph=(text_point, fitz.Matrix(-45)),
                overlay=True,
            )

        output = io.BytesIO()
        doc.save(output, garbage=4, deflate=True)
        return output.getvalue()
    finally:
        doc.close()


def pdf_to_markdown(pdf_bytes: bytes) -> str:
    """將 PDF 轉換為 Markdown"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        return pymupdf4llm.to_markdown(doc)
    finally:
        doc.close()
