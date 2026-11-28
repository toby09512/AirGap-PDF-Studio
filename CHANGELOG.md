# Changelog

本文件依照 [Keep a Changelog](https://keepachangelog.com/zh-TW/1.1.0/) 與 [Semantic Versioning](https://semver.org/) 規範，記錄 `AirGap-PDF-Studio` 各版本的重要更新與工程演進。

---

## [v2.2.0] - 2026-11-29

### Added（批次處理與排版新工具 — 累計 28 項工具、31 條 API）
- **批次處理多檔（Batch ZIP — `POST /api/batch`）**：一次選取或拖放多份 PDF，統一執行壓縮、浮水印、AES-256 加密、密文塗黑清軌跡、加入頁碼、旋轉頁面或轉為 PDF/A，於純記憶體內自動處理檔名防重並打包為單一 ZIP 下載。
- **裁切頁面（Crop PDF — `POST /api/crop`）**：支援百分比（`%`）與點數（`pt`）上下左右獨立裁切，可套用全頁或指定頁碼範圍，快速切除掃描黑邊或過寬白邊。
- **多頁合一排版（N-up — `POST /api/nup`）**：支援 **2 合 1、4 合 1、6 合 1、9 合 1**，採用 PyMuPDF `show_pdf_page` 向量無損縮排，提供自動／直向／橫向紙張與可選細格框線，適合講義省紙列印。
- **測試覆蓋擴充**：新增 `TestV22CropNupAndBatch` 專項測試，全專案自動化測試達 **44 項**並全數通過。

---

## [v2.1.0] - 2026-11-29

### Security（資安強化）
- **離線零殘留 HTTP 安全標頭中介層**：全站注入 `Content-Security-Policy`（`connect-src 'self'`、`object-src 'none'`、`frame-ancestors 'none'`）、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`，並於全部 `/api/*` 路由加上 `Cache-Control: no-store`，防止機敏文件留存於瀏覽器磁碟快取。
- **前端 DOM XSS 全面防護**：新增 `escapeHtml()` 工具函式，對閱讀器分頁檔名、記憶體工作紀錄、隱藏 Metadata 欄位、串聯任務參數與文字差異輸出全面跳脫。
- **加密 PDF 統一防呆機制**：新增 `open_unlocked_pdf()` 共用驗證，遇受密碼保護的檔案統一回傳 HTTP `400` 與清楚的解鎖指引，避免底層例外暴露。
- **PDF/A XMP XML 跳脫**：修復 `pdf_to_pdfa` 寫入 `<dc:title>` 時遇 `&` / `<` / `>` / `"` 字元可能導致 XMP 格式損壞的問題。
- **記憶體上傳上限保護**：新增可透過 `AIRGAP_MAX_UPLOAD_MB` 環境變數調整之安全上限（預設 `100 MB`），超限回傳 HTTP `413`，防止異常大檔耗盡本機記憶體。

### Performance（效能優化）
- **FastAPI 非阻塞執行緒池**：將全部 28 條 API 的 CPU 密集型運算（OCR、壓縮、比對、Office 轉檔等）改以 `run_in_threadpool` 執行，避免阻塞 asyncio Event Loop。
- **瀏覽器記憶體自動回收**：於閱讀器與互動編輯器翻頁及關閉分頁時主動呼叫 `URL.revokeObjectURL()`，防止長時間檢視大型文件造成記憶體洩漏。
- **視覺差異加速**：以 Pillow C 層級 `mask.histogram()[255]` 取代 Python 迴圈逐像素計數，並消除 Pillow 13 棄用警告。

### Added & Improved（功能與體驗升級）
- **拖放上傳與多檔排序佇列**：標準工具彈窗新增 Drag & Drop 拖放區；「合併 PDF」與「圖片轉 PDF」支援在執行前以 `▲` / `▼` 調整順序或移除單檔。
- **圖片浮水印前端介面**：浮水印工具新增 `image_file` 上傳欄位，支援直接套用 PNG/JPG Logo 浮水印。
- **無彈窗互動編輯與圖片印章**：移除突兀的 `window.prompt()`，改為工具列內嵌文字輸入框，並新增「🖼 圖片印章」標註功能。
- **閱讀器隱藏 Metadata 檢視器與快捷鍵**：可一鍵檢視 PDF 內嵌作者、建立工具與修改時間等軌跡，並支援 `←` / `→` 翻頁與 `Esc` 關閉視窗。
- **Word / Excel 表格動態自動換行**：改採逐行 `insert_text` 搭配動態列高計算，完整呈現長文字儲存格不再截斷。
- **工程衛生**：新增 `.gitattributes` 統一跨平台換行字元；自動化測試擴充至 **41 項**並全數通過。

---

## [v2.0.0] - 2026-11-29

### Added（全功能離線 PDF 工作站擴充）
- **Phase 1 — 整理、最佳化與自動化工作流**：
  - 新增固定頁數拆分（Split ZIP）、刪除指定頁面（Remove）、旋轉頁面（Rotate）、視覺化重排後端（Organize）、加入頁碼（支援中文格式）、解除密碼保護（Unlock）、三段式壓縮（Compress，附壓縮前後體積比標頭）、PDF 結構修復（Repair）、PDF 轉 JPG/PNG ZIP、多圖轉 PDF（支援原始比例 / A4 / Letter 與邊距）。
  - 強化浮水印引擎：支援繁體中文比例系統字型（自動偵測微軟正黑體，無則回退 `china-t`）、圖片浮水印、透明度、任意斜角與全頁平鋪。
  - 新增 **串聯任務管線（Chained Tasks Pipeline）**：支援於記憶體內一鍵串接多道步驟（如旋轉 → 壓縮 → 頁碼 → 浮水印 → 塗黑 → AES-256 加密）。
- **Phase 2 — 視覺化互動工作站**：
  - 打造零外部 CDN 的全新多模式工作站前端：25 項工具分類篩選與搜尋、深／淺色主題切換、純記憶體工作紀錄抽屜。
  - **多頁籤 PDF 閱讀器**：同時開啟多份 PDF、縮放、翻頁、全文搜尋黃框高亮與列印。
  - **視覺化頁面重排（Organize）**：縮圖拖曳排序、逐頁旋轉、複製與刪除。
  - **互動標註與手繪簽名（Edit & Sign）**：HTML5 Canvas 支援文字、螢光筆、矩形框、自由畫筆、手繪電子簽名板與框選不可逆區域塗黑（True Redaction）。
  - **雙檔並排差異比對（Compare PDF）**：逐頁文字 Unified Diff 與像素級紅色差異標記圖。
- **Phase 3 — Office 雙向互轉、PDF/A 與離線 OCR**：
  - 實作 100% 純記憶體 **Word（`.docx`）↔ PDF**、**Excel（`.xlsx`）↔ PDF**、**PowerPoint（`.pptx`）↔ PDF**（原貌與可編輯雙模式）。
  - 實作 **PDF 轉 PDF/A**（1b / 2b / 3b 標準 XMP Metadata 封裝）。
  - 整合 **`rapidocr-onnxruntime`** 離線光學文字辨識（內建繁中／簡中／英文 ONNX 模型），可為掃描型 PDF 嵌入不可見可搜尋文字層（`render_mode=3`）或匯出純文字。

---

## [v1.0.0] - 2026-11-29

### Added（核心資安最小可行版本）
- 建立 100% 離線、純記憶體 `io.BytesIO` 處理之 FastAPI + PyMuPDF 專案架構。
- 實作 6 大基礎核心功能：合併 PDF、指定頁碼拆分、AES-256 加密、PyMuPDF Redaction 不可逆密文塗黑與 Metadata 抹除、矩陣旋轉（`fitz.Matrix(-45)`）防偽浮水印、PDF 轉 Markdown（`pymupdf4llm`）。
- 建立零外部相依之純記憶體 `unittest` 核心單元測試與 ASGI 整合測試（21 項）。
