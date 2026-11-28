# AirGap-PDF-Studio

> **100% 離線（Offline-First）‧ 純記憶體處理（In-Memory）‧ 零磁碟殘留（Zero-Disk-Residue）** 的本機 PDF 資安工作站。

專為機敏文件、內部審閱資料與高安全要求環境設計：所有 PDF 合併、拆分、AES-256 加密、不可逆密文塗黑、斜向浮水印與 Markdown 提取皆透過 `io.BytesIO` 在本機記憶體內完成，**不連線任何外部雲端 API，也不將上傳檔案寫入磁碟暫存檔**。

---

## 核心功能

| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **合併 PDF（Merge）** | `POST /api/merge` | 依序將多個 PDF 檔案在記憶體內合併為單一最佳化檔案 |
| **拆分／提取頁面（Split）** | `POST /api/split` | 支援單頁與區間語法（例如 `1-3, 5, 7-9`），精準提取指定頁面 |
| **AES-256 加密（Encrypt）** | `POST /api/encrypt` | 使用 `PDF_ENCRYPT_AES_256` 演算法為 PDF 加上開啟密碼保護 |
| **不可逆密文塗黑與清除軌跡（Redact & Sanitize）** | `POST /api/redact` | 採用 PyMuPDF True Redaction API (`add_redact_annot` + `apply_redactions`) 真正移除底層文字與向量物件，並可一併抹除標準 Metadata 與 XML Metadata |
| **防偽浮水印（Watermark）** | `POST /api/watermark` | 使用 `fitz.Matrix(-45)` 旋轉矩陣在每一頁加上斜向浮水印，避開 `rotate` 角度限制錯誤 |
| **PDF 轉 Markdown（PDF to Markdown）** | `POST /api/to-markdown` | 使用 `pymupdf4llm` 離線轉換為結構化 Markdown，方便餵給本地 LLM 或知識庫 |

---

## 專案結構

```text
AirGap-PDF-Studio/
├── app/
│   ├── main.py              # FastAPI 應用程式與 6 條 API 路由
│   ├── core/
│   │   └── pdf_engine.py    # 純記憶體 PDF 處理核心（PyMuPDF / pymupdf4llm）
│   └── static/
│       └── index.html       # 單檔零外部依賴的前端介面
├── docs/
│   └── GOALS.md             # 產品定位、資安準則與階段里程碑
├── tests/
│   ├── test_pdf_engine.py   # 核心引擎純記憶體單元測試
│   └── test_api.py          # FastAPI ASGI 端到端整合測試
├── requirements.txt         # Python 套件相依清單
└── .gitignore
```

---

## 快速啟動（Windows）

### 1. 建立並安裝虛擬環境依賴

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. 啟動本機伺服器

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

啟動後於瀏覽器開啟：<http://127.0.0.1:8000>

---

## 執行測試

所有測試皆在記憶體內即時動態生成 PDF，**不會在磁碟產生任何測試暫存檔**，且不依賴外部網路：

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

> 若虛擬環境另行安裝了 `pytest`，亦可直接執行 `.\venv\Scripts\python.exe -m pytest -v`。

---

## 資安與工程原則

- **零磁碟殘留**：所有處理流程皆透過 `bytes` 與 `io.BytesIO` 運作，不建立暫存 PDF 檔。
- **真實塗黑（True Redaction）**：透過 PyMuPDF Redaction 機制徹底刪除底層文字流，而非僅覆蓋黑色矩形。
- **離線無外部依賴**：前端為單一靜態 HTML，無外部 CDN、字型或追蹤腳本。
- 完整目標與開發準則請參閱 [docs/GOALS.md](docs/GOALS.md)。
