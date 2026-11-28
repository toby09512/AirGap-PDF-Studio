import asyncio
import json
import unittest
from typing import Iterable

import fitz

from app.main import app
from tests.test_pdf_engine import make_pdf_bytes


def _build_multipart_body(
    fields: Iterable[tuple[str, str]] = (),
    files: Iterable[tuple[str, str, bytes, str]] = (),
    boundary: str = "----AirGapTestBoundary7MA4YWxkTrZu0gW",
) -> tuple[bytes, str]:
    """純記憶體組裝 multipart/form-data 請求內容，無須外部 HTTP 套件。"""
    parts: list[bytes] = []
    b_bound = boundary.encode("ascii")

    for name, value in fields:
        parts.append(
            b"--"
            + b_bound
            + b"\r\n"
            + f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8")
            + value.encode("utf-8")
            + b"\r\n"
        )

    for field_name, filename, content, content_type in files:
        parts.append(
            b"--"
            + b_bound
            + b"\r\n"
            + f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode(
                "utf-8"
            )
            + f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
            + content
            + b"\r\n"
        )

    parts.append(b"--" + b_bound + b"--\r\n")
    body = b"".join(parts)
    return body, f"multipart/form-data; boundary={boundary}"


async def _asgi_request(
    method: str,
    path: str,
    body: bytes = b"",
    content_type: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """直接呼叫 FastAPI ASGI app，全程純記憶體且零網路相依。"""
    headers: list[tuple[bytes, bytes]] = [(b"host", b"testserver")]
    if content_type:
        headers.append((b"content-type", content_type.encode("ascii")))
    if body:
        headers.append((b"content-length", str(len(body)).encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }

    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def send(message):
        nonlocal status_code, resp_headers
        if message["type"] == "http.response.start":
            status_code = message["status"]
            resp_headers = {
                k.decode("latin-1").lower(): v.decode("latin-1")
                for k, v in message.get("headers", [])
            }
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    return status_code, resp_headers, b"".join(chunks)


def request(
    method: str,
    path: str,
    fields: Iterable[tuple[str, str]] = (),
    files: Iterable[tuple[str, str, bytes, str]] = (),
) -> tuple[int, dict[str, str], bytes]:
    body = b""
    content_type = None
    if fields or files:
        body, content_type = _build_multipart_body(fields=fields, files=files)
    return asyncio.run(_asgi_request(method, path, body=body, content_type=content_type))


class TestFastApiRoutes(unittest.TestCase):
    def setUp(self) -> None:
        self.pdf_a = make_pdf_bytes(
            [
                "AirGap API Test\nToken: SECRET_API_999\nKeep This Text",
                "Second Page",
                "Third Page",
            ],
            metadata={"title": "Secret Doc", "author": "Agent Zero"},
        )
        self.pdf_b = make_pdf_bytes(["Doc B Page 1", "Doc B Page 2"])

    def test_home_page(self) -> None:
        status, headers, body = request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        html = body.decode("utf-8")
        self.assertIn("AirGap-PDF-Studio", html)
        self.assertIn('rel="icon"', html)

    def test_api_merge_success_and_400(self) -> None:
        status, headers, body = request(
            "POST",
            "/api/merge",
            files=[
                ("files", "a.pdf", self.pdf_a, "application/pdf"),
                ("files", "b.pdf", self.pdf_b, "application/pdf"),
            ],
        )
        self.assertEqual(status, 200)
        self.assertIn("merged.pdf", headers.get("content-disposition", ""))
        with fitz.open(stream=body, filetype="pdf") as doc:
            self.assertEqual(len(doc), 5)

        status_1, _, err_body_1 = request(
            "POST",
            "/api/merge",
            files=[("files", "only_one.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status_1, 400)
        self.assertIn("detail", json.loads(err_body_1.decode("utf-8")))

        status_empty, _, _ = request(
            "POST",
            "/api/merge",
            files=[
                ("files", "a.pdf", self.pdf_a, "application/pdf"),
                ("files", "empty.pdf", b"", "application/pdf"),
            ],
        )
        self.assertEqual(status_empty, 400)

    def test_api_split_success_and_400(self) -> None:
        status, headers, body = request(
            "POST",
            "/api/split",
            fields=[("page_range", "1, 3")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertIn("split.pdf", headers.get("content-disposition", ""))
        with fitz.open(stream=body, filetype="pdf") as doc:
            self.assertEqual(len(doc), 2)

        status_bad, _, _ = request(
            "POST",
            "/api/split",
            fields=[("page_range", "99")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status_bad, 400)

    def test_api_encrypt_success_and_400(self) -> None:
        status, headers, body = request(
            "POST",
            "/api/encrypt",
            fields=[("password", "MyPass2026!")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertIn("encrypted_aes256.pdf", headers.get("content-disposition", ""))
        with fitz.open(stream=body, filetype="pdf") as doc:
            self.assertTrue(doc.needs_pass)
            self.assertGreater(doc.authenticate("MyPass2026!"), 0)

        status_blank_pw, _, _ = request(
            "POST",
            "/api/encrypt",
            fields=[("password", "   ")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status_blank_pw, 400)

        status_empty_file, _, _ = request(
            "POST",
            "/api/encrypt",
            fields=[("password", "MyPass2026!")],
            files=[("file", "empty.pdf", b"", "application/pdf")],
        )
        self.assertEqual(status_empty_file, 400)

    def test_api_redact_success_and_400(self) -> None:
        status, headers, body = request(
            "POST",
            "/api/redact",
            fields=[("keywords", "SECRET_API_999"), ("scrub_metadata", "true")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertIn("redacted_sanitized.pdf", headers.get("content-disposition", ""))
        with fitz.open(stream=body, filetype="pdf") as doc:
            self.assertNotIn("SECRET_API_999", doc[0].get_text())
            self.assertIn("Keep This Text", doc[0].get_text())
            self.assertFalse(doc.metadata.get("author"))

        status_empty, _, _ = request(
            "POST",
            "/api/redact",
            fields=[("keywords", "SECRET"), ("scrub_metadata", "true")],
            files=[("file", "empty.pdf", b"", "application/pdf")],
        )
        self.assertEqual(status_empty, 400)

    def test_api_watermark_success_and_400(self) -> None:
        status, headers, body = request(
            "POST",
            "/api/watermark",
            fields=[("text", "INTERNAL ONLY")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertIn("watermarked.pdf", headers.get("content-disposition", ""))
        with fitz.open(stream=body, filetype="pdf") as doc:
            for page in doc:
                self.assertIn("INTERNAL ONLY", page.get_text())

        status_blank, _, _ = request(
            "POST",
            "/api/watermark",
            fields=[("text", "   ")],
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status_blank, 400)

        status_empty_file, _, _ = request(
            "POST",
            "/api/watermark",
            fields=[("text", "INTERNAL ONLY")],
            files=[("file", "empty.pdf", b"", "application/pdf")],
        )
        self.assertEqual(status_empty_file, 400)

    def test_api_to_markdown_success_and_400(self) -> None:
        status, headers, body = request(
            "POST",
            "/api/to-markdown",
            files=[("file", "a.pdf", self.pdf_a, "application/pdf")],
        )
        self.assertEqual(status, 200)
        self.assertIn("extracted.md", headers.get("content-disposition", ""))
        md = body.decode("utf-8")
        self.assertIn("AirGap API Test", md)
        self.assertIn("Third Page", md)

        status_empty, _, _ = request(
            "POST",
            "/api/to-markdown",
            files=[("file", "empty.pdf", b"", "application/pdf")],
        )
        self.assertEqual(status_empty, 400)


if __name__ == "__main__":
    unittest.main()
