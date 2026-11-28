# AirGap-PDF-Studio — 軟體目標與開發準則

## 1. 產品定位（Product Vision）
打造一款 **100% 離線（Offline-First）、純記憶體處理（In-Memory）、零磁碟殘留（Zero-Disk-Residue）** 的本機 PDF 處理工作站。
專為處理機敏文件、內部資料或高安全要求情境設計：所有檔案解析、修改、加密、塗黑與轉檔皆在記憶體內完成，不依賴外部雲端 API，也不將機敏檔案寫入本機暫存目錄。

## 2. 核心功能目標（Core Capabilities）
1. **合併 PDF（Merge）**：將多個 PDF 檔案依序合併為單一 PDF。
2. **拆分／提取頁面（Split / Extract）**：依指定頁碼或頁碼區間（例如 `1-3, 5`）提取所需頁面。
3. **AES-256 加密（Encrypt）**：使用強加密演算法（AES-256）保護 PDF 輸出檔案。
4. **不可逆密文塗黑與清除軌跡（True Redaction & Metadata Scrubbing）**：
   - 透過 PyMuPDF Redaction 流程真正移除目標關鍵字對應的底層文字與內容，而非僅畫黑框遮蔽。
   - 清除文件 Metadata 與 XML Metadata，降低資訊洩漏風險。
5. **防偽浮水印（Watermark）**：在頁面指定位置加上斜向浮水印（使用旋轉矩陣 `fitz.Matrix` 避免 `rotate` 角度限制錯誤），並兼顧字型與邊界防呆。
6. **PDF 轉 Markdown（PDF to Markdown）**：利用 `pymupdf4llm` 將 PDF 轉換為結構化 Markdown，便於本地知識庫或後續處理。

## 3. 資安與工程品質目標（Security & Engineering Standards）
- **零磁碟殘留**：處理流程優先使用 `io.BytesIO` 與記憶體位元組流（`bytes`），避免產生未清理的暫存檔或外洩路徑資訊。
- **明確防呆與錯誤回饋**：針對空檔案、無效頁碼格式、空關鍵字或空浮水印文字提供清楚的例外與錯誤訊息，避免底層原始錯誤直接暴露。
- **環境一致性**：所有 Python 指令、測試與伺服器啟動皆綁定專案虛擬環境 `D:\github\AirGap-PDF-Studio\venv\Scripts\python.exe`。
- **模組化與可維護性**：後端核心邏輯（`app/core/pdf_engine.py`）、API 路由（`app/main.py`）與前端介面（`app/static/index.html`）職責清楚，方便後續補齊單元測試與 GitHub 文件。

## 4. 階段交付目標（Milestones）
1. **本機穩定版**：六大核心功能皆可正常執行與下載，無未處理例外。
2. **測試與衛生**：補齊核心函式測試、`.gitignore` 與清楚的專案說明文件（`README.md`）。
3. **版本控管發布**：整理乾淨的工作區提交至 GitHub（`toby09512`）。
