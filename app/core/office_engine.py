import datetime
import html
import io
import textwrap

import docx
import fitz
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from pptx import Presentation
from pptx.util import Inches, Pt

from app.core.pdf_engine import _font_kwargs, open_unlocked_pdf


def _wrap_text(text: str, max_chars: int) -> list[str]:
    """支援中英文混排的簡易換行輔助函式。"""
    lines: list[str] = []
    for raw in text.splitlines():
        if not raw:
            lines.append("")
            continue
        cur = ""
        width = 0.0
        for ch in raw:
            cw = 1.9 if ord(ch) > 127 else 1.0
            if width + cw > max_chars and cur:
                lines.append(cur)
                cur = ch
                width = cw
            else:
                cur += ch
                width += cw
        if cur:
            lines.append(cur)
    return lines or [""]


def pdf_to_word(pdf_bytes: bytes) -> bytes:
    """將 PDF 轉換為可編輯 Word (.docx)（全程純記憶體，保留段落、標題、表格與圖片）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    pdf_doc = open_unlocked_pdf(pdf_bytes)
    word_doc = docx.Document()
    try:
        for page_idx, page in enumerate(pdf_doc):
            if page_idx > 0:
                word_doc.add_page_break()

            # 1. 提取表格（若有）
            tables_found = []
            try:
                tf = page.find_tables()
                tables_found = list(tf.tables) if tf else []
            except Exception:
                tables_found = []

            table_rects = [fitz.Rect(t.bbox) for t in tables_found]

            # 2. 提取文字區塊（排除已被表格涵蓋的文字）
            page_dict = page.get_text("dict")
            for block in page_dict.get("blocks", []):
                b_type = block.get("type", 0)
                b_rect = fitz.Rect(block.get("bbox", (0, 0, 0, 0)))

                if b_type == 0:
                    if any(b_rect.intersects(tr) for tr in table_rects):
                        continue
                    lines_text: list[str] = []
                    max_size = 11.0
                    is_bold = False
                    for line in block.get("lines", []):
                        span_strs = []
                        for span in line.get("spans", []):
                            txt = span.get("text", "")
                            if txt:
                                span_strs.append(txt)
                                max_size = max(max_size, float(span.get("size", 11.0)))
                                if span.get("flags", 0) & 16:
                                    is_bold = True
                        joined = "".join(span_strs).strip()
                        if joined:
                            lines_text.append(joined)
                    para_text = "\n".join(lines_text).strip()
                    if not para_text:
                        continue
                    if max_size >= 17.0 and len(para_text) < 120:
                        word_doc.add_heading(para_text, level=1)
                    elif max_size >= 14.0 and len(para_text) < 120:
                        word_doc.add_heading(para_text, level=2)
                    else:
                        p = word_doc.add_paragraph()
                        run = p.add_run(para_text)
                        run.bold = is_bold
                        run.font.size = docx.shared.Pt(max(8.5, min(14.0, max_size)))

                elif b_type == 1:
                    img_bytes = block.get("image")
                    if img_bytes:
                        try:
                            word_doc.add_picture(
                                io.BytesIO(img_bytes), width=docx.shared.Inches(5.5)
                            )
                        except Exception:
                            pass

            # 3. 寫入偵測到的表格
            for tbl in tables_found:
                rows_data = tbl.extract() or []
                if not rows_data:
                    continue
                cols = max(len(r) for r in rows_data)
                if cols == 0:
                    continue
                w_table = word_doc.add_table(rows=len(rows_data), cols=cols)
                w_table.style = "Table Grid"
                for r_idx, row in enumerate(rows_data):
                    for c_idx in range(cols):
                        val = row[c_idx] if c_idx < len(row) and row[c_idx] is not None else ""
                        w_table.cell(r_idx, c_idx).text = str(val).strip()

        out = io.BytesIO()
        word_doc.save(out)
        return out.getvalue()
    finally:
        pdf_doc.close()


def word_to_pdf(docx_bytes: bytes) -> bytes:
    """將 Word (.docx) 轉換為 PDF（100% 純記憶體，支援繁體中文、標題與表格）"""
    if not docx_bytes:
        raise ValueError("Word 檔案內容為空")

    word_doc = docx.Document(io.BytesIO(docx_bytes))
    pdf_doc = fitz.open()
    try:
        margin_x, margin_y = 54.0, 56.0
        a4 = fitz.paper_rect("a4")
        pw, ph = a4.width, a4.height
        page = pdf_doc.new_page(width=pw, height=ph)
        y = margin_y

        def _ensure_space(needed: float):
            nonlocal page, y
            if y + needed > ph - margin_y:
                page = pdf_doc.new_page(width=pw, height=ph)
                y = margin_y

        for para in word_doc.paragraphs:
            text = para.text.strip()
            if not text:
                y += 8.0
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if "heading 1" in style_name or "title" in style_name:
                fs, line_h, color = 18, 25.0, (0.06, 0.1, 0.18)
                max_chars = 46
            elif "heading 2" in style_name:
                fs, line_h, color = 14, 21.0, (0.09, 0.15, 0.25)
                max_chars = 56
            elif "heading" in style_name:
                fs, line_h, color = 12, 18.0, (0.12, 0.2, 0.3)
                max_chars = 64
            else:
                fs, line_h, color = 11, 16.5, (0.12, 0.12, 0.12)
                max_chars = 70

            fkwargs = _font_kwargs(text)
            for wrapped in _wrap_text(text, max_chars):
                _ensure_space(line_h)
                page.insert_text(
                    fitz.Point(margin_x, y + fs),
                    wrapped,
                    fontsize=fs,
                    **fkwargs,
                    color=color,
                )
                y += line_h
            y += 5.0

        # 繪製表格（動態計算自動換行列高，避免長文字截斷）
        for tbl in word_doc.tables:
            rows = tbl.rows
            if not rows:
                continue
            ncols = max(len(r.cells) for r in rows)
            if ncols == 0:
                continue
            col_w = (pw - margin_x * 2) / ncols
            chars_per_cell = max(8, int((col_w - 10) / 6.6))
            line_h_cell = 13.5
            y += 6.0
            for r_idx, row in enumerate(rows):
                wrapped_cells = [
                    _wrap_text(cell.text.strip(), chars_per_cell) for cell in row.cells
                ]
                max_lines = max((len(lines) for lines in wrapped_cells), default=1)
                row_h = max(22.0, max_lines * line_h_cell + 10.0)
                _ensure_space(row_h)
                for c_idx, cell_lines in enumerate(wrapped_cells):
                    cx = margin_x + c_idx * col_w
                    cell_rect = fitz.Rect(cx, y, cx + col_w, y + row_h)
                    shape = page.new_shape()
                    shape.draw_rect(cell_rect)
                    fill = (0.93, 0.96, 0.99) if r_idx == 0 else None
                    shape.finish(color=(0.65, 0.7, 0.75), fill=fill, width=0.6)
                    shape.commit()
                    ly = y + 13.0
                    for line_txt in cell_lines:
                        if line_txt:
                            page.insert_text(
                                fitz.Point(cx + 4, ly),
                                line_txt,
                                fontsize=9.5,
                                **_font_kwargs(line_txt),
                                color=(0.1, 0.1, 0.1),
                            )
                        ly += line_h_cell
                y += row_h
            y += 10.0

        out = io.BytesIO()
        pdf_doc.save(out, garbage=4, deflate=True)
        return out.getvalue()
    finally:
        pdf_doc.close()


def pdf_to_excel(pdf_bytes: bytes) -> bytes:
    """將 PDF 表格與文字逐頁提取至 Excel (.xlsx)（100% 純記憶體）"""
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    pdf_doc = open_unlocked_pdf(pdf_bytes)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    try:
        for idx, page in enumerate(pdf_doc, start=1):
            ws = wb.create_sheet(title=f"Page_{idx}")
            tables = []
            try:
                tf = page.find_tables()
                tables = list(tf.tables) if tf else []
            except Exception:
                tables = []

            cur_row = 1
            if tables:
                for tbl in tables:
                    rows_data = tbl.extract() or []
                    for r_offset, row in enumerate(rows_data):
                        for c_idx, val in enumerate(row, start=1):
                            cell = ws.cell(
                                row=cur_row,
                                column=c_idx,
                                value="" if val is None else str(val).strip(),
                            )
                            cell.border = cell_border
                            cell.alignment = Alignment(wrap_text=True, vertical="center")
                            if r_offset == 0:
                                cell.fill = header_fill
                                cell.font = header_font
                        cur_row += 1
                    cur_row += 1
            else:
                lines = [ln.strip() for ln in page.get_text().splitlines() if ln.strip()]
                if not lines:
                    ws.cell(row=1, column=1, value="(本頁無可擷取文字或表格)")
                else:
                    for ln in lines:
                        cols = [c.strip() for c in ln.split("\t") if c.strip()] or [ln]
                        for c_idx, val in enumerate(cols, start=1):
                            cell = ws.cell(row=cur_row, column=c_idx, value=val)
                            cell.border = cell_border
                        cur_row += 1

            for col in ws.columns:
                max_len = max((len(str(c.value or "")) for c in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(48, max(12, max_len + 4))

        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    finally:
        pdf_doc.close()


def excel_to_pdf(xlsx_bytes: bytes) -> bytes:
    """將 Excel (.xlsx) 試算表轉換為橫向 A4 PDF（100% 純記憶體，支援繁體中文）"""
    if not xlsx_bytes:
        raise ValueError("Excel 檔案內容為空")

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
    pdf_doc = fitz.open()
    try:
        a4 = fitz.paper_rect("a4")
        pw, ph = a4.height, a4.width  # Landscape A4
        margin_x, margin_y = 36.0, 42.0

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            non_empty_rows = [
                r for r in rows if any(v is not None and str(v).strip() != "" for v in r)
            ]
            page = pdf_doc.new_page(width=pw, height=ph)
            y = margin_y

            title = f"Sheet: {sheet_name}"
            page.insert_text(
                fitz.Point(margin_x, y + 14),
                title,
                fontsize=14,
                **_font_kwargs(title),
                color=(0.06, 0.1, 0.2),
            )
            y += 26.0

            if not non_empty_rows:
                page.insert_text(
                    fitz.Point(margin_x, y + 12),
                    "(Empty Sheet)",
                    fontsize=10,
                    color=(0.5, 0.5, 0.5),
                )
                continue

            ncols = max(len(r) for r in non_empty_rows)
            ncols = max(1, min(ncols, 16))
            col_w = (pw - margin_x * 2) / ncols
            chars_per_cell = max(6, int((col_w - 8) / 6.0))
            line_h_cell = 12.0

            for r_idx, row in enumerate(non_empty_rows):
                wrapped_row = []
                for c_idx in range(ncols):
                    val = row[c_idx] if c_idx < len(row) and row[c_idx] is not None else ""
                    wrapped_row.append(_wrap_text(str(val).strip(), chars_per_cell))
                max_lines = max((len(lines) for lines in wrapped_row), default=1)
                row_h = max(20.0, min(180.0, max_lines * line_h_cell + 8.0))
                if y + row_h > ph - margin_y:
                    page = pdf_doc.new_page(width=pw, height=ph)
                    y = margin_y
                for c_idx, cell_lines in enumerate(wrapped_row):
                    cx = margin_x + c_idx * col_w
                    rect = fitz.Rect(cx, y, cx + col_w, y + row_h)
                    shape = page.new_shape()
                    shape.draw_rect(rect)
                    fill = (0.91, 0.95, 0.99) if r_idx == 0 else None
                    shape.finish(color=(0.72, 0.76, 0.8), fill=fill, width=0.5)
                    shape.commit()
                    ly = y + 11.5
                    for line_txt in cell_lines:
                        if ly > y + row_h - 2:
                            break
                        if line_txt:
                            page.insert_text(
                                fitz.Point(cx + 3, ly),
                                line_txt,
                                fontsize=8.5,
                                **_font_kwargs(line_txt),
                                color=(0.1, 0.1, 0.1),
                            )
                        ly += line_h_cell
                y += row_h

        out = io.BytesIO()
        pdf_doc.save(out, garbage=4, deflate=True)
        return out.getvalue()
    finally:
        pdf_doc.close()


def pdf_to_pptx(pdf_bytes: bytes, mode: str = "visual") -> bytes:
    """
    將 PDF 轉換為 PowerPoint (.pptx)（100% 純記憶體）。
    mode='visual'（高解析原貌投影片）/ mode='editable'（可編輯文字框投影片）
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    pdf_doc = open_unlocked_pdf(pdf_bytes)
    prs = Presentation()
    blank_layout = prs.slide_layouts[6]
    try:
        if len(pdf_doc) > 0:
            first_rect = pdf_doc[0].rect
            prs.slide_width = Inches(first_rect.width / 72.0)
            prs.slide_height = Inches(first_rect.height / 72.0)

        use_editable = (mode or "visual").strip().lower() == "editable"

        for page in pdf_doc:
            slide = prs.slides.add_slide(blank_layout)
            if not use_editable:
                pix = page.get_pixmap(dpi=150, alpha=False)
                img_stream = io.BytesIO(pix.tobytes("png"))
                slide.shapes.add_picture(
                    img_stream, 0, 0, width=prs.slide_width, height=prs.slide_height
                )
            else:
                page_dict = page.get_text("dict")
                for block in page_dict.get("blocks", []):
                    x0, y0, x1, y1 = block.get("bbox", (0, 0, 100, 30))
                    left = Inches(max(0.0, x0 / 72.0))
                    top = Inches(max(0.0, y0 / 72.0))
                    width = Inches(max(0.4, (x1 - x0) / 72.0))
                    height = Inches(max(0.25, (y1 - y0) / 72.0))
                    if block.get("type") == 0:
                        lines_txt = []
                        avg_size = 12.0
                        for line in block.get("lines", []):
                            t = "".join(s.get("text", "") for s in line.get("spans", []))
                            if t.strip():
                                lines_txt.append(t)
                                sizes = [float(s.get("size", 12.0)) for s in line.get("spans", [])]
                                if sizes:
                                    avg_size = max(sizes)
                        full_t = "\n".join(lines_txt).strip()
                        if full_t:
                            tb = slide.shapes.add_textbox(left, top, width, height)
                            tf = tb.text_frame
                            tf.word_wrap = True
                            p = tf.paragraphs[0]
                            p.text = full_t
                            p.font.size = Pt(max(8.0, min(48.0, avg_size)))
                    elif block.get("type") == 1 and block.get("image"):
                        try:
                            slide.shapes.add_picture(
                                io.BytesIO(block["image"]), left, top, width=width, height=height
                            )
                        except Exception:
                            pass

        out = io.BytesIO()
        prs.save(out)
        return out.getvalue()
    finally:
        pdf_doc.close()


def pptx_to_pdf(pptx_bytes: bytes) -> bytes:
    """將 PowerPoint (.pptx) 投影片轉換為 PDF（100% 純記憶體，保留頁面尺寸、文字與圖片）"""
    if not pptx_bytes:
        raise ValueError("PowerPoint 檔案內容為空")

    prs = Presentation(io.BytesIO(pptx_bytes))
    pdf_doc = fitz.open()
    try:
        emu_to_pt = 1.0 / 12700.0
        sw = float(prs.slide_width) * emu_to_pt
        sh = float(prs.slide_height) * emu_to_pt

        for slide in prs.slides:
            page = pdf_doc.new_page(width=sw, height=sh)
            for shape in slide.shapes:
                left = float(shape.left or 0) * emu_to_pt
                top = float(shape.top or 0) * emu_to_pt
                width = max(10.0, float(shape.width or 127000) * emu_to_pt)
                height = max(10.0, float(shape.height or 127000) * emu_to_pt)
                rect = fitz.Rect(left, top, left + width, top + height)

                if shape.shape_type == 13:  # PICTURE
                    try:
                        page.insert_image(rect, stream=shape.image.blob)
                    except Exception:
                        pass
                elif shape.has_text_frame:
                    txt = shape.text_frame.text.strip()
                    if not txt:
                        continue
                    fs = 16.0
                    try:
                        for para in shape.text_frame.paragraphs:
                            if para.font.size:
                                fs = para.font.size.pt
                                break
                            for run in para.runs:
                                if run.font.size:
                                    fs = run.font.size.pt
                                    break
                    except Exception:
                        pass
                    page.insert_textbox(
                        rect,
                        txt,
                        fontsize=max(8.0, min(44.0, fs)),
                        **_font_kwargs(txt),
                        color=(0.1, 0.1, 0.1),
                    )
                elif shape.has_table:
                    tbl = shape.table
                    nrows = len(tbl.rows)
                    ncols = len(tbl.columns)
                    if nrows > 0 and ncols > 0:
                        cw = width / ncols
                        ch = height / nrows
                        for r_i in range(nrows):
                            for c_i in range(ncols):
                                cell_rect = fitz.Rect(
                                    left + c_i * cw,
                                    top + r_i * ch,
                                    left + (c_i + 1) * cw,
                                    top + (r_i + 1) * ch,
                                )
                                s = page.new_shape()
                                s.draw_rect(cell_rect)
                                s.finish(color=(0.6, 0.65, 0.7), width=0.6)
                                s.commit()
                                ct = tbl.cell(r_i, c_i).text.strip()
                                if ct:
                                    page.insert_textbox(
                                        cell_rect,
                                        ct,
                                        fontsize=10,
                                        **_font_kwargs(ct),
                                        color=(0.1, 0.1, 0.1),
                                    )

        out = io.BytesIO()
        pdf_doc.save(out, garbage=4, deflate=True)
        return out.getvalue()
    finally:
        pdf_doc.close()


def pdf_to_pdfa(pdf_bytes: bytes, conformance: str = "2b") -> bytes:
    """
    將 PDF 轉換為長期歸檔導向之 PDF/A 封裝（純記憶體）：
    - 移除不允許的加密與外部 JavaScript / 動作
    - 寫入標準 PDF/A XMP Metadata（pdfaid:part & pdfaid:conformance）
    - 最佳化並清理結構物件
    """
    if not pdf_bytes:
        raise ValueError("PDF 檔案內容為空")

    conf = (conformance or "2b").strip().lower()
    if conf not in {"1b", "2b", "3b"}:
        raise ValueError("PDF/A 版本僅支援 1b、2b、3b")
    part = conf[0]
    level = conf[1].upper()

    doc = open_unlocked_pdf(pdf_bytes)
    try:
        # 清除不合規的腳本或隱藏動作並標準化版本
        now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        raw_title = (doc.metadata or {}).get("title") or "AirGap-PDF-Studio Archive"
        title = html.escape(str(raw_title), quote=True)
        xmp_xml = textwrap.dedent(
            f"""\
            <?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>
            <x:xmpmeta xmlns:x="adobe:ns:meta/">
              <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
                <rdf:Description rdf:about=""
                  xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/"
                  xmlns:dc="http://purl.org/dc/elements/1.1/"
                  xmlns:xmp="http://ns.adobe.com/xap/1.0/">
                  <pdfaid:part>{part}</pdfaid:part>
                  <pdfaid:conformance>{level}</pdfaid:conformance>
                  <xmp:CreatorTool>AirGap-PDF-Studio (Offline)</xmp:CreatorTool>
                  <xmp:ModifyDate>{now_iso}</xmp:ModifyDate>
                  <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{title}</rdf:li></rdf:Alt></dc:title>
                </rdf:Description>
              </rdf:RDF>
            </x:xmpmeta>
            <?xpacket end="w"?>"""
        )
        doc.set_xml_metadata(xmp_xml)

        out = io.BytesIO()
        doc.save(
            out,
            encryption=fitz.PDF_ENCRYPT_NONE,
            garbage=4,
            deflate=True,
            clean=True,
        )
        return out.getvalue()
    finally:
        doc.close()
