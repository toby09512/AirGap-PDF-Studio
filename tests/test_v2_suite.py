import base64
import io
import json
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest import mock

import docx
import fitz
import openpyxl
from PIL import Image, ImageDraw
from pptx import Presentation

import app.main as main_module

from app.core.ocr_engine import ocr_pdf
from app.core.office_engine import (
    excel_to_pdf,
    pdf_to_excel,
    pdf_to_pdfa,
    pdf_to_pptx,
    pdf_to_word,
    pptx_to_pdf,
    word_to_pdf,
)
from app.core.pdf_engine import (
    add_page_numbers,
    add_watermark,
    batch_process_pdfs_zip,
    compress_pdf,
    crop_pdf,
    encrypt_pdf,
    images_to_pdf,
    nup_pdf,
    organize_pdf,
    pdf_to_images_zip,
    remove_pages,
    repair_pdf,
    rotate_pdf,
    run_pipeline,
    split_pdf_to_zip,
    unlock_pdf,
)
from app.core.visual_engine import (
    apply_annotations,
    compare_pdfs,
    get_pdf_info,
    render_page_png,
    search_pdf_text,
)
from tests.test_api import request
from tests.test_pdf_engine import make_pdf_bytes


def _make_sample_png(width: int = 240, height: int = 120, color=(40, 120, 220)) -> bytes:
    im = Image.new("RGB", (width, height), color)
    draw = ImageDraw.Draw(im)
    draw.rectangle([10, 10, width - 10, height - 10], outline=(255, 255, 255), width=4)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _make_image_only_pdf_with_text(text: str = "AIRGAP OCR 2026") -> bytes:
    """建立僅含點陣圖（底層無任何文字層）的 PDF，以驗證離線 OCR 真實辨識能力。"""
    src = fitz.open()
    try:
        p = src.new_page(width=420, height=180)
        p.insert_text((36, 105), text, fontsize=34, color=(0, 0, 0))
        pix = p.get_pixmap(dpi=200, alpha=False)
        png_bytes = pix.tobytes("png")
    finally:
        src.close()

    img_pdf = fitz.open()
    try:
        p2 = img_pdf.new_page(width=420, height=180)
        p2.insert_image(p2.rect, stream=png_bytes)
        buf = io.BytesIO()
        img_pdf.save(buf)
        return buf.getvalue()
    finally:
        img_pdf.close()


class TestPhase1Tools(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf3 = make_pdf_bytes(
            ["Page 1 Hello\nSECRET_PIPE_99", "Page 2 Middle", "Page 3 End"],
            metadata={"title": "Phase1", "author": "Tester"},
        )

    def test_split_zip_and_api(self) -> None:
        z_bytes = split_pdf_to_zip(self.pdf3, chunk_size=1)
        with zipfile.ZipFile(io.BytesIO(z_bytes), "r") as zf:
            self.assertEqual(len(zf.namelist()), 3)

        status, _, body = request(
            "POST",
            "/api/split-zip",
            fields=[("chunk_size", "2")],
            files=[("file", "a.pdf", self.pdf3, "application/pdf")],
        )
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(body), "r") as zf:
            self.assertEqual(len(zf.namelist()), 2)

    def test_remove_pages_and_api(self) -> None:
        out = remove_pages(self.pdf3, "2")
        with fitz.open(stream=out, filetype="pdf") as d:
            self.assertEqual(len(d), 2)
            self.assertIn("Page 1", d[0].get_text())
            self.assertIn("Page 3", d[1].get_text())

        with self.assertRaises(ValueError):
            remove_pages(self.pdf3, "1-3")

        status, _, _ = request(
            "POST",
            "/api/remove-pages",
            fields=[("page_range", "1")],
            files=[("file", "a.pdf", self.pdf3, "application/pdf")],
        )
        self.assertEqual(status, 200)

    def test_rotate_and_organize_and_api(self) -> None:
        rot = rotate_pdf(self.pdf3, angle=90, page_range="1, 3")
        with fitz.open(stream=rot, filetype="pdf") as d:
            self.assertEqual(d[0].rotation, 90)
            self.assertEqual(d[1].rotation, 0)
            self.assertEqual(d[2].rotation, 90)

        org = organize_pdf(self.pdf3, [{"page": 3, "rotate": 180}, {"page": 1, "rotate": 0}])
        with fitz.open(stream=org, filetype="pdf") as d:
            self.assertEqual(len(d), 2)
            self.assertIn("Page 3", d[0].get_text())
            self.assertEqual(d[0].rotation, 180)
            self.assertIn("Page 1", d[1].get_text())

        status, _, body = request(
            "POST",
            "/api/organize",
            fields=[("page_ops_json", json.dumps([{"page": 2, "rotate": 90}]))],
            files=[("file", "a.pdf", self.pdf3, "application/pdf")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            self.assertEqual(len(d), 1)
            self.assertEqual(d[0].rotation, 90)

    def test_page_numbers_and_cjk_watermark_and_image_watermark(self) -> None:
        numbered = add_page_numbers(self.pdf3, position="bottom-right", fmt="第 {n} 頁 / 共 {total} 頁")
        with fitz.open(stream=numbered, filetype="pdf") as d:
            self.assertIn("第 1 頁", d[0].get_text())
            self.assertIn("第 3 頁", d[2].get_text())

        wm_cjk = add_watermark(self.pdf3, watermark_text="內部機密", opacity=0.3, position="tile")
        with fitz.open(stream=wm_cjk, filetype="pdf") as d:
            self.assertIn("內部機密", d[0].get_text())

        png = _make_sample_png(120, 60)
        wm_img = add_watermark(self.pdf3, watermark_image_bytes=png, opacity=0.4)
        with fitz.open(stream=wm_img, filetype="pdf") as d:
            self.assertGreaterEqual(len(d[0].get_images()), 1)

    def test_unlock_compress_repair_and_images(self) -> None:
        enc = encrypt_pdf(self.pdf3, "UnlockMe2026!")
        with self.assertRaises(ValueError):
            unlock_pdf(enc, "WrongPass")
        unlocked = unlock_pdf(enc, "UnlockMe2026!")
        with fitz.open(stream=unlocked, filetype="pdf") as d:
            self.assertFalse(d.needs_pass)

        # 建立含較大未壓縮圖的 PDF 驗證壓縮
        big_png = _make_sample_png(1200, 900)
        img_pdf = images_to_pdf([big_png, _make_sample_png(600, 400)], page_size="a4", margin=12)
        with fitz.open(stream=img_pdf, filetype="pdf") as d:
            self.assertEqual(len(d), 2)

        comp = compress_pdf(img_pdf, level="high")
        self.assertGreater(len(comp), 0)
        self.assertLessEqual(len(comp), len(img_pdf))

        rep = repair_pdf(self.pdf3)
        with fitz.open(stream=rep, filetype="pdf") as d:
            self.assertEqual(len(d), 3)

        imgs_zip = pdf_to_images_zip(self.pdf3, img_format="png", dpi=100, page_range="1-2")
        with zipfile.ZipFile(io.BytesIO(imgs_zip), "r") as zf:
            self.assertEqual(sorted(zf.namelist()), ["page_001.png", "page_002.png"])

    def test_chained_pipeline_api(self) -> None:
        steps = [
            {"op": "rotate", "params": {"angle": 90, "page_range": "1"}},
            {"op": "page_numbers", "params": {"position": "bottom-center", "fmt": "{n}/{total}"}},
            {"op": "watermark", "params": {"text": "CHAINED", "opacity": 0.3}},
            {"op": "redact", "params": {"keywords": "SECRET_PIPE_99", "scrub_metadata": True}},
            {"op": "compress", "params": {"level": "low"}},
            {"op": "encrypt", "params": {"password": "PipePass!"}},
        ]
        status, _, body = request(
            "POST",
            "/api/pipeline",
            fields=[("steps_json", json.dumps(steps))],
            files=[("file", "a.pdf", self.pdf3, "application/pdf")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            self.assertTrue(d.needs_pass)
            self.assertGreater(d.authenticate("PipePass!"), 0)
            self.assertEqual(d[0].rotation, 90)
            t0 = d[0].get_text()
            self.assertNotIn("SECRET_PIPE_99", t0)
            self.assertIn("CHAINED", t0)
            self.assertFalse(d.metadata.get("author"))


class TestPhase2VisualTools(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf_a = make_pdf_bytes(["Contract v1\nAmount: $1000\nSECRET_BOX", "Page 2 Same"])
        self.pdf_b = make_pdf_bytes(["Contract v2\nAmount: $2500\nSECRET_BOX", "Page 2 Same"])

    def test_inspect_render_and_search(self) -> None:
        info = get_pdf_info(self.pdf_a, include_thumbnails=True)
        self.assertEqual(info["page_count"], 2)
        self.assertTrue(info["pages"][0]["thumbnail"].startswith("data:image/png;base64,"))

        png = render_page_png(self.pdf_a, page_num=1, zoom=1.2)
        self.assertTrue(png.startswith(b"\x89PNG"))

        hits = search_pdf_text(self.pdf_a, "Contract")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["page"], 1)

        status, _, body = request(
            "POST",
            "/api/search-text",
            fields=[("query", "Amount")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body.decode("utf-8"))["hits"]), 1)

    def test_apply_annotations_and_visual_redaction(self) -> None:
        sig_b64 = "data:image/png;base64," + base64.b64encode(_make_sample_png(120, 40)).decode("ascii")
        # 取得 SECRET_BOX 的正規化位置來測試區域不可逆塗黑
        hits = search_pdf_text(self.pdf_a, "SECRET_BOX")
        x0, y0, x1, y1 = hits[0]["rects"][0]

        anns = [
            {"page": 1, "type": "text", "x": 0.1, "y": 0.5, "text": "Approved 核准", "fontsize": 14, "color": "#10b981"},
            {"page": 1, "type": "highlight", "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.04, "color": "#facc15"},
            {"page": 1, "type": "rect", "x": 0.5, "y": 0.5, "w": 0.2, "h": 0.1, "color": "#ef4444"},
            {"page": 1, "type": "draw", "points": [[0.2, 0.7], [0.3, 0.75], [0.4, 0.7]], "color": "#000000"},
            {"page": 1, "type": "signature", "x": 0.6, "y": 0.75, "w": 0.25, "h": 0.08, "image_b64": sig_b64},
            {"page": 1, "type": "redact_rect", "x": x0 - 0.01, "y": y0 - 0.01, "w": (x1 - x0) + 0.02, "h": (y1 - y0) + 0.02},
        ]
        status, _, body = request(
            "POST",
            "/api/edit",
            fields=[("annotations_json", json.dumps(anns))],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            txt = d[0].get_text()
            self.assertIn("Approved", txt)
            self.assertNotIn("SECRET_BOX", txt)
            self.assertGreaterEqual(len(d[0].get_images()), 1)

    def test_compare_pdfs_api(self) -> None:
        same = compare_pdfs(self.pdf_a, self.pdf_a, dpi=72)
        self.assertTrue(same["identical"])

        status, _, body = request(
            "POST",
            "/api/compare",
            fields=[("dpi", "72")],
            files=[
                ("file_a", "a.pdf", self.pdf_a, "application/pdf"),
                ("file_b", "b.pdf", self.pdf_b, "application/pdf"),
            ],
        )
        self.assertEqual(status, 200)
        rep = json.loads(body.decode("utf-8"))
        self.assertFalse(rep["identical"])
        self.assertTrue(rep["pages"][0]["has_diff"])
        self.assertFalse(rep["pages"][1]["has_diff"])


class TestPhase3OfficePdfaAndOcr(unittest.TestCase):
    def test_word_roundtrip_and_api(self) -> None:
        w = docx.Document()
        w.add_heading("AirGap Word Report 報告", level=1)
        w.add_paragraph("Offline conversion paragraph.")
        tbl = w.add_table(rows=2, cols=2)
        tbl.cell(0, 0).text = "Item"
        tbl.cell(0, 1).text = "Status"
        tbl.cell(1, 0).text = "Security"
        tbl.cell(1, 1).text = "Passed"
        w_buf = io.BytesIO()
        w.save(w_buf)

        status, _, pdf_bytes = request(
            "POST",
            "/api/word-to-pdf",
            files=[("file", "report.docx", w_buf.getvalue(), "application/octet-stream")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=pdf_bytes, filetype="pdf") as d:
            txt = d[0].get_text()
            self.assertIn("AirGap Word Report", txt)
            self.assertIn("Security", txt)

        status2, _, docx_out = request(
            "POST",
            "/api/pdf-to-word",
            files=[("file", "report.pdf", pdf_bytes, "application/pdf")],
        )
        self.assertEqual(status2, 200)
        d2 = docx.Document(io.BytesIO(docx_out))
        all_p = "\n".join(p.text for p in d2.paragraphs)
        self.assertIn("AirGap Word Report", all_p)

    def test_excel_roundtrip_and_api(self) -> None:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Budget"
        ws.append(["Department", "Q1", "Q2"])
        ws.append(["Security", 100, 150])
        x_buf = io.BytesIO()
        wb.save(x_buf)

        status, _, pdf_bytes = request(
            "POST",
            "/api/excel-to-pdf",
            files=[("file", "budget.xlsx", x_buf.getvalue(), "application/octet-stream")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=pdf_bytes, filetype="pdf") as d:
            self.assertIn("Security", d[0].get_text())

        status2, _, xlsx_out = request(
            "POST",
            "/api/pdf-to-excel",
            files=[("file", "budget.pdf", pdf_bytes, "application/pdf")],
        )
        self.assertEqual(status2, 200)
        wb2 = openpyxl.load_workbook(io.BytesIO(xlsx_out))
        self.assertIn("Page_1", wb2.sheetnames)

    def test_pptx_roundtrip_and_api(self) -> None:
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        tb = slide.shapes.add_textbox(1000000, 1000000, 5000000, 1200000)
        tb.text_frame.text = "AirGap Slide Deck 2026"
        p_buf = io.BytesIO()
        prs.save(p_buf)

        status, _, pdf_bytes = request(
            "POST",
            "/api/pptx-to-pdf",
            files=[("file", "deck.pptx", p_buf.getvalue(), "application/octet-stream")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=pdf_bytes, filetype="pdf") as d:
            self.assertIn("AirGap Slide Deck 2026", d[0].get_text())

        for mode in ("visual", "editable"):
            status2, _, pptx_out = request(
                "POST",
                "/api/pdf-to-pptx",
                fields=[("mode", mode)],
                files=[("file", "deck.pdf", pdf_bytes, "application/pdf")],
            )
            self.assertEqual(status2, 200)
            prs2 = Presentation(io.BytesIO(pptx_out))
            self.assertEqual(len(prs2.slides), 1)

    def test_pdf_to_pdfa_api(self) -> None:
        pdf = make_pdf_bytes(["Archival Document"])
        status, _, body = request(
            "POST",
            "/api/pdf-to-pdfa",
            fields=[("conformance", "2b")],
            files=[("file", "a.pdf", pdf, "application/pdf")],
        )
        self.assertEqual(status, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            xmp = d.get_xml_metadata()
            self.assertIn("<pdfaid:part>2</pdfaid:part>", xmp)
            self.assertIn("<pdfaid:conformance>B</pdfaid:conformance>", xmp)

    def test_offline_ocr_on_image_only_pdf_and_api(self) -> None:
        img_only_pdf = _make_image_only_pdf_with_text("AIRGAP OCR 2026")
        with fitz.open(stream=img_only_pdf, filetype="pdf") as before:
            self.assertEqual(before[0].get_text().strip(), "")

        pdf_out, txt_out = ocr_pdf(img_only_pdf, dpi=180)
        self.assertIn("AIRGAP", txt_out.upper())
        with fitz.open(stream=pdf_out, filetype="pdf") as after:
            self.assertIn("AIRGAP", after[0].get_text().upper())

        status, _, body = request(
            "POST",
            "/api/ocr",
            fields=[("output_mode", "text"), ("dpi", "180")],
            files=[("file", "scan.pdf", img_only_pdf, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertIn("AIRGAP", body.decode("utf-8").upper())


class TestV21SecurityAndHardening(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf = make_pdf_bytes(
            ["Security Test Content"],
            metadata={"title": 'Audit & Review <2026> "Top Secret"'},
        )

    def test_security_headers_and_api_no_store(self) -> None:
        status, headers, _ = request("GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(headers.get("x-frame-options"), "DENY")
        self.assertEqual(headers.get("referrer-policy"), "no-referrer")
        self.assertIn("connect-src 'self'", headers.get("content-security-policy", ""))

        st2, api_headers, _ = request(
            "POST",
            "/api/inspect",
            fields=[("include_thumbnails", "false")],
            files=[("file", "a.pdf", self.pdf, "application/pdf")],
        )
        self.assertEqual(st2, 200)
        self.assertIn("no-store", api_headers.get("cache-control", ""))

    def test_encrypted_pdf_returns_friendly_400(self) -> None:
        enc = encrypt_pdf(self.pdf, "LockedPass!")
        for ep in ("/api/inspect", "/api/compress", "/api/to-markdown"):
            st, _, body = request(
                "POST",
                ep,
                files=[("file", "locked.pdf", enc, "application/pdf")],
            )
            self.assertEqual(st, 400, f"{ep} should return 400 for encrypted PDF")
            self.assertIn("解除密碼保護", json.loads(body.decode("utf-8"))["detail"])

    def test_pdfa_xml_escaping_special_chars(self) -> None:
        out = pdf_to_pdfa(self.pdf, conformance="2b")
        with fitz.open(stream=out, filetype="pdf") as d:
            xmp = d.get_xml_metadata()
            self.assertIn("&amp;", xmp)
            self.assertIn("&lt;2026&gt;", xmp)
            # 去除 xpacket PI 後應能以標準 XML 解析器無誤解析
            xml_core = xmp[xmp.index("<x:xmpmeta"):xmp.rindex("</x:xmpmeta>") + len("</x:xmpmeta>")]
            ET.fromstring(xml_core)

    def test_word_and_excel_long_table_cell_no_truncation(self) -> None:
        long_tail = "TAIL_MARKER_999"
        long_text = "This is a very long cell text designed to wrap across multiple lines in PDF output " + long_tail

        w = docx.Document()
        t = w.add_table(rows=1, cols=2)
        t.cell(0, 0).text = "Col1"
        t.cell(0, 1).text = long_text
        w_buf = io.BytesIO()
        w.save(w_buf)
        pdf_from_w = word_to_pdf(w_buf.getvalue())
        with fitz.open(stream=pdf_from_w, filetype="pdf") as d:
            self.assertIn(long_tail, d[0].get_text())

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["Header", "Long Description"])
        ws.append(["Row1", long_text])
        x_buf = io.BytesIO()
        wb.save(x_buf)
        pdf_from_x = excel_to_pdf(x_buf.getvalue())
        with fitz.open(stream=pdf_from_x, filetype="pdf") as d:
            self.assertIn(long_tail, d[0].get_text())

    def test_api_image_watermark_without_text(self) -> None:
        png = _make_sample_png(120, 60)
        st, _, body = request(
            "POST",
            "/api/watermark",
            fields=[("text", ""), ("opacity", "0.4"), ("position", "center")],
            files=[
                ("file", "a.pdf", self.pdf, "application/pdf"),
                ("image_file", "logo.png", png, "image/png"),
            ],
        )
        self.assertEqual(st, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            self.assertGreaterEqual(len(d[0].get_images()), 1)

    def test_upload_size_limit_returns_413(self) -> None:
        with mock.patch.object(main_module, "MAX_UPLOAD_BYTES", 100):
            st, _, body = request(
                "POST",
                "/api/repair",
                files=[("file", "big.pdf", self.pdf, "application/pdf")],
            )
            self.assertEqual(st, 413)
            self.assertIn("安全上限", json.loads(body.decode("utf-8"))["detail"])


class TestV22CropNupAndBatch(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf4 = make_pdf_bytes(
            ["P1 SECRET_B", "P2 Content", "P3 Content", "P4 Content"],
            metadata={"title": "Batch Doc", "author": "Author A"},
        )
        self.pdf2 = make_pdf_bytes(
            ["Second File P1 SECRET_B", "Second File P2"],
            metadata={"title": "Batch Doc 2", "author": "Author B"},
        )

    def test_crop_pdf_percent_pt_and_api(self) -> None:
        with fitz.open(stream=self.pdf4, filetype="pdf") as orig:
            orig_w, orig_h = orig[0].cropbox.width, orig[0].cropbox.height

        cropped = crop_pdf(self.pdf4, top=10, right=10, bottom=10, left=10, unit="percent", page_range="1")
        with fitz.open(stream=cropped, filetype="pdf") as d:
            self.assertAlmostEqual(d[0].cropbox.width, orig_w * 0.8, delta=1.0)
            self.assertAlmostEqual(d[0].cropbox.height, orig_h * 0.8, delta=1.0)
            self.assertAlmostEqual(d[1].cropbox.width, orig_w, delta=0.5)

        st, _, body = request(
            "POST",
            "/api/crop",
            fields=[("top", "20"), ("right", "20"), ("bottom", "20"), ("left", "20"), ("unit", "pt"), ("page_range", "all")],
            files=[("file", "a.pdf", self.pdf4, "application/pdf")],
        )
        self.assertEqual(st, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            self.assertAlmostEqual(d[0].cropbox.width, orig_w - 40.0, delta=1.0)

        st_bad, _, _ = request(
            "POST",
            "/api/crop",
            fields=[("top", "49"), ("unit", "percent")],
            files=[("file", "a.pdf", self.pdf4, "application/pdf")],
        )
        self.assertEqual(st_bad, 400)

    def test_nup_pdf_2in1_4in1_and_api(self) -> None:
        out2 = nup_pdf(self.pdf4, pages_per_sheet=2, orientation="auto", add_border=True)
        with fitz.open(stream=out2, filetype="pdf") as d:
            self.assertEqual(len(d), 2)
            self.assertGreater(d[0].rect.width, d[0].rect.height)  # Landscape A4
            self.assertIn("P1", d[0].get_text())
            self.assertIn("P2", d[0].get_text())

        st, _, body = request(
            "POST",
            "/api/nup",
            fields=[("pages_per_sheet", "4"), ("orientation", "auto"), ("margin", "16"), ("add_border", "true")],
            files=[("file", "a.pdf", self.pdf4, "application/pdf")],
        )
        self.assertEqual(st, 200)
        with fitz.open(stream=body, filetype="pdf") as d:
            self.assertEqual(len(d), 1)
            t = d[0].get_text()
            self.assertIn("P1", t)
            self.assertIn("P4", t)

        st_bad, _, _ = request(
            "POST",
            "/api/nup",
            fields=[("pages_per_sheet", "3")],
            files=[("file", "a.pdf", self.pdf4, "application/pdf")],
        )
        self.assertEqual(st_bad, 400)

    def test_batch_process_zip_encrypt_redact_and_watermark(self) -> None:
        # 1. Batch Watermark via API (including duplicate filename deduplication)
        st, _, body = request(
            "POST",
            "/api/batch",
            fields=[
                ("action", "watermark"),
                ("params_json", json.dumps({"text": "BATCH_WM", "opacity": 0.35})),
            ],
            files=[
                ("files", "doc.pdf", self.pdf4, "application/pdf"),
                ("files", "doc.pdf", self.pdf2, "application/pdf"),
            ],
        )
        self.assertEqual(st, 200)
        with zipfile.ZipFile(io.BytesIO(body), "r") as zf:
            names = sorted(zf.namelist())
            self.assertEqual(names, ["doc_watermark.pdf", "doc_watermark_2.pdf"])
            for name in names:
                with fitz.open(stream=zf.read(name), filetype="pdf") as d:
                    self.assertIn("BATCH_WM", d[0].get_text())

        # 2. Batch Redact + Metadata scrub
        red_zip = batch_process_pdfs_zip(
            [("first.pdf", self.pdf4), ("second.pdf", self.pdf2)],
            action="redact",
            params={"keywords": "SECRET_B", "scrub_metadata": True},
        )
        with zipfile.ZipFile(io.BytesIO(red_zip), "r") as zf:
            for name in zf.namelist():
                with fitz.open(stream=zf.read(name), filetype="pdf") as d:
                    self.assertNotIn("SECRET_B", d[0].get_text())
                    self.assertFalse(d.metadata.get("author"))

        # 3. Batch AES-256 Encrypt
        enc_zip = batch_process_pdfs_zip(
            [("a.pdf", self.pdf4), ("b.pdf", self.pdf2)],
            action="encrypt",
            params={"password": "BatchSecret!"},
        )
        with zipfile.ZipFile(io.BytesIO(enc_zip), "r") as zf:
            for name in zf.namelist():
                with fitz.open(stream=zf.read(name), filetype="pdf") as d:
                    self.assertTrue(d.needs_pass)
                    self.assertGreater(d.authenticate("BatchSecret!"), 0)

        # 4. Invalid action returns 400
        st_bad, _, _ = request(
            "POST",
            "/api/batch",
            fields=[("action", "unknown_op"), ("params_json", "{}")],
            files=[("files", "a.pdf", self.pdf4, "application/pdf")],
        )
        self.assertEqual(st_bad, 400)


if __name__ == "__main__":
    unittest.main()
