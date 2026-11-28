import json
import os
import sys
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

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
    merge_pdfs,
    nup_pdf,
    organize_pdf,
    pdf_to_images_zip,
    pdf_to_markdown,
    redact_and_sanitize_pdf,
    remove_pages,
    repair_pdf,
    rotate_pdf,
    run_pipeline,
    split_pdf,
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

MAX_UPLOAD_MB = max(1, int(os.getenv("AIRGAP_MAX_UPLOAD_MB", "100")))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

app = FastAPI(title="AirGap-PDF-Studio", version="2.2.0")
if hasattr(sys, "_MEIPASS"):
    BASE_DIR = Path(getattr(sys, "_MEIPASS")) / "app"
else:
    BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

_CSP_POLICY = (
    "default-src 'self'; "
    "img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' 'unsafe-inline'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none';"
)


@app.middleware("http")
async def airgap_security_headers(request: Request, call_next):
    """強制加入離線零殘留安全標頭，禁止外連並阻止瀏覽器快取機敏 PDF。"""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = _CSP_POLICY
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


async def _read_upload(upload: UploadFile) -> bytes:
    """純記憶體讀取上傳檔案，並驗證不超過記憶體安全上限（預設 100 MB）。"""
    data = await upload.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"檔案大小超過本機記憶體安全上限（{MAX_UPLOAD_MB} MB）",
        )
    return data


def _pdf_response(
    content: bytes,
    filename: str,
    extra_headers: dict[str, str] | None = None,
) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if extra_headers:
        headers.update(extra_headers)
    return Response(content=content, media_type="application/pdf", headers=headers)


@app.get("/", response_class=HTMLResponse)
async def serve_home():
    index_path = BASE_DIR / "static" / "index.html"
    return index_path.read_text(encoding="utf-8")


# ==========================
# Phase 1: Organize & Core
# ==========================
@app.post("/api/merge")
async def api_merge(files: List[UploadFile] = File(...)):
    if len(files) < 2:
        raise HTTPException(status_code=400, detail="請至少上傳 2 個 PDF 檔案進行合併")
    try:
        pdf_bytes_list = [await _read_upload(f) for f in files]
        result = await run_in_threadpool(merge_pdfs, pdf_bytes_list)
        return _pdf_response(result, "merged.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/split")
async def api_split(file: UploadFile = File(...), page_range: str = Form(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(split_pdf, raw, page_range)
        return _pdf_response(result, "split.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/split-zip")
async def api_split_zip(file: UploadFile = File(...), chunk_size: int = Form(1)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(split_pdf_to_zip, raw, chunk_size)
        return Response(
            content=result,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="split_pages.zip"'},
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/remove-pages")
async def api_remove_pages(file: UploadFile = File(...), page_range: str = Form(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(remove_pages, raw, page_range)
        return _pdf_response(result, "removed_pages.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rotate")
async def api_rotate(
    file: UploadFile = File(...),
    angle: int = Form(90),
    page_range: str = Form("all"),
):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(rotate_pdf, raw, angle, page_range)
        return _pdf_response(result, "rotated.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/organize")
async def api_organize(file: UploadFile = File(...), page_ops_json: str = Form(...)):
    try:
        page_ops = json.loads(page_ops_json)
        if not isinstance(page_ops, list):
            raise ValueError("頁面設定格式錯誤")
        raw = await _read_upload(file)
        result = await run_in_threadpool(organize_pdf, raw, page_ops)
        return _pdf_response(result, "organized.pdf")
    except HTTPException:
        raise
    except (ValueError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/page-numbers")
async def api_page_numbers(
    file: UploadFile = File(...),
    position: str = Form("bottom-center"),
    start_number: int = Form(1),
    fmt: str = Form("{n} / {total}"),
    fontsize: int = Form(11),
):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(
            add_page_numbers, raw, position, start_number, fmt, fontsize
        )
        return _pdf_response(result, "numbered.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================
# Phase 1: Security
# ==========================
@app.post("/api/encrypt")
async def api_encrypt(
    file: UploadFile = File(...),
    password: str = Form(...),
    allow_print: bool = Form(True),
    allow_copy: bool = Form(False),
):
    if not password.strip():
        raise HTTPException(status_code=400, detail="請輸入加密密碼")
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(
            encrypt_pdf, raw, password, None, allow_print, allow_copy
        )
        return _pdf_response(result, "encrypted_aes256.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/unlock")
async def api_unlock(file: UploadFile = File(...), password: str = Form("")):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(unlock_pdf, raw, password)
        return _pdf_response(result, "unlocked.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/redact")
async def api_redact(
    file: UploadFile = File(...),
    keywords: str = Form(""),
    scrub_metadata: bool = Form(True),
):
    try:
        kw_list = [k.strip() for k in keywords.split(",") if k.strip()]
        raw = await _read_upload(file)
        result = await run_in_threadpool(
            redact_and_sanitize_pdf, raw, kw_list, scrub_metadata
        )
        return _pdf_response(result, "redacted_sanitized.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================
# Phase 1: Optimize & Image
# ==========================
@app.post("/api/compress")
async def api_compress(file: UploadFile = File(...), level: str = Form("medium")):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(compress_pdf, raw, level)
        return _pdf_response(
            result,
            "compressed.pdf",
            extra_headers={
                "X-Original-Size": str(len(raw)),
                "X-Compressed-Size": str(len(result)),
            },
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/repair")
async def api_repair(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(repair_pdf, raw)
        return _pdf_response(result, "repaired.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/watermark")
async def api_watermark(
    file: UploadFile = File(...),
    text: str = Form(""),
    opacity: float = Form(0.35),
    angle: float = Form(-45.0),
    fontsize: int = Form(36),
    position: str = Form("center"),
    image_file: Optional[UploadFile] = File(None),
):
    wm_img_bytes = await _read_upload(image_file) if image_file else None
    if not wm_img_bytes and not text.strip():
        raise HTTPException(status_code=400, detail="請輸入浮水印文字或上傳浮水印圖片")
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(
            add_watermark,
            raw,
            text,
            opacity,
            angle,
            fontsize,
            position,
            (0.55, 0.55, 0.55),
            wm_img_bytes or None,
        )
        return _pdf_response(result, "watermarked.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pdf-to-images")
async def api_pdf_to_images(
    file: UploadFile = File(...),
    img_format: str = Form("jpg"),
    dpi: int = Form(150),
    page_range: str = Form("all"),
):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(pdf_to_images_zip, raw, img_format, dpi, page_range)
        return Response(
            content=result,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="pdf_images.zip"'},
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/images-to-pdf")
async def api_images_to_pdf(
    files: List[UploadFile] = File(...),
    page_size: str = Form("fit"),
    margin: float = Form(0.0),
):
    if not files:
        raise HTTPException(status_code=400, detail="請至少上傳 1 張圖片")
    try:
        raw_list = [await _read_upload(f) for f in files]
        result = await run_in_threadpool(images_to_pdf, raw_list, page_size, margin)
        return _pdf_response(result, "images_to_pdf.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/to-markdown")
async def api_to_markdown(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        md_text = await run_in_threadpool(pdf_to_markdown, raw)
        return Response(
            content=md_text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="extracted.md"'},
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pipeline")
async def api_pipeline(file: UploadFile = File(...), steps_json: str = Form(...)):
    try:
        steps = json.loads(steps_json)
        if not isinstance(steps, list):
            raise ValueError("串聯步驟格式錯誤")
        raw = await _read_upload(file)
        result = await run_in_threadpool(run_pipeline, raw, steps)
        return _pdf_response(result, "chained_output.pdf")
    except HTTPException:
        raise
    except (ValueError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/crop")
async def api_crop(
    file: UploadFile = File(...),
    top: float = Form(0.0),
    right: float = Form(0.0),
    bottom: float = Form(0.0),
    left: float = Form(0.0),
    unit: str = Form("percent"),
    page_range: str = Form("all"),
):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(
            crop_pdf, raw, top, right, bottom, left, unit, page_range
        )
        return _pdf_response(result, "cropped.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/nup")
async def api_nup(
    file: UploadFile = File(...),
    pages_per_sheet: int = Form(2),
    orientation: str = Form("auto"),
    margin: float = Form(18.0),
    add_border: bool = Form(True),
):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(
            nup_pdf, raw, pages_per_sheet, orientation, margin, add_border
        )
        return _pdf_response(result, f"nup_{pages_per_sheet}in1.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/batch")
async def api_batch(
    files: List[UploadFile] = File(...),
    action: str = Form(...),
    params_json: str = Form("{}"),
):
    if not files:
        raise HTTPException(status_code=400, detail="請至少上傳 1 個 PDF 檔案進行批次處理")
    try:
        params = json.loads(params_json) if params_json.strip() else {}
        if not isinstance(params, dict):
            raise ValueError("批次參數格式錯誤")
        files_list = [
            (f.filename or f"file_{i}.pdf", await _read_upload(f))
            for i, f in enumerate(files, start=1)
        ]
        result = await run_in_threadpool(batch_process_pdfs_zip, files_list, action, params)
        safe_act = "".join(ch for ch in action.lower() if ch.isalnum() or ch == "_") or "processed"
        return Response(
            content=result,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="batch_{safe_act}.zip"'},
        )
    except HTTPException:
        raise
    except (ValueError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================
# Phase 2: Visual / Reader / Editor / Compare
# ==========================
@app.post("/api/inspect")
async def api_inspect(
    file: UploadFile = File(...),
    include_thumbnails: bool = Form(True),
    thumb_width: int = Form(180),
):
    try:
        raw = await _read_upload(file)
        info = await run_in_threadpool(get_pdf_info, raw, include_thumbnails, thumb_width)
        return JSONResponse(content=info)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/render-page")
async def api_render_page(
    file: UploadFile = File(...),
    page: int = Form(1),
    zoom: float = Form(1.5),
):
    try:
        raw = await _read_upload(file)
        png = await run_in_threadpool(render_page_png, raw, page, zoom)
        return Response(content=png, media_type="image/png")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/search-text")
async def api_search_text(file: UploadFile = File(...), query: str = Form(...)):
    try:
        raw = await _read_upload(file)
        hits = await run_in_threadpool(search_pdf_text, raw, query)
        return JSONResponse(content={"query": query, "hits": hits})
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/edit")
async def api_edit(file: UploadFile = File(...), annotations_json: str = Form(...)):
    try:
        annotations = json.loads(annotations_json)
        if not isinstance(annotations, list):
            raise ValueError("標註資料格式錯誤")
        raw = await _read_upload(file)
        result = await run_in_threadpool(apply_annotations, raw, annotations)
        return _pdf_response(result, "edited_signed.pdf")
    except HTTPException:
        raise
    except (ValueError, json.JSONDecodeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/compare")
async def api_compare(
    file_a: UploadFile = File(...),
    file_b: UploadFile = File(...),
    dpi: int = Form(100),
):
    try:
        raw_a = await _read_upload(file_a)
        raw_b = await _read_upload(file_b)
        report = await run_in_threadpool(compare_pdfs, raw_a, raw_b, dpi)
        return JSONResponse(content=report)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==========================
# Phase 3: Office Conversions, PDF/A & Offline OCR
# ==========================
@app.post("/api/pdf-to-word")
async def api_pdf_to_word(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(pdf_to_word, raw)
        return Response(
            content=result,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": 'attachment; filename="converted.docx"'},
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/word-to-pdf")
async def api_word_to_pdf(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(word_to_pdf, raw)
        return _pdf_response(result, "word_converted.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pdf-to-excel")
async def api_pdf_to_excel(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(pdf_to_excel, raw)
        return Response(
            content=result,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="extracted_tables.xlsx"'},
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/excel-to-pdf")
async def api_excel_to_pdf(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(excel_to_pdf, raw)
        return _pdf_response(result, "excel_converted.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pdf-to-pptx")
async def api_pdf_to_pptx(file: UploadFile = File(...), mode: str = Form("visual")):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(pdf_to_pptx, raw, mode)
        return Response(
            content=result,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": 'attachment; filename="converted_slides.pptx"'},
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pptx-to-pdf")
async def api_pptx_to_pdf(file: UploadFile = File(...)):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(pptx_to_pdf, raw)
        return _pdf_response(result, "pptx_converted.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/pdf-to-pdfa")
async def api_pdf_to_pdfa(file: UploadFile = File(...), conformance: str = Form("2b")):
    try:
        raw = await _read_upload(file)
        result = await run_in_threadpool(pdf_to_pdfa, raw, conformance)
        return _pdf_response(result, f"archived_pdfa_{conformance}.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ocr")
async def api_ocr(
    file: UploadFile = File(...),
    dpi: int = Form(180),
    output_mode: str = Form("pdf"),
):
    try:
        raw = await _read_upload(file)
        pdf_out, extracted_text = await run_in_threadpool(ocr_pdf, raw, dpi)
        if (output_mode or "pdf").strip().lower() == "text":
            return Response(
                content=extracted_text.encode("utf-8"),
                media_type="text/plain; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="ocr_extracted.txt"'},
            )
        return _pdf_response(pdf_out, "ocr_searchable.pdf")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
