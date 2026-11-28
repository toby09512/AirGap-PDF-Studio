---
trigger: always_on
---

# AirGap-PDF-Studio 專案開發規範

- 一律使用繁體中文回覆與說明修改內容。
- 執行 Python、pip、pytest 或 uvicorn 指令時，必須明確使用 `D:\github\AirGap-PDF-Studio\venv\Scripts\python.exe`，禁止使用系統全域 Python。
- 維持 100% 離線（Offline-first）與 `io.BytesIO` 純記憶體處理原則，不得將使用者上傳的 PDF 寫入磁碟暫存檔。
- 密文塗黑功能必須使用 PyMuPDF 的 Redaction API 真正移除底層文字與向量物件，不可僅用黑色矩形遮蓋。
