# AirGap-PDF-Studio v2.1

> **100% 離線（Offline-First）‧ 純記憶體處理（In-Memory）‧ 零磁碟殘留（Zero-Disk-Residue）** 的全功能本機 PDF 資安工作站。

專為機敏文件、內部審閱資料與高安全要求環境設計：完整對標現代桌面級 PDF 工作站的 25+ 項核心能力——包含整理、最佳化、Office 雙向轉換、PDF/A 歸檔、視覺化縮圖重排、多頁籤離線閱讀器（含隱藏 Metadata 檢視）、互動標註與手繪簽名／圖片印章、雙檔視覺差異比對、串聯任務管線與繁中/英文離線 OCR——**全部透過 `io.BytesIO` 在本機記憶體內完成，搭配 CSP 離線鎖定標頭與 `Cache-Control: no-store`，絕不上雲，也不產生磁碟暫存檔**。

---

## 全功能總覽（Phase 1 ~ Phase 3）

### 1. 整理 PDF（Organize）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **合併 PDF（Merge）** | `POST /api/merge` | 依序將多個 PDF 在記憶體內合併為單一最佳化檔案 |
| **拆分／提取頁面（Split）** | `POST /api/split` | 支援單頁與區間語法（例如 `1-3, 5`）提取頁面 |
| **固定頁數拆分（Split ZIP）** | `POST /api/split-zip` | 每 N 頁自動拆分為多份 PDF 並於記憶體打包 ZIP |
| **刪除指定頁面（Remove）** | `POST /api/remove-pages` | 快速剔除指定頁碼或區間 |
| **旋轉頁面（Rotate）** | `POST /api/rotate` | 全頁或指定頁面旋轉 90° / 180° / 270° |
| **視覺化頁面重排（Organize）** | `POST /api/inspect`、`POST /api/organize` | 載入縮圖拖曳排序、逐頁旋轉、複製與刪除 |

### 2. 最佳化與歸檔（Optimize）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **壓縮 PDF（Compress）** | `POST /api/compress` | 低（無損）／中（平衡）／高（極致）三段壓縮，回傳前後體積比 |
| **修復 PDF（Repair）** | `POST /api/repair` | 於記憶體內重建損壞的交叉參考表與結構 |
| **PDF 轉 PDF/A** | `POST /api/pdf-to-pdfa` | 移除加密並寫入標準 PDF/A-1b / 2b / 3b XMP Metadata |

### 3. 轉換為 PDF（Convert to PDF）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **圖片轉 PDF** | `POST /api/images-to-pdf` | 多張 JPG / PNG / WebP / TIFF 轉單一 PDF（支援原始比例 / A4 / Letter 與邊距） |
| **Word 轉 PDF（.docx）** | `POST /api/word-to-pdf` | 純記憶體解析標題、繁中段落與表格轉為 PDF |
| **Excel 轉 PDF（.xlsx）** | `POST /api/excel-to-pdf` | 逐工作表排版轉為橫向 A4 PDF |
| **PowerPoint 轉 PDF（.pptx）** | `POST /api/pptx-to-pdf` | 保留原投影片比例、文字、表格與圖片轉為 PDF |

### 4. 從 PDF 轉換（Convert from PDF）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **PDF 轉圖片（JPG/PNG ZIP）** | `POST /api/pdf-to-images` | 自訂格式與 DPI，記憶體打包 ZIP |
| **PDF 轉 Word（.docx）** | `POST /api/pdf-to-word` | 保留段落、標題、偵測表格與圖片 |
| **PDF 轉 Excel（.xlsx）** | `POST /api/pdf-to-excel` | 偵測表格逐頁輸出至樣式化工作表 |
| **PDF 轉 PowerPoint（.pptx）** | `POST /api/pdf-to-pptx` | 支援「高解析原貌」與「可編輯文字框」雙模式 |
| **PDF 轉 Markdown** | `POST /api/to-markdown` | 使用 `pymupdf4llm` 輸出 LLM / 知識庫就緒之 Markdown |

### 5. 編輯、檢視、OCR 與比對（Studio & OCR）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **防偽浮水印（Watermark）** | `POST /api/watermark` | 支援繁中/英文與圖片浮水印，自訂角度（`fitz.Matrix`）、透明度、位置與滿版平鋪 |
| **加入頁碼（Page Numbers）** | `POST /api/page-numbers` | 自訂頁首/頁尾位置、起始頁碼與中文格式（如 `第 {n} 頁 / 共 {total} 頁`） |
| **離線 OCR 文字辨識** | `POST /api/ocr` | 內建 `rapidocr-onnxruntime`（繁中/簡中/英文），為掃描 PDF 嵌入不可見可搜尋文字層或匯出純文字 |
| **多頁籤 PDF 閱讀器** | `POST /api/render-page`、`POST /api/search-text` | 同時開啟多份 PDF、縮放、全文搜尋高亮與列印 |
| **互動編輯與手繪簽名** | `POST /api/edit` | Canvas 畫布新增文字、螢光筆、矩形、畫筆、手繪電子簽名與框選不可逆塗黑 |
| **雙檔並排比對（Compare）** | `POST /api/compare` | 逐頁計算文字 Unified Diff 與像素級紅色差異標記圖 |

### 6. 資安與自動化工作流（Security & Workflow）
| 功能 | API 路由 | 說明 |
| :--- | :--- | :--- |
| **AES-256 加密（Encrypt）** | `POST /api/encrypt` | 軍規級 AES-256 密碼保護與列印／複製權限控管 |
| **解除密碼保護（Unlock）** | `POST /api/unlock` | 輸入已知開啟密碼於記憶體內解除加密 |
| **不可逆密文塗黑 & 清軌跡** | `POST /api/redact` | 使用 PyMuPDF True Redaction API 真正刪除底層文字並抹除 Metadata / XML |
| **串聯任務管線（Chained Tasks）** | `POST /api/pipeline` | 自由串接旋轉 → 壓縮 → 頁碼 → 浮水印 → 塗黑 → 加密，一鍵純記憶體執行 |
| **深淺色主題 & 記憶體紀錄** | 前端內建 | 支援深／淺色模式切換與僅存瀏覽器記憶體的工作紀錄抽屜（關閉分頁即自動銷毀） |

---

## 專案結構

```text
AirGap-PDF-Studio/
├── app/
│   ├── main.py                  # FastAPI 主程式與 28 條純記憶體 API 路由
│   ├── core/
│   │   ├── pdf_engine.py        # 核心整理、壓縮、修復、加解密、塗黑、浮水印、圖片與管線
│   │   ├── visual_engine.py     # 縮圖、渲染、全文搜尋、標註簽名與雙檔視覺比對
│   │   ├── office_engine.py     # Word / Excel / PowerPoint 雙向互轉與 PDF/A
│   │   └── ocr_engine.py        # RapidOCR ONNX 純記憶體離線文字辨識
│   └── static/
│       ├── index.html           # 多模式工作站主頁（零外部 CDN）
│       ├── app.css              # 深／淺色雙主題樣式
│       └── app.js               # 閱讀器、拖曳重排、Canvas 標註簽名、比對與串聯任務前端
├── docs/
│   └── GOALS.md                 # 軟體目標、資安原則與階段里程碑
├── tests/
│   ├── test_pdf_engine.py       # 基礎核心引擎單元測試
│   ├── test_api.py              # 基礎 API 整合測試
│   └── test_v2_suite.py         # Phase 1 ~ 3 全功能與 OCR 整合測試
├── requirements.txt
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

---

## 執行全套離線純記憶體測試

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```
