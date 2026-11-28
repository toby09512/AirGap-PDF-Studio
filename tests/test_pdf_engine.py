import io
import unittest

import fitz

from app.core.pdf_engine import (
    add_watermark,
    encrypt_pdf,
    merge_pdfs,
    pdf_to_markdown,
    redact_and_sanitize_pdf,
    split_pdf,
)


def make_pdf_bytes(
    pages_text: list[str],
    metadata: dict[str, str] | None = None,
) -> bytes:
    """純記憶體產生測試用 PDF 位元組流（絕不寫入磁碟）。"""
    doc = fitz.open()
    try:
        if metadata:
            doc.set_metadata(metadata)
        for text in pages_text:
            page = doc.new_page()
            y = 72
            for line in text.splitlines():
                page.insert_text((72, y), line, fontsize=12)
                y += 24
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()
    finally:
        doc.close()


class TestPdfEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf_a = make_pdf_bytes(
            [
                "AirGap Report Title\nSensitive Token: SECRET_KEY_2026\nPublic Line Page 1",
                "Page 2 Overview Content",
                "Page 3 Appendix Content",
            ],
            metadata={
                "title": "Internal Audit",
                "author": "Classified Author",
                "subject": "Security Review",
            },
        )
        self.pdf_b = make_pdf_bytes(
            [
                "Doc B Page 1",
                "Doc B Page 2",
            ]
        )

    # --- Merge ---
    def test_merge_pdfs_success(self) -> None:
        merged = merge_pdfs([self.pdf_a, self.pdf_b])
        with fitz.open(stream=merged, filetype="pdf") as doc:
            self.assertEqual(len(doc), 5)
            self.assertIn("AirGap Report Title", doc[0].get_text())
            self.assertIn("Page 3 Appendix Content", doc[2].get_text())
            self.assertIn("Doc B Page 1", doc[3].get_text())
            self.assertIn("Doc B Page 2", doc[4].get_text())

    def test_merge_pdfs_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            merge_pdfs([])
        with self.assertRaises(ValueError):
            merge_pdfs([self.pdf_a])
        with self.assertRaises(ValueError):
            merge_pdfs([self.pdf_a, b""])

    # --- Split ---
    def test_split_pdf_ranges_and_single_pages(self) -> None:
        extracted = split_pdf(self.pdf_a, "1, 3")
        with fitz.open(stream=extracted, filetype="pdf") as doc:
            self.assertEqual(len(doc), 2)
            self.assertIn("AirGap Report Title", doc[0].get_text())
            self.assertIn("Page 3 Appendix Content", doc[1].get_text())

        extracted_range = split_pdf(self.pdf_a, "2-3")
        with fitz.open(stream=extracted_range, filetype="pdf") as doc:
            self.assertEqual(len(doc), 2)
            self.assertIn("Page 2 Overview Content", doc[0].get_text())
            self.assertIn("Page 3 Appendix Content", doc[1].get_text())

    def test_split_pdf_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            split_pdf(b"", "1")
        with self.assertRaises(ValueError):
            split_pdf(self.pdf_a, "   ")
        with self.assertRaises(ValueError):
            split_pdf(self.pdf_a, "abc")
        with self.assertRaises(ValueError):
            split_pdf(self.pdf_a, "3-1")
        with self.assertRaises(ValueError):
            split_pdf(self.pdf_a, "99")

    # --- Encrypt ---
    def test_encrypt_pdf_aes256(self) -> None:
        encrypted = encrypt_pdf(self.pdf_a, "StrongPass!2026")
        with fitz.open(stream=encrypted, filetype="pdf") as doc:
            self.assertTrue(doc.needs_pass)
            self.assertEqual(doc.authenticate("WrongPass"), 0)
            self.assertGreater(doc.authenticate("StrongPass!2026"), 0)
            self.assertIn("256-bit AES", doc.metadata.get("encryption", ""))
            self.assertIn("AirGap Report Title", doc[0].get_text())

    def test_encrypt_pdf_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            encrypt_pdf(b"", "Secret123")
        with self.assertRaises(ValueError):
            encrypt_pdf(self.pdf_a, "")

    # --- Redact & Sanitize ---
    def test_redact_and_sanitize_true_redaction_and_metadata_scrub(self) -> None:
        redacted = redact_and_sanitize_pdf(
            self.pdf_a,
            keywords=["SECRET_KEY_2026"],
            scrub_metadata=True,
        )
        with fitz.open(stream=redacted, filetype="pdf") as doc:
            full_text = "\n".join(page.get_text() for page in doc)
            self.assertNotIn("SECRET_KEY_2026", full_text)
            self.assertIn("Public Line Page 1", full_text)
            self.assertFalse(doc.metadata.get("title"))
            self.assertFalse(doc.metadata.get("author"))
            self.assertFalse(doc.metadata.get("subject"))
            self.assertEqual(doc.get_xml_metadata(), "")

    def test_redact_preserves_metadata_when_disabled(self) -> None:
        redacted = redact_and_sanitize_pdf(
            self.pdf_a,
            keywords=["SECRET_KEY_2026"],
            scrub_metadata=False,
        )
        with fitz.open(stream=redacted, filetype="pdf") as doc:
            self.assertNotIn("SECRET_KEY_2026", doc[0].get_text())
            self.assertEqual(doc.metadata.get("author"), "Classified Author")

    def test_redact_metadata_only_when_no_keywords(self) -> None:
        sanitized = redact_and_sanitize_pdf(
            self.pdf_a,
            keywords=[],
            scrub_metadata=True,
        )
        with fitz.open(stream=sanitized, filetype="pdf") as doc:
            self.assertIn("SECRET_KEY_2026", doc[0].get_text())
            self.assertFalse(doc.metadata.get("author"))

    def test_redact_empty_bytes_raises(self) -> None:
        with self.assertRaises(ValueError):
            redact_and_sanitize_pdf(b"", ["SECRET"])

    # --- Watermark ---
    def test_add_watermark_diagonal_on_all_pages(self) -> None:
        watermarked = add_watermark(self.pdf_a, "CONFIDENTIAL // AIRGAP")
        with fitz.open(stream=watermarked, filetype="pdf") as doc:
            self.assertEqual(len(doc), 3)
            for page in doc:
                self.assertIn("CONFIDENTIAL // AIRGAP", page.get_text())
                diagonal_found = False
                for block in page.get_text("dict").get("blocks", []):
                    for line in block.get("lines", []):
                        spans_text = "".join(
                            s.get("text", "") for s in line.get("spans", [])
                        )
                        if "CONFIDENTIAL" in spans_text:
                            dx, dy = line["dir"]
                            if abs(dx) > 0.6 and abs(dy) > 0.6:
                                diagonal_found = True
                self.assertTrue(
                    diagonal_found, "浮水印文字應以斜向矩陣旋轉呈現"
                )

    def test_add_watermark_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            add_watermark(b"", "CONFIDENTIAL")
        with self.assertRaises(ValueError):
            add_watermark(self.pdf_a, "")
        with self.assertRaises(ValueError):
            add_watermark(self.pdf_a, "   ")

    # --- PDF to Markdown ---
    def test_pdf_to_markdown_success(self) -> None:
        md = pdf_to_markdown(self.pdf_a)
        self.assertIsInstance(md, str)
        self.assertIn("AirGap Report Title", md)
        self.assertIn("Page 3 Appendix Content", md)

    def test_pdf_to_markdown_empty_bytes_raises(self) -> None:
        with self.assertRaises(ValueError):
            pdf_to_markdown(b"")


if __name__ == "__main__":
    unittest.main()
