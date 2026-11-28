# AirGap-PDF-Studio

> **100% 離線（Offline-First）‧ 純記憶體處理（In-Memory）‧ 零磁碟殘留（Zero-Disk-Residue）** 的企業級本機 PDF 資安工作站。

![Version](https://img.shields.io/badge/version-v2.2.0-00e5ff?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square)
![Tests](https://img.shields.io/badge/tests-44%20passed-10b981?style=flat-square)
![Windows EXE](https://img.shields.io/badge/Windows%20x64-Standalone%20EXE-0078d4?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-64748b?style=flat-square)

專為機敏文件、內部法務審閱與高安全要求情境打造：提供對標桌面級 PDF 軟體的 **28 項工具、31 條 API 與 5 大視覺互動工作台**——涵蓋頁面整理、裁切與多頁合一（N-up）、多檔批次處理（Batch ZIP）、壓縮修復、Office（Word / Excel / PowerPoint）雙向互轉、PDF/A 歸檔、多頁籤離線閱讀器、Canvas 互動標註與手繪簽名、雙檔視覺差異比對、串聯任務管線與繁中／英文離線 ONNX OCR——**全程透過 `io.BytesIO` 於本機記憶體內完成，不連線外部雲端 API，也不將使用者檔案寫入磁碟暫存目錄**。

---

## 實機操作預覽（Live Demo）

![AirGap-PDF-Studio v2.1.0 Live Demo](docs/assets/demo.gif)

---

## Windows 用戶一鍵免安裝下載（Standalone EXE）

一般 Windows 使用者**無需安裝 Python 或任何套件**，直接下載單一執行檔雙擊即可使用（自動尋找本機可用 Port 並開啟瀏覽器）：

- **下載最新版本**：[AirGap-PDF-Studio-v2.2.0-win64.exe](https://github.com/toby09512/AirGap-PDF-Studio/releases/download/v2.2.0/AirGap-PDF-Studio-v2.2.0-win64.exe)（Windows 10/11 64-bit，約 127 MB，內含完整離線引擎與繁中／英文 ONNX OCR 模型）
- **版本頁面**：[GitHub Releases — v2.2.0](https://github.com/toby09512/AirGap-PDF-Studio/releases/tag/v2.2.0)
- **SHA-256 校驗碼**：`a6bf4e28d275b4acd8c0072643549fa7211ebe900914ffb0af29b5d8a513bb09`

> 提示：首次雙擊因未購買商業程式碼簽章，Windows SmartScreen 可能會顯示警告，點選「其他資訊」→「仍要執行」即可；關閉黑色主控台視窗即完全釋放所有記憶體並結束程式。

---

## 系統架構與零磁碟殘留設計

```mermaid
flowchart LR
    UI["離線前端工作站 (Vanilla JS / Canvas)<br/>CSP connect-src 'self' · 零外部 CDN"]
    MW["FastAPI Security Middleware<br/>Cache-Control: no-store · Upload 100MB Guard"]
    TP["Async Threadpool<br/>run_in_threadpool (非阻塞)"]

    subgraph Core["純記憶體處理核心 (io.BytesIO / bytes — Zero Disk Temp Files)"]
        E1["pdf_engine.py<br/>整理 / 壓縮 / 加解密 / True Redact / 管線"]
        E2["visual_engine.py<br/>縮圖 / 閱讀渲染 / Canvas 簽名標註 / Diff 比對"]
        E3["office_engine.py<br/>DOCX · XLSX · PPTX 雙向互轉 / PDF/A"]
        E4["ocr_engine.py<br/>RapidOCR ONNX 繁中/英文離線辨識"]
    end

    UI -- "Multipart Upload (Localhost)" --> MW --> TP --> Core
    Core -- "In-Memory Bytes Stream (no-store)" --> UI
```

### 核心工程與資安亮點
- **真正的不可逆塗黑（True Redaction）**：透過 PyMuPDF `add_redact_annot` + `apply_redactions` 從底層內容流刪除文字與向量物件（非僅覆蓋黑色矩形），並同步抹除標準 Metadata 與 XML Metadata。
- **瀏覽器層離線鎖定**：後端中介層強制回應 `Content-Security-Policy`（`connect-src 'self'`）、`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff` 與 `/api/*` `Cache-Control: no-store`，防止機敏文件外洩或落入瀏覽器磁碟快取。
- **非阻塞並發架構**：所有 CPU 密集型影像、OCR 與轉檔運算皆透過 `run_in_threadpool` 隔離，避免阻塞 FastAPI Event Loop；內建 `AIRGAP_MAX_UPLOAD_MB` 記憶體上限保護（回傳 `413`）。
- **零外部測試相依的自動化驗證**：撰寫 **41 項純記憶體單元測試與直接呼叫 FastAPI ASGI 堆疊的整合測試**，全程動態生成測試 PDF，不依賴外部網路也不產生任何磁碟測試殘檔。

---

## 全功能總覽（28 項工具 + 5 大視覺工作台）

### 1. 整理 PDF（Organize）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **合併 PDF（Merge）** | `POST /api/merge` | 拖放多檔並支援執行前上下調整順序，純記憶體合併為單一檔案 |
| **拆分／提取頁面（Split）** | `POST /api/split` | 支援單頁與區間語法（例如 `1-3, 5`）提取頁面 |
| **固定頁數拆分（Split ZIP）** | `POST /api/split-zip` | 每 N 頁自動拆分為多份 PDF 並於記憶體打包 ZIP |
| **刪除指定頁面（Remove）** | `POST /api/remove-pages` | 快速剔除指定頁碼或區間 |
| **旋轉頁面（Rotate）** | `POST /api/rotate` | 全頁或指定頁面旋轉 90° / 180° / 270° |
| **多頁合一排版（N-up）** | `POST /api/nup` | 2 / 4 / 6 / 9 合 1 向量無損縮排，支援自動方向與細格線邊框 |
| **視覺化頁面重排（Organize）** | `POST /api/inspect`、`POST /api/organize` | 載入縮圖拖曳排序、逐頁旋轉、複製與刪除 |

### 2. 最佳化、批次處理與歸檔（Optimize & Batch）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **批次處理多檔（Batch ZIP）** | `POST /api/batch` | 一次拖入多份 PDF 統一壓縮／浮水印／加密／塗黑／加頁碼／旋轉／PDF/A，打包 ZIP |
| **壓縮 PDF（Compress）** | `POST /api/compress` | 低（無損）／中（平衡）／高（極致）三段壓縮，回傳前後體積比 |
| **修復 PDF（Repair）** | `POST /api/repair` | 於記憶體內重建損壞的交叉參考表與結構 |
| **PDF 轉 PDF/A** | `POST /api/pdf-to-pdfa` | 移除加密並寫入標準 PDF/A-1b / 2b / 3b XMP Metadata（含 XML 跳脫） |

### 3. Office 與圖片雙向互轉（Convert）
| 方向 | 功能與路由 | 說明 |
| :--- | :--- | :--- |
| **轉為 PDF** | **圖片轉 PDF** (`POST /api/images-to-pdf`) | 多張 JPG / PNG / WebP / TIFF 支援排序、原始比例 / A4 / Letter 與邊距 |
| **轉為 PDF** | **Word / Excel / PPT 轉 PDF** (`POST /api/word-to-pdf`, `/api/excel-to-pdf`, `/api/pptx-to-pdf`) | 純記憶體解析繁體中文比例字型、標題與動態列高自動換行表格 |
| **從 PDF 轉換** | **PDF 轉圖片 ZIP** (`POST /api/pdf-to-images`) | 自訂 JPG / PNG 與 DPI，記憶體打包 ZIP |
| **從 PDF 轉換** | **PDF 轉 Word / Excel / PPT** (`POST /api/pdf-to-word`, `/api/pdf-to-excel`, `/api/pdf-to-pptx`) | 偵測表格匯出試算表、投影片支援原貌與可編輯文字框雙模式 |
| **AI / LLM** | **PDF 轉 Markdown** (`POST /api/to-markdown`) | 使用 `pymupdf4llm` 提取結構化 Markdown，適合本地知識庫與 LLM |

### 4. 編輯、檢視、OCR 與資安工作流（Studio & Security）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **防偽浮水印（Watermark）** | `POST /api/watermark` | 支援繁中／英文文字與 PNG/JPG Logo 浮水印，自訂旋轉矩陣（`fitz.Matrix`）、透明度與平鋪 |
| **裁切頁面（Crop PDF）** | `POST /api/crop` | 依百分比（`%`）或點數（`pt`）上下左右獨立裁切，去除掃描黑邊或白邊 |
| **加入頁碼（Page Numbers）** | `POST /api/page-numbers` | 自訂頁首／頁尾位置、起始頁碼與中文格式（如 `第 {n} 頁 / 共 {total} 頁`） |
| **離線 OCR 文字辨識** | `POST /api/ocr` | 內建 `rapidocr-onnxruntime`（繁中／簡中／英文），嵌入不可見可搜尋文字層或匯出純文字 |
| **多頁籤 PDF 閱讀器** | `POST /api/render-page`、`POST /api/search-text` | 多分頁、縮放、全文搜尋高亮、**隱藏 Metadata 檢視器**、`←`/`→` 鍵盤翻頁與列印 |
| **互動編輯與電子簽名** | `POST /api/edit` | Canvas 無彈窗文字、螢光筆、矩形、畫筆、**手繪簽名板**、**圖片印章**與**框選不可逆塗黑** |
| **雙檔並排比對（Compare）** | `POST /api/compare` | 逐頁計算文字 Unified Diff 與像素級紅色差異標記圖 |
| **AES-256 加密／解鎖** | `POST /api/encrypt`、`POST /api/unlock` | 軍規級 AES-256 加密與列印／複製權限控管；已知密碼解鎖 |
| **不可逆密文塗黑 & 清軌跡** | `POST /api/redact` | True Redaction 底層文字移除 + 標準與 XML Metadata 徹底清除 |
| **串聯任務管線（Pipeline）** | `POST /api/pipeline` | 自由串接多道步驟（如旋轉 → 壓縮 → 頁碼 → 浮水印 → 塗黑 → 加密）一鍵純記憶體執行 |

---

## 技術棧（Tech Stack）

- **Backend**：Python 3.11、FastAPI、Uvicorn、Starlette Middleware & Threadpool
- **PDF & Document Engine**：PyMuPDF (`fitz`)、`pymupdf4llm`、Pillow、`python-docx`、`openpyxl`、`python-pptx`
- **Offline OCR**：`rapidocr-onnxruntime`（ONNX Runtime 本地推論，內建中英文模型）
- **Frontend**：零框架零外部 CDN 之原生 HTML5 / CSS3 / Vanilla JS / HTML5 Canvas（支援深／淺色主題與純記憶體工作紀錄抽屜）
- **Testing**：Python `unittest` + 自製純記憶體 ASGI 測試驅動（41 項單元與整合測試，亦相容 `pytest`）

---

## 專案結構

```text
AirGap-PDF-Studio/
├── app/
│   ├── main.py                  # FastAPI 主程式、離線安全標頭中介層與 28 條非阻塞 API
│   ├── core/
│   │   ├── pdf_engine.py        # 核心整理、壓縮、修復、加解密、塗黑、浮水印、圖片與串聯管線
│   │   ├── visual_engine.py     # 縮圖、渲染、全文搜尋、標註簽名與雙檔視覺差異比對
│   │   ├── office_engine.py     # Word / Excel / PowerPoint 雙向互轉與 PDF/A 封裝
│   │   └── ocr_engine.py        # RapidOCR ONNX 純記憶體離線文字辨識
│   └── static/
│       ├── index.html           # 多模式工作站介面（零外部 CDN）
│       ├── app.css              # 深／淺色雙主題與響應式佈局
│       └── app.js               # XSS 防護、拖放排序、閱讀器、Canvas 編輯簽名、比對與管線前端
├── docs/
│   ├── GOALS.md                 # 產品定位、資安開發準則與階段里程碑
│   └── assets/
│       ├── demo.gif             # 7 大核心工作台操作展示動畫
│       ├── dashboard.png        # 25 項工具深色主介面截圖
│       └── compare.png          # 雙檔並排視覺差異比對截圖
├── launcher.py                  # Windows 獨立 EXE 桌面啟動器（自動開 Port 與瀏覽器）
├── tests/
│   ├── test_pdf_engine.py       # 基礎核心引擎單元測試
│   ├── test_api.py              # 基礎 API 整合測試
│   └── test_v2_suite.py         # Phase 1 ~ 3、OCR 與 v2.1 資安強化整合測試
├── CHANGELOG.md                 # 版本演進日誌（v1.0.0 ~ v2.1.0）
├── LICENSE                      # MIT License
├── requirements.txt
├── .gitattributes
└── .gitignore
```

---

## 快速啟動（Windows）

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

啟動後於瀏覽器開啟：<http://127.0.0.1:8000>

> 可透過環境變數 `AIRGAP_MAX_UPLOAD_MB` 調整單檔記憶體上傳上限（預設 `100` MB）。

---

## 執行全套純記憶體測試

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

目前共 **44 項自動化測試**，全程記憶體即時產生 PDF 驗證，執行時間約 10 秒且不留任何磁碟測試殘檔。完整版本紀錄請參閱 [CHANGELOG.md](CHANGELOG.md)。
