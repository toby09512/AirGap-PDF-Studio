from pathlib import Path
from typing import List
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from app.core.pdf_engine import (
    add_watermark,
    encrypt_pdf,
    merge_pdfs,
    pdf_to_markdown,
    redact_and_sanitize_pdf,
    split_pdf,
)

app = FastAPI(title="AirGap-PDF-Studio", version="1.0.0")
BASE_DIR = Path(__file__).resolve().parent


@app.get("/", response_class=HTMLResponse)
async def serve_home():
    index_path = BASE_DIR / "static" / "index.html"
    return index_path.read_text(encoding="utf-8")


@app.post("/api/merge")
async def api_merge(files: List[UploadFile] = File(...)):
    if len(files) < 2:
        raise HTTPException(status_code=400, detail="請至少上傳 2 個 PDF 檔案進行合併")
    try:
        pdf_bytes_list = [await f.read() for f in files]
        result = merge_pdfs(pdf_bytes_list)
        return Response(
            content=result,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="merged.pdf"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/split")
async def api_split(file: UploadFile = File(...), page_range: str = Form(...)):
    try:
        result = split_pdf(await file.read(), page_range)
        return Response(
            content=result,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="split.pdf"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/encrypt")
async def api_encrypt(file: UploadFile = File(...), password: str = Form(...)):
    if not password.strip():
        raise HTTPException(status_code=400, detail="請輸入加密密碼")
    try:
        result = encrypt_pdf(await file.read(), password)
        return Response(
            content=result,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="encrypted_aes256.pdf"'},
        )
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
        result = redact_and_sanitize_pdf(await file.read(), kw_list, scrub_metadata)
        return Response(
            content=result,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="redacted_sanitized.pdf"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/watermark")
async def api_watermark(file: UploadFile = File(...), text: str = Form(...)):
    if not text.strip():
        raise HTTPException(status_code=400, detail="請輸入浮水印文字")
    try:
        result = add_watermark(await file.read(), text)
        return Response(
            content=result,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="watermarked.pdf"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/to-markdown")
async def api_to_markdown(file: UploadFile = File(...)):
    try:
        md_text = pdf_to_markdown(await file.read())
        return Response(
            content=md_text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="extracted.md"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))