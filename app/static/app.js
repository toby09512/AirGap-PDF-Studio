// ============================================================
// AirGap-PDF-Studio v2.1 — 100% Offline Frontend Workstation
// ============================================================

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const TOOL_CATALOG = [
  // --- ORGANIZE ---
  {
    id: "merge",
    cat: "organize",
    tag: "[01] ORGANIZE",
    title: "合併 PDF (Merge)",
    desc: "選取或拖放多個 PDF 檔案，可調整合併順序後於記憶體內瞬間合併。",
    endpoint: "/api/merge",
    multiple: true,
    accept: ".pdf",
    label: "選擇或拖放多個 PDF 檔案（可上下調整合併順序）",
    filename: "merged.pdf",
    fields: ""
  },
  {
    id: "split",
    cat: "organize",
    tag: "[02] ORGANIZE",
    title: "拆分 / 提取頁面 (Split)",
    desc: "輸入指定頁碼範圍（例如 1-3, 5），精準提取所需頁面。",
    endpoint: "/api/split",
    multiple: false,
    accept: ".pdf",
    label: "選擇單一 PDF 檔案",
    filename: "split.pdf",
    fields: `<div class="form-group"><label>頁碼範圍（例如：1-3, 5）</label><input type="text" name="page_range" placeholder="1-2, 4" required /></div>`
  },
  {
    id: "split-zip",
    cat: "organize",
    tag: "[03] ORGANIZE",
    title: "固定頁數拆分 (Split ZIP)",
    desc: "每 N 頁（預設每 1 頁）自動拆分為獨立 PDF，並於記憶體打包成 ZIP。",
    endpoint: "/api/split-zip",
    multiple: false,
    accept: ".pdf",
    label: "選擇要拆分的 PDF 檔案",
    filename: "split_pages.zip",
    fields: `<div class="form-group"><label>每個輸出檔包含幾頁</label><input type="number" name="chunk_size" value="1" min="1" required /></div>`
  },
  {
    id: "remove-pages",
    cat: "organize",
    tag: "[04] ORGANIZE",
    title: "刪除指定頁面 (Remove)",
    desc: "輸入要移除的頁碼或區間，快速剔除多餘頁面。",
    endpoint: "/api/remove-pages",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "removed_pages.pdf",
    fields: `<div class="form-group"><label>要刪除的頁碼（例如：2, 4-5）</label><input type="text" name="page_range" placeholder="2" required /></div>`
  },
  {
    id: "rotate",
    cat: "organize",
    tag: "[05] ORGANIZE",
    title: "旋轉頁面 (Rotate)",
    desc: "將全部或指定頁面順時針旋轉 90°、180° 或 270°。",
    endpoint: "/api/rotate",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "rotated.pdf",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>旋轉角度</label><select name="angle"><option value="90">順時針 90°</option><option value="180">旋轉 180°</option><option value="270">逆時針 90° (270°)</option></select></div>
        <div class="form-group"><label>套用頁碼（all 或 1-2, 4）</label><input type="text" name="page_range" value="all" required /></div>
      </div>`
  },
  {
    id: "visual-organize",
    cat: "organize",
    tag: "[06] VISUAL",
    title: "視覺化頁面重排 (Organize)",
    desc: "載入每頁縮圖，以拖曳方式排序、逐頁旋轉、複製或刪除頁面。",
    openView: "organizer"
  },

  // --- OPTIMIZE ---
  {
    id: "compress",
    cat: "optimize",
    tag: "[07] OPTIMIZE",
    title: "壓縮 PDF (Compress)",
    desc: "透過結構清理與圖片重採樣大幅縮減體積，同時顯示壓縮比率。",
    endpoint: "/api/compress",
    multiple: false,
    accept: ".pdf",
    label: "選擇要壓縮的 PDF 檔案",
    filename: "compressed.pdf",
    fields: `<div class="form-group"><label>壓縮等級</label><select name="level"><option value="low">低壓縮（無損結構清理）</option><option value="medium" selected>推薦壓縮（畫質與體積平衡）</option><option value="high">極致壓縮（最小檔案體積）</option></select></div>`
  },
  {
    id: "repair",
    cat: "optimize",
    tag: "[08] OPTIMIZE",
    title: "修復 PDF (Repair)",
    desc: "於記憶體內重建損壞的交叉參考表與 PDF 結構，救援異常檔案。",
    endpoint: "/api/repair",
    multiple: false,
    accept: ".pdf",
    label: "選擇要修復的 PDF 檔案",
    filename: "repaired.pdf",
    fields: ""
  },
  {
    id: "pdfa",
    cat: "optimize",
    tag: "[09] ARCHIVE",
    title: "PDF 轉 PDF/A (長期歸檔)",
    desc: "移除加密與不合規結構並寫入標準 PDF/A XMP Metadata，適合長期保存。",
    endpoint: "/api/pdf-to-pdfa",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "archived_pdfa.pdf",
    fields: `<div class="form-group"><label>PDF/A 標準版本</label><select name="conformance"><option value="2b" selected>PDF/A-2b（推薦）</option><option value="1b">PDF/A-1b</option><option value="3b">PDF/A-3b</option></select></div>`
  },

  // --- CONVERT TO PDF ---
  {
    id: "images-to-pdf",
    cat: "convert-to",
    tag: "[10] CONVERT TO",
    title: "圖片轉 PDF (Image → PDF)",
    desc: "將多張 JPG / PNG / WebP / TIFF 圖片於記憶體內合併轉換為單一 PDF，可調整頁序。",
    endpoint: "/api/images-to-pdf",
    multiple: true,
    accept: "image/*",
    label: "選擇或拖放一張或多張圖片",
    filename: "images_to_pdf.pdf",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>頁面尺寸</label><select name="page_size"><option value="fit" selected>依圖片原始比例</option><option value="a4">A4 標準紙張</option><option value="letter">Letter 美規紙張</option></select></div>
        <div class="form-group"><label>邊距 (pt)</label><input type="number" name="margin" value="0" min="0" max="100" /></div>
      </div>`
  },
  {
    id: "word-to-pdf",
    cat: "convert-to",
    tag: "[11] CONVERT TO",
    title: "Word 轉 PDF (DOCX → PDF)",
    desc: "100% 離線純記憶體將 .docx 文件（含標題、繁體中文與自動換行表格）轉為 PDF。",
    endpoint: "/api/word-to-pdf",
    multiple: false,
    accept: ".docx",
    label: "選擇 Word (.docx) 檔案",
    filename: "word_converted.pdf",
    fields: ""
  },
  {
    id: "excel-to-pdf",
    cat: "convert-to",
    tag: "[12] CONVERT TO",
    title: "Excel 轉 PDF (XLSX → PDF)",
    desc: "離線將 .xlsx 試算表逐工作表排版（支援長文字自動換行）轉為橫向 A4 PDF。",
    endpoint: "/api/excel-to-pdf",
    multiple: false,
    accept: ".xlsx",
    label: "選擇 Excel (.xlsx) 檔案",
    filename: "excel_converted.pdf",
    fields: ""
  },
  {
    id: "pptx-to-pdf",
    cat: "convert-to",
    tag: "[13] CONVERT TO",
    title: "PowerPoint 轉 PDF (PPTX → PDF)",
    desc: "離線將 .pptx 簡報依原投影片尺寸轉換為 PDF。",
    endpoint: "/api/pptx-to-pdf",
    multiple: false,
    accept: ".pptx",
    label: "選擇 PowerPoint (.pptx) 檔案",
    filename: "pptx_converted.pdf",
    fields: ""
  },

  // --- CONVERT FROM PDF ---
  {
    id: "pdf-to-images",
    cat: "convert-from",
    tag: "[14] CONVERT FROM",
    title: "PDF 轉圖片 (JPG / PNG ZIP)",
    desc: "將 PDF 頁面匯出為高解析 JPG 或 PNG 圖檔，並自動打包成 ZIP。",
    endpoint: "/api/pdf-to-images",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "pdf_images.zip",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>輸出格式</label><select name="img_format"><option value="jpg" selected>JPG</option><option value="png">PNG（無損）</option></select></div>
        <div class="form-group"><label>解析度 DPI</label><input type="number" name="dpi" value="150" min="72" max="300" /></div>
      </div>
      <div class="form-group"><label>頁碼範圍（all 或 1-3）</label><input type="text" name="page_range" value="all" /></div>`
  },
  {
    id: "pdf-to-word",
    cat: "convert-from",
    tag: "[15] CONVERT FROM",
    title: "PDF 轉 Word (PDF → DOCX)",
    desc: "離線提取段落、標題、表格與圖片並重建為可編輯 .docx 文件。",
    endpoint: "/api/pdf-to-word",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "converted.docx",
    fields: ""
  },
  {
    id: "pdf-to-excel",
    cat: "convert-from",
    tag: "[16] CONVERT FROM",
    title: "PDF 轉 Excel (PDF → XLSX)",
    desc: "自動偵測 PDF 頁面中的表格並匯出為分頁樣式化 .xlsx 試算表。",
    endpoint: "/api/pdf-to-excel",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "extracted_tables.xlsx",
    fields: ""
  },
  {
    id: "pdf-to-pptx",
    cat: "convert-from",
    tag: "[17] CONVERT FROM",
    title: "PDF 轉 PowerPoint (PDF → PPTX)",
    desc: "將 PDF 頁面轉換為 PowerPoint 簡報（支援原貌與可編輯文字框模式）。",
    endpoint: "/api/pdf-to-pptx",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "converted_slides.pptx",
    fields: `<div class="form-group"><label>轉換模式</label><select name="mode"><option value="visual" selected>高解析原貌投影片</option><option value="editable">可編輯文字框模式</option></select></div>`
  },
  {
    id: "markdown",
    cat: "convert-from",
    tag: "[18] AI / LLM",
    title: "PDF 轉 Markdown",
    desc: "離線將 PDF 提取為乾淨的 Markdown 格式，方便餵給本地 LLM 或筆記整理。",
    endpoint: "/api/to-markdown",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "extracted.md",
    fields: ""
  },

  // --- EDIT & OCR ---
  {
    id: "watermark",
    cat: "edit",
    tag: "[19] EDIT",
    title: "防偽浮水印 (Watermark)",
    desc: "支援繁中/英文文字浮水印或圖片 Logo 浮水印，可自訂斜角、透明度與平鋪。",
    endpoint: "/api/watermark",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "watermarked.pdf",
    fields: `
      <div class="form-group"><label>文字浮水印（支援中文與英文；若下方上傳圖片可留空）</label><input type="text" name="text" placeholder="CONFIDENTIAL // 內部機密" /></div>
      <div class="form-group"><label>或上傳圖片浮水印（可選，PNG/JPG Logo）</label><input type="file" name="image_file" accept="image/*" /></div>
      <div class="form-row">
        <div class="form-group"><label>位置</label><select name="position"><option value="center" selected>置中斜向</option><option value="tile">全頁平鋪</option><option value="top-left">左上角</option><option value="top-right">右上角</option><option value="bottom-left">左下角</option><option value="bottom-right">右下角</option></select></div>
        <div class="form-group"><label>旋轉角度</label><input type="number" name="angle" value="-45" /></div>
      </div>
      <div class="form-row">
        <div class="form-group"><label>透明度 (0.1~1.0)</label><input type="number" name="opacity" value="0.35" step="0.05" min="0.05" max="1" /></div>
        <div class="form-group"><label>字體大小</label><input type="number" name="fontsize" value="36" min="10" max="120" /></div>
      </div>`
  },
  {
    id: "page-numbers",
    cat: "edit",
    tag: "[20] EDIT",
    title: "加入頁碼 (Page Numbers)",
    desc: "自動於頁首或頁尾加入自訂格式頁碼（如「第 1 頁 / 共 5 頁」）。",
    endpoint: "/api/page-numbers",
    multiple: false,
    accept: ".pdf",
    label: "選擇 PDF 檔案",
    filename: "numbered.pdf",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>顯示位置</label><select name="position"><option value="bottom-center" selected>頁尾置中</option><option value="bottom-right">頁尾靠右</option><option value="bottom-left">頁尾靠左</option><option value="top-center">頁首置中</option><option value="top-right">頁首靠右</option><option value="top-left">頁首靠左</option></select></div>
        <div class="form-group"><label>起始頁碼</label><input type="number" name="start_number" value="1" min="1" /></div>
      </div>
      <div class="form-row">
        <div class="form-group"><label>頁碼格式（{n} / {total}）</label><input type="text" name="fmt" value="{n} / {total}" /></div>
        <div class="form-group"><label>字體大小</label><input type="number" name="fontsize" value="11" min="6" max="36" /></div>
      </div>`
  },
  {
    id: "ocr",
    cat: "edit",
    tag: "[21] OFFLINE OCR",
    title: "離線 OCR 文字辨識",
    desc: "內建 ONNX 繁中/英文離線辨識引擎，將掃描圖片 PDF 轉成可全文搜尋 PDF 或純文字。",
    endpoint: "/api/ocr",
    multiple: false,
    accept: ".pdf",
    label: "選擇掃描或圖片型 PDF 檔案",
    filename: "ocr_searchable.pdf",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>輸出類型</label><select name="output_mode"><option value="pdf" selected>可搜尋 PDF（嵌入文字層）</option><option value="text">純文字檔 (.txt)</option></select></div>
        <div class="form-group"><label>辨識 DPI</label><input type="number" name="dpi" value="180" min="100" max="300" /></div>
      </div>`
  },
  {
    id: "interactive-edit",
    cat: "edit",
    tag: "[22] STUDIO",
    title: "互動編輯與手繪簽名 (Edit / Sign)",
    desc: "在畫布上直接新增文字、螢光筆、矩形、畫筆、手繪簽名、圖片印章或區域塗黑。",
    openView: "editor"
  },

  // --- SECURITY ---
  {
    id: "encrypt",
    cat: "security",
    tag: "[23] SECURITY",
    title: "AES-256 加密 (Encrypt)",
    desc: "採用軍規級 AES-256 演算法為 PDF 加上開啟密碼與列印/複製權限保護。",
    endpoint: "/api/encrypt",
    multiple: false,
    accept: ".pdf",
    label: "選擇要加密的 PDF 檔案",
    filename: "encrypted_aes256.pdf",
    fields: `
      <div class="form-group"><label>設定開啟密碼</label><input type="password" name="password" placeholder="輸入密碼" required /></div>
      <div class="form-group checkbox-row"><input type="checkbox" name="allow_print" id="allowPrint" checked /><label for="allowPrint">允許列印</label></div>
      <div class="form-group checkbox-row"><input type="checkbox" name="allow_copy" id="allowCopy" /><label for="allowCopy">允許複製文字</label></div>`
  },
  {
    id: "unlock",
    cat: "security",
    tag: "[24] SECURITY",
    title: "解除密碼保護 (Unlock PDF)",
    desc: "輸入已知的開啟密碼，於本機記憶體內移除 PDF 加密限制。",
    endpoint: "/api/unlock",
    multiple: false,
    accept: ".pdf",
    label: "選擇已加密的 PDF 檔案",
    filename: "unlocked.pdf",
    fields: `<div class="form-group"><label>原始開啟密碼</label><input type="password" name="password" placeholder="輸入原密碼" required /></div>`
  },
  {
    id: "redact",
    cat: "security",
    tag: "[25] OPSEC // REDACT",
    title: "不可逆密文塗黑 & 清除軌跡",
    desc: "從底層刪除敏感關鍵字物件（非單純蓋黑框）並徹底抹除 Metadata 與 XML。",
    endpoint: "/api/redact",
    multiple: false,
    accept: ".pdf",
    label: "選擇要脫敏的 PDF 檔案",
    filename: "redacted_sanitized.pdf",
    fields: `
      <div class="form-group"><label>敏感關鍵字（多個請用逗號分隔，可留空僅清 Metadata）</label><input type="text" name="keywords" placeholder="例如：機密, 身分證字號, 192.168" /></div>
      <div class="form-group checkbox-row"><input type="checkbox" name="scrub_metadata" id="scrub" checked /><label for="scrub">同時清除作者、建立時間與隱藏 XML Metadata</label></div>`
  },

  // --- v2.2 NEW TOOLS ---
  {
    id: "batch",
    cat: "optimize",
    tag: "[26] BATCH ZIP",
    title: "批次處理多檔 (Batch ZIP)",
    desc: "一次拖入多份 PDF，統一執行壓縮、浮水印、AES-256 加密、塗黑或加頁碼並打包 ZIP。",
    endpoint: "/api/batch",
    multiple: true,
    accept: ".pdf",
    label: "選擇或拖放多個要批次處理的 PDF 檔案",
    filename: "batch_processed.zip",
    fields: `
      <div class="form-group">
        <label>批次套用操作</label>
        <select name="action" id="batchActionSelect" onchange="renderBatchParams()">
          <option value="compress" selected>壓縮 PDF (Compress)</option>
          <option value="watermark">加上防偽浮水印 (Watermark)</option>
          <option value="encrypt">AES-256 加密 (Encrypt)</option>
          <option value="redact">密文塗黑 & 清軌跡 (Redact)</option>
          <option value="page_numbers">加入頁碼 (Page Numbers)</option>
          <option value="rotate">旋轉頁面 (Rotate)</option>
          <option value="pdfa">轉為 PDF/A 歸檔 (PDF/A)</option>
        </select>
      </div>
      <div id="batchParamBox"></div>`
  },
  {
    id: "crop",
    cat: "edit",
    tag: "[27] EDIT",
    title: "裁切頁面 (Crop PDF)",
    desc: "依百分比或點數精準裁切上下左右邊距，快速去除掃描黑邊或過寬白邊。",
    endpoint: "/api/crop",
    multiple: false,
    accept: ".pdf",
    label: "選擇要裁切的 PDF 檔案",
    filename: "cropped.pdf",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>裁切單位</label><select name="unit"><option value="percent" selected>百分比 (%)</option><option value="pt">點數 (pt)</option></select></div>
        <div class="form-group"><label>套用頁碼（all 或 1-3）</label><input type="text" name="page_range" value="all" required /></div>
      </div>
      <div class="form-row">
        <div class="form-group"><label>上邊裁切</label><input type="number" name="top" value="5" min="0" step="0.5" /></div>
        <div class="form-group"><label>下邊裁切</label><input type="number" name="bottom" value="5" min="0" step="0.5" /></div>
      </div>
      <div class="form-row">
        <div class="form-group"><label>左邊裁切</label><input type="number" name="left" value="5" min="0" step="0.5" /></div>
        <div class="form-group"><label>右邊裁切</label><input type="number" name="right" value="5" min="0" step="0.5" /></div>
      </div>`
  },
  {
    id: "nup",
    cat: "organize",
    tag: "[28] ORGANIZE",
    title: "多頁合一排版 (N-up)",
    desc: "將多頁向量無損縮排成 2 合 1、4 合 1、6 合 1 或 9 合 1，省紙列印講義必備。",
    endpoint: "/api/nup",
    multiple: false,
    accept: ".pdf",
    label: "選擇要多頁合一的 PDF 檔案",
    filename: "nup_layout.pdf",
    fields: `
      <div class="form-row">
        <div class="form-group"><label>每張紙頁數</label><select name="pages_per_sheet"><option value="2" selected>2 合 1（左右並排）</option><option value="4">4 合 1（2×2 格）</option><option value="6">6 合 1（3×2 格）</option><option value="9">9 合 1（3×3 格）</option></select></div>
        <div class="form-group"><label>紙張方向</label><select name="orientation"><option value="auto" selected>自動最佳化</option><option value="landscape">橫向 A4</option><option value="portrait">直向 A4</option></select></div>
      </div>
      <div class="form-row">
        <div class="form-group"><label>外框邊距 (pt)</label><input type="number" name="margin" value="18" min="0" max="60" /></div>
        <div class="form-group checkbox-row" style="align-self:end;padding-bottom:8px;"><input type="checkbox" name="add_border" id="nupBorder" checked /><label for="nupBorder">加上細格線邊框</label></div>
      </div>`
  }
];

const CONFIG_BY_ID = Object.fromEntries(TOOL_CATALOG.map(t => [t.id, t]));

// ============================================================
// Session History (100% In-Memory Only)
// ============================================================
const sessionHistory = [];
function addSessionRecord(toolTitle, filename, blob) {
  const url = URL.createObjectURL(blob);
  sessionHistory.unshift({
    toolTitle,
    filename,
    sizeKb: (blob.size / 1024).toFixed(1),
    time: new Date().toLocaleTimeString(),
    url
  });
  renderHistory();
}

function renderHistory() {
  document.getElementById("historyCount").textContent = sessionHistory.length;
  const list = document.getElementById("historyList");
  if (!sessionHistory.length) {
    list.innerHTML = `<p style="color:var(--muted);font-size:0.84rem;">尚無處理紀錄。</p>`;
    return;
  }
  list.innerHTML = sessionHistory.map((item, idx) => `
    <div class="history-item">
      <div style="font-weight:700;margin-bottom:4px;">${escapeHtml(item.toolTitle)}</div>
      <div style="color:var(--muted);margin-bottom:6px;">${escapeHtml(item.filename)} · ${escapeHtml(item.sizeKb)} KB · ${escapeHtml(item.time)}</div>
      <button class="mini-btn" onclick="downloadHistory(${idx})">重新下載</button>
    </div>
  `).join("");
}

window.downloadHistory = function(idx) {
  const item = sessionHistory[idx];
  if (!item) return;
  const a = document.createElement("a");
  a.href = item.url;
  a.download = item.filename;
  a.click();
};

document.getElementById("historyToggleBtn").onclick = () =>
  document.getElementById("historyDrawer").classList.add("open");
document.getElementById("historyCloseBtn").onclick = () =>
  document.getElementById("historyDrawer").classList.remove("open");
document.getElementById("historyClearBtn").onclick = () => {
  sessionHistory.forEach(i => URL.revokeObjectURL(i.url));
  sessionHistory.length = 0;
  renderHistory();
};

// ============================================================
// Theme, Navigation & Global Keyboard Shortcuts
// ============================================================
let activeView = "tools";
const themeBtn = document.getElementById("themeToggleBtn");
themeBtn.onclick = () => {
  document.body.classList.toggle("light-theme");
  themeBtn.textContent = document.body.classList.contains("light-theme") ? "🌙 深色" : "☀ 淺色";
};

function switchView(viewName) {
  activeView = viewName;
  document.querySelectorAll(".nav-tab").forEach(b => b.classList.toggle("active", b.dataset.view === viewName));
  document.querySelectorAll(".view-section").forEach(s => s.classList.toggle("active", s.id === `view-${viewName}`));
}

document.querySelectorAll(".nav-tab").forEach(btn => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeModal();
    document.getElementById("historyDrawer").classList.remove("open");
    return;
  }
  const tag = (e.target && e.target.tagName) || "";
  if (["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
  if (activeView === "reader") {
    if (e.key === "ArrowLeft") document.getElementById("readerPrevBtn").click();
    if (e.key === "ArrowRight") document.getElementById("readerNextBtn").click();
  }
});

// ============================================================
// Tools Grid, Category Filter & Search
// ============================================================
let activeCat = "all";
const toolGrid = document.getElementById("toolGrid");
const toolSearch = document.getElementById("toolSearch");

function renderToolGrid() {
  const q = toolSearch.value.trim().toLowerCase();
  const filtered = TOOL_CATALOG.filter(t => {
    const matchCat = activeCat === "all" || t.cat === activeCat;
    const matchQ = !q || t.title.toLowerCase().includes(q) || t.desc.toLowerCase().includes(q) || t.tag.toLowerCase().includes(q);
    return matchCat && matchQ;
  });
  toolGrid.innerHTML = filtered.map(t => `
    <div class="tool-card" data-tool="${escapeHtml(t.id)}" onclick="openTool('${escapeHtml(t.id)}')">
      <div class="tool-tag"><span>${escapeHtml(t.tag)}</span></div>
      <h3>${escapeHtml(t.title)}</h3>
      <p>${escapeHtml(t.desc)}</p>
    </div>
  `).join("");
}

document.querySelectorAll(".cat-pill").forEach(pill => {
  pill.addEventListener("click", () => {
    activeCat = pill.dataset.cat;
    document.querySelectorAll(".cat-pill").forEach(p => p.classList.toggle("active", p === pill));
    renderToolGrid();
  });
});
toolSearch.addEventListener("input", renderToolGrid);
renderToolGrid();
renderHistory();

// ============================================================
// Standard Tool Modal + Drag-and-Drop + Multi-file Queue
// ============================================================
let currentTool = "";
let modalFiles = [];
const modal = document.getElementById("modal");
const modalTitle = document.getElementById("modalTitle");
const fileInput = document.getElementById("fileInput");
const fileLabel = document.getElementById("fileLabel");
const modalDropzone = document.getElementById("modalDropzone");
const modalFileQueue = document.getElementById("modalFileQueue");
const extraFields = document.getElementById("extraFields");
const statusMsg = document.getElementById("statusMsg");
const submitBtn = document.getElementById("submitBtn");

function renderModalFileQueue() {
  const cfg = CONFIG_BY_ID[currentTool];
  if (!modalFiles.length) {
    modalFileQueue.innerHTML = "";
    return;
  }
  const canReorder = cfg && cfg.multiple && modalFiles.length > 1;
  modalFileQueue.innerHTML = modalFiles.map((f, idx) => `
    <div class="file-queue-item">
      <span class="file-queue-name">${idx + 1}. ${escapeHtml(f.name)} (${(f.size / 1024).toFixed(1)} KB)</span>
      <div class="toolbar" style="gap:4px;">
        ${canReorder ? `<button type="button" class="mini-btn" onclick="moveModalFile(${idx}, -1)" ${idx === 0 ? "disabled" : ""}>▲</button>` : ""}
        ${canReorder ? `<button type="button" class="mini-btn" onclick="moveModalFile(${idx}, 1)" ${idx === modalFiles.length - 1 ? "disabled" : ""}>▼</button>` : ""}
        <button type="button" class="mini-btn" style="color:var(--red);" onclick="removeModalFile(${idx})">✕</button>
      </div>
    </div>
  `).join("");
}

window.moveModalFile = function(idx, delta) {
  const target = idx + delta;
  if (target < 0 || target >= modalFiles.length) return;
  const [item] = modalFiles.splice(idx, 1);
  modalFiles.splice(target, 0, item);
  renderModalFileQueue();
};

window.removeModalFile = function(idx) {
  modalFiles.splice(idx, 1);
  if (!modalFiles.length) fileInput.value = "";
  renderModalFileQueue();
};

fileInput.addEventListener("change", () => {
  const cfg = CONFIG_BY_ID[currentTool];
  const incoming = Array.from(fileInput.files || []);
  if (!incoming.length) return;
  if (cfg && cfg.multiple) {
    modalFiles.push(...incoming);
  } else {
    modalFiles = [incoming[0]];
  }
  renderModalFileQueue();
});

modalDropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  modalDropzone.classList.add("dragover");
});
modalDropzone.addEventListener("dragleave", () => modalDropzone.classList.remove("dragover"));
modalDropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  modalDropzone.classList.remove("dragover");
  const cfg = CONFIG_BY_ID[currentTool];
  const dropped = Array.from(e.dataTransfer.files || []);
  if (!dropped.length) return;
  if (cfg && cfg.multiple) {
    modalFiles.push(...dropped);
  } else {
    modalFiles = [dropped[0]];
  }
  renderModalFileQueue();
});

window.renderBatchParams = function() {
  const sel = document.getElementById("batchActionSelect");
  const box = document.getElementById("batchParamBox");
  if (!sel || !box) return;
  const act = sel.value;
  if (act === "compress") {
    box.innerHTML = `<div class="form-group"><label>壓縮等級</label><select data-bparam="level"><option value="low">低壓縮（無損）</option><option value="medium" selected>推薦壓縮</option><option value="high">極致壓縮</option></select></div>`;
  } else if (act === "watermark") {
    box.innerHTML = `
      <div class="form-group"><label>浮水印文字</label><input type="text" data-bparam="text" placeholder="CONFIDENTIAL // 內部機密" required /></div>
      <div class="form-row">
        <div class="form-group"><label>透明度</label><input type="number" data-bparam="opacity" value="0.35" step="0.05" min="0.05" max="1" /></div>
        <div class="form-group"><label>旋轉角度</label><input type="number" data-bparam="angle" value="-45" /></div>
      </div>`;
  } else if (act === "encrypt") {
    box.innerHTML = `<div class="form-group"><label>統一加密密碼</label><input type="password" data-bparam="password" placeholder="輸入 AES-256 密碼" required /></div>`;
  } else if (act === "redact") {
    box.innerHTML = `
      <div class="form-group"><label>敏感關鍵字（逗號分隔，可留空僅清 Metadata）</label><input type="text" data-bparam="keywords" placeholder="例如：機密, 身分證字號" /></div>
      <div class="form-group checkbox-row"><input type="checkbox" data-bparam="scrub_metadata" id="batchScrub" checked /><label for="batchScrub">同時清除所有隱藏 Metadata</label></div>`;
  } else if (act === "page_numbers") {
    box.innerHTML = `
      <div class="form-row">
        <div class="form-group"><label>位置</label><select data-bparam="position"><option value="bottom-center" selected>頁尾置中</option><option value="bottom-right">頁尾靠右</option><option value="top-center">頁首置中</option></select></div>
        <div class="form-group"><label>格式</label><input type="text" data-bparam="fmt" value="{n} / {total}" /></div>
      </div>`;
  } else if (act === "rotate") {
    box.innerHTML = `<div class="form-group"><label>旋轉角度</label><select data-bparam="angle"><option value="90" selected>順時針 90°</option><option value="180">180°</option><option value="270">逆時針 90° (270°)</option></select></div>`;
  } else if (act === "pdfa") {
    box.innerHTML = `<div class="form-group"><label>PDF/A 標準</label><select data-bparam="conformance"><option value="2b" selected>PDF/A-2b</option><option value="1b">PDF/A-1b</option><option value="3b">PDF/A-3b</option></select></div>`;
  }
};

window.openTool = function(toolId) {
  const cfg = CONFIG_BY_ID[toolId];
  if (!cfg) return;
  if (cfg.openView) {
    switchView(cfg.openView);
    return;
  }
  currentTool = toolId;
  modalFiles = [];
  modalTitle.textContent = cfg.title;
  fileLabel.textContent = cfg.label;
  fileInput.multiple = Boolean(cfg.multiple);
  fileInput.accept = cfg.accept || ".pdf";
  fileInput.value = "";
  renderModalFileQueue();
  extraFields.innerHTML = cfg.fields || "";
  if (toolId === "batch") renderBatchParams();
  statusMsg.textContent = "";
  modal.classList.add("active");
};

window.closeModal = function() {
  modal.classList.remove("active");
};

async function parseErrorResponse(res) {
  let errMsg = "處理失敗";
  try {
    const err = await res.json();
    if (typeof err.detail === "string") errMsg = err.detail;
    else if (err.detail) errMsg = JSON.stringify(err.detail);
  } catch (_) {
    errMsg = `HTTP ${res.status}`;
  }
  return errMsg;
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

document.getElementById("toolForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const cfg = CONFIG_BY_ID[currentTool];
  const filesToSend = modalFiles.length ? modalFiles : Array.from(fileInput.files || []);
  if (!filesToSend.length) {
    statusMsg.style.color = "var(--red)";
    statusMsg.textContent = "❌ 請先選擇或拖放檔案";
    return;
  }

  const formData = new FormData();
  if (cfg.multiple) {
    for (const f of filesToSend) formData.append("files", f);
  } else {
    formData.append("file", filesToSend[0]);
  }

  let outFilename = cfg.filename;
  if (currentTool === "batch") {
    const act = document.getElementById("batchActionSelect").value;
    formData.append("action", act);
    outFilename = `batch_${act}.zip`;
    const bParams = {};
    extraFields.querySelectorAll("[data-bparam]").forEach(inp => {
      const key = inp.dataset.bparam;
      if (inp.type === "checkbox") bParams[key] = inp.checked;
      else if (inp.type === "number") bParams[key] = Number(inp.value);
      else bParams[key] = inp.value;
    });
    formData.append("params_json", JSON.stringify(bParams));
  } else {
    extraFields.querySelectorAll("input, select").forEach(inp => {
      if (inp.type === "checkbox") {
        formData.append(inp.name, inp.checked);
      } else if (inp.type === "file") {
        if (inp.files && inp.files[0]) formData.append(inp.name, inp.files[0]);
      } else {
        formData.append(inp.name, inp.value);
        if (currentTool === "ocr" && inp.name === "output_mode" && inp.value === "text") {
          outFilename = "ocr_extracted.txt";
        } else if (currentTool === "nup" && inp.name === "pages_per_sheet") {
          outFilename = `nup_${inp.value}in1.pdf`;
        }
      }
    });
  }

  submitBtn.disabled = true;
  statusMsg.style.color = "var(--accent)";
  statusMsg.textContent = "⏳ 正在本地記憶體處理中...";

  try {
    const res = await fetch(cfg.endpoint, { method: "POST", body: formData });
    if (!res.ok) throw new Error(await parseErrorResponse(res));

    const blob = await res.blob();
    triggerDownload(blob, outFilename);
    addSessionRecord(cfg.title, outFilename, blob);

    let extraInfo = "";
    const origSize = Number(res.headers.get("X-Original-Size") || 0);
    const compSize = Number(res.headers.get("X-Compressed-Size") || 0);
    if (origSize > 0 && compSize > 0) {
      const saved = (((origSize - compSize) / origSize) * 100).toFixed(1);
      extraInfo = `（${(origSize / 1024).toFixed(1)}KB → ${(compSize / 1024).toFixed(1)}KB，節省 ${saved}%）`;
    }

    statusMsg.style.color = "var(--green)";
    statusMsg.textContent = "✅ 處理完成！檔案已自動下載。" + extraInfo;
  } catch (err) {
    statusMsg.style.color = "var(--red)";
    statusMsg.textContent = "❌ 錯誤：" + err.message;
  } finally {
    submitBtn.disabled = false;
  }
});

// ============================================================
// VIEW 2: MULTI-TAB PDF READER + METADATA INSPECTOR
// ============================================================
const readerDocs = [];
let activeReaderId = null;

async function openReaderFiles(fileList) {
  const stage = document.getElementById("readerStage");
  for (const file of fileList) {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("include_thumbnails", "false");
    const res = await fetch("/api/inspect", { method: "POST", body: fd });
    if (!res.ok) {
      const msg = await parseErrorResponse(res);
      stage.innerHTML = `<p style="color:var(--red);align-self:center;">❌ 無法開啟 ${escapeHtml(file.name)}：${escapeHtml(msg)}</p>`;
      continue;
    }
    const info = await res.json();
    const docObj = {
      id: Date.now() + Math.random(),
      name: file.name,
      file,
      pageCount: info.page_count,
      metadata: info.metadata || {},
      curPage: 1,
      zoom: 1.5,
      hits: [],
      lastImgUrl: null
    };
    readerDocs.push(docObj);
    activeReaderId = docObj.id;
  }
  renderReaderTabs();
  renderReaderMetadata();
  renderReaderCurrentPage();
}

function getActiveReaderDoc() {
  return readerDocs.find(d => d.id === activeReaderId) || null;
}

function renderReaderTabs() {
  const strip = document.getElementById("readerTabs");
  strip.innerHTML = readerDocs.map(d => `
    <div class="doc-tab ${d.id === activeReaderId ? "active" : ""}" onclick="selectReaderTab(${d.id})">
      <span>📄 ${escapeHtml(d.name)} (${d.pageCount}頁)</span>
      <span onclick="closeReaderTab(event, ${d.id})" style="opacity:0.7;">&times;</span>
    </div>
  `).join("");
}

function renderReaderMetadata() {
  const box = document.getElementById("readerMetaBox");
  const d = getActiveReaderDoc();
  if (!d) {
    box.style.display = "none";
    box.innerHTML = "";
    return;
  }
  const entries = Object.entries(d.metadata || {}).filter(([, v]) => v && String(v).trim());
  if (!entries.length) {
    box.innerHTML = `<strong>隱藏 Metadata 檢視：</strong> <span style="color:var(--green);">✅ 乾淨無隱藏 Metadata 軌跡</span>`;
  } else {
    box.innerHTML = `
      <div><strong>隱藏 Metadata 檢視（共 ${entries.length} 項欄位）</strong> — 若需清除請使用「不可逆密文塗黑 & 清除軌跡」工具</div>
      <div class="meta-grid">
        ${entries.map(([k, v]) => `<div class="meta-kv"><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</div>`).join("")}
      </div>`;
  }
}

document.getElementById("readerMetaBtn").onclick = () => {
  const box = document.getElementById("readerMetaBox");
  renderReaderMetadata();
  box.style.display = box.style.display === "none" ? "block" : "none";
};

window.selectReaderTab = function(id) {
  activeReaderId = id;
  renderReaderTabs();
  renderReaderMetadata();
  renderReaderCurrentPage();
};

window.closeReaderTab = function(ev, id) {
  ev.stopPropagation();
  const idx = readerDocs.findIndex(d => d.id === id);
  if (idx >= 0) {
    if (readerDocs[idx].lastImgUrl) URL.revokeObjectURL(readerDocs[idx].lastImgUrl);
    readerDocs.splice(idx, 1);
  }
  activeReaderId = readerDocs.length ? readerDocs[0].id : null;
  renderReaderTabs();
  renderReaderMetadata();
  renderReaderCurrentPage();
};

async function renderReaderCurrentPage() {
  const doc = getActiveReaderDoc();
  const stage = document.getElementById("readerStage");
  const hasDoc = Boolean(doc);
  ["readerPrevBtn", "readerNextBtn", "readerZoomInBtn", "readerZoomOutBtn", "readerSearchBtn", "readerPrintBtn", "readerMetaBtn"].forEach(id => {
    document.getElementById(id).disabled = !hasDoc;
  });
  if (!doc) {
    document.getElementById("readerPageIndicator").textContent = "0 / 0";
    stage.innerHTML = `<p style="color:var(--muted);align-self:center;">請點擊上方「開啟 PDF 分頁」載入本機 PDF 檔案（支援 ← / → 方向鍵翻頁）。</p>`;
    return;
  }
  document.getElementById("readerPageIndicator").textContent = `${doc.curPage} / ${doc.pageCount}`;
  document.getElementById("readerZoomLabel").textContent = `${Math.round(doc.zoom * 100)}%`;

  const fd = new FormData();
  fd.append("file", doc.file);
  fd.append("page", String(doc.curPage));
  fd.append("zoom", String(doc.zoom));
  const res = await fetch("/api/render-page", { method: "POST", body: fd });
  if (!res.ok) return;
  const blob = await res.blob();
  if (doc.lastImgUrl) URL.revokeObjectURL(doc.lastImgUrl);
  doc.lastImgUrl = URL.createObjectURL(blob);

  const pageHit = doc.hits.find(h => h.page === doc.curPage);
  const hitOverlays = pageHit
    ? pageHit.rects.map(([x0, y0, x1, y1]) =>
        `<div class="search-hit-box" style="left:${x0*100}%;top:${y0*100}%;width:${(x1-x0)*100}%;height:${(y1-y0)*100}%;"></div>`
      ).join("")
    : "";

  stage.innerHTML = `
    <div class="page-canvas-box">
      <img id="readerRenderedImg" src="${doc.lastImgUrl}" alt="Page ${doc.curPage}" />
      ${hitOverlays}
    </div>`;
}

document.getElementById("readerFileInput").addEventListener("change", (e) => {
  if (e.target.files.length) openReaderFiles(e.target.files);
});
document.getElementById("readerPrevBtn").onclick = () => {
  const d = getActiveReaderDoc();
  if (d && d.curPage > 1) { d.curPage--; renderReaderCurrentPage(); }
};
document.getElementById("readerNextBtn").onclick = () => {
  const d = getActiveReaderDoc();
  if (d && d.curPage < d.pageCount) { d.curPage++; renderReaderCurrentPage(); }
};
document.getElementById("readerZoomInBtn").onclick = () => {
  const d = getActiveReaderDoc();
  if (d && d.zoom < 3.0) { d.zoom = +(d.zoom + 0.25).toFixed(2); renderReaderCurrentPage(); }
};
document.getElementById("readerZoomOutBtn").onclick = () => {
  const d = getActiveReaderDoc();
  if (d && d.zoom > 0.5) { d.zoom = +(d.zoom - 0.25).toFixed(2); renderReaderCurrentPage(); }
};
document.getElementById("readerSearchBtn").onclick = async () => {
  const d = getActiveReaderDoc();
  const q = document.getElementById("readerSearchInput").value.trim();
  const stat = document.getElementById("readerSearchStat");
  if (!d || !q) return;
  const fd = new FormData();
  fd.append("file", d.file);
  fd.append("query", q);
  const res = await fetch("/api/search-text", { method: "POST", body: fd });
  if (!res.ok) return;
  const data = await res.json();
  d.hits = data.hits || [];
  const totalMatches = d.hits.reduce((acc, h) => acc + h.count, 0);
  stat.textContent = totalMatches ? `找到 ${totalMatches} 處命中（${d.hits.length} 頁）` : "無符合結果";
  if (d.hits.length) d.curPage = d.hits[0].page;
  renderReaderCurrentPage();
};
document.getElementById("readerPrintBtn").onclick = () => {
  const img = document.getElementById("readerRenderedImg");
  if (!img) return;
  const win = window.open("", "_blank");
  win.document.write(`<img src="${img.src}" style="width:100%;" onload="window.print();window.close();" />`);
  win.document.close();
};

// ============================================================
// VIEW 3: VISUAL ORGANIZER
// ============================================================
let orgFile = null;
let orgItems = [];
let dragSrcIdx = null;

document.getElementById("orgFileInput").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  orgFile = f;
  const st = document.getElementById("orgStatus");
  st.style.color = "var(--accent)";
  st.textContent = "⏳ 正在純記憶體載入頁面縮圖...";
  const fd = new FormData();
  fd.append("file", f);
  fd.append("include_thumbnails", "true");
  fd.append("thumb_width", "200");
  try {
    const res = await fetch("/api/inspect", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await parseErrorResponse(res));
    const data = await res.json();
    orgItems = data.pages.map((p, idx) => ({
      uid: idx + "_" + Date.now(),
      page: p.page,
      rotate: 0,
      thumbnail: p.thumbnail
    }));
    renderOrgGrid();
    document.getElementById("orgExportBtn").disabled = false;
    st.style.color = "var(--green)";
    st.textContent = `已載入 ${orgItems.length} 頁，拖曳卡片即可調整順序。`;
  } catch (err) {
    st.style.color = "var(--red)";
    st.textContent = "❌ 錯誤：" + err.message;
  }
});

function renderOrgGrid() {
  const grid = document.getElementById("orgThumbGrid");
  grid.innerHTML = orgItems.map((item, idx) => `
    <div class="thumb-card" draggable="true" data-idx="${idx}">
      <img src="${item.thumbnail}" style="transform:rotate(${item.rotate}deg);" alt="Page ${item.page}" />
      <div class="thumb-meta">順序 #${idx + 1}（原第 ${item.page} 頁${item.rotate ? ` · 轉${item.rotate}°` : ""}）</div>
      <div class="thumb-actions">
        <button class="mini-btn" onclick="orgRotate(${idx})">↻ 旋轉</button>
        <button class="mini-btn" onclick="orgDup(${idx})">＋ 複製</button>
        <button class="mini-btn" onclick="orgDel(${idx})" style="color:var(--red);">✕ 刪除</button>
      </div>
    </div>
  `).join("");

  grid.querySelectorAll(".thumb-card").forEach(card => {
    card.addEventListener("dragstart", () => {
      dragSrcIdx = Number(card.dataset.idx);
      card.classList.add("dragging");
    });
    card.addEventListener("dragend", () => card.classList.remove("dragging"));
    card.addEventListener("dragover", e => e.preventDefault());
    card.addEventListener("drop", e => {
      e.preventDefault();
      const targetIdx = Number(card.dataset.idx);
      if (dragSrcIdx === null || dragSrcIdx === targetIdx) return;
      const [moved] = orgItems.splice(dragSrcIdx, 1);
      orgItems.splice(targetIdx, 0, moved);
      dragSrcIdx = null;
      renderOrgGrid();
    });
  });
}

window.orgRotate = (idx) => { orgItems[idx].rotate = (orgItems[idx].rotate + 90) % 360; renderOrgGrid(); };
window.orgDup = (idx) => {
  const src = orgItems[idx];
  orgItems.splice(idx + 1, 0, { ...src, uid: Date.now() + "_" + Math.random() });
  renderOrgGrid();
};
window.orgDel = (idx) => {
  if (orgItems.length <= 1) return;
  orgItems.splice(idx, 1);
  renderOrgGrid();
};

document.getElementById("orgExportBtn").onclick = async () => {
  if (!orgFile || !orgItems.length) return;
  const st = document.getElementById("orgStatus");
  st.style.color = "var(--accent)";
  st.textContent = "⏳ 正在重排並輸出 PDF...";
  const fd = new FormData();
  fd.append("file", orgFile);
  fd.append("page_ops_json", JSON.stringify(orgItems.map(i => ({ page: i.page, rotate: i.rotate }))));
  try {
    const res = await fetch("/api/organize", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await parseErrorResponse(res));
    const blob = await res.blob();
    triggerDownload(blob, "organized.pdf");
    addSessionRecord("視覺化頁面重排", "organized.pdf", blob);
    st.style.color = "var(--green)";
    st.textContent = "✅ 重排完成！organized.pdf 已自動下載。";
  } catch (err) {
    st.style.color = "var(--red)";
    st.textContent = "❌ 錯誤：" + err.message;
  }
};

// ============================================================
// VIEW 4: INTERACTIVE EDITOR, SIGNATURE PAD & STAMP
// ============================================================
let editorFile = null;
let editorPageCount = 0;
let editorCurPage = 1;
let editorTool = "text";
let editorAnnotations = [];
let pendingSignatureB64 = null;
let pendingStampB64 = null;
let editorLastImgUrl = null;

const sigCanvas = document.getElementById("sigCanvas");
const sigCtx = sigCanvas.getContext("2d");
let sigDrawing = false;
sigCtx.lineWidth = 3;
sigCtx.lineCap = "round";
sigCtx.strokeStyle = "#0f172a";

function getCanvasPos(canvas, e) {
  const r = canvas.getBoundingClientRect();
  return [(e.clientX - r.left) * (canvas.width / r.width), (e.clientY - r.top) * (canvas.height / r.height)];
}
sigCanvas.addEventListener("pointerdown", e => {
  sigDrawing = true;
  const [x, y] = getCanvasPos(sigCanvas, e);
  sigCtx.beginPath();
  sigCtx.moveTo(x, y);
});
sigCanvas.addEventListener("pointermove", e => {
  if (!sigDrawing) return;
  const [x, y] = getCanvasPos(sigCanvas, e);
  sigCtx.lineTo(x, y);
  sigCtx.stroke();
});
window.addEventListener("pointerup", () => { sigDrawing = false; });

document.getElementById("sigClearBtn").onclick = () => sigCtx.clearRect(0, 0, sigCanvas.width, sigCanvas.height);
document.getElementById("sigUseBtn").onclick = () => {
  pendingSignatureB64 = sigCanvas.toDataURL("image/png");
  document.getElementById("sigDrawer").style.display = "none";
  const st = document.getElementById("editorStatus");
  st.style.color = "var(--green)";
  st.textContent = "簽名已就緒！請在下方 PDF 頁面點擊要放置的位置。";
};

document.getElementById("editorStampInput").addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {
    pendingStampB64 = reader.result;
    const st = document.getElementById("editorStatus");
    st.style.color = "var(--green)";
    st.textContent = `印章圖片「${f.name}」已就緒！請在下方 PDF 頁面點擊要放置的位置。`;
  };
  reader.readAsDataURL(f);
});

document.querySelectorAll("[data-etool]").forEach(btn => {
  btn.addEventListener("click", () => {
    editorTool = btn.dataset.etool;
    document.querySelectorAll("[data-etool]").forEach(b => b.classList.toggle("active", b === btn));
    document.getElementById("sigDrawer").style.display = editorTool === "signature" ? "block" : "none";
    document.getElementById("editorTextInput").style.display = editorTool === "text" ? "inline-block" : "none";
    document.getElementById("editorStampLabel").style.display = editorTool === "stamp" ? "inline-flex" : "none";
  });
});

document.getElementById("editorFileInput").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  const st = document.getElementById("editorStatus");
  editorFile = f;
  editorAnnotations = [];
  editorCurPage = 1;
  const fd = new FormData();
  fd.append("file", f);
  fd.append("include_thumbnails", "false");
  const res = await fetch("/api/inspect", { method: "POST", body: fd });
  if (!res.ok) {
    st.style.color = "var(--red)";
    st.textContent = "❌ 錯誤：" + (await parseErrorResponse(res));
    return;
  }
  const info = await res.json();
  editorPageCount = info.page_count;
  ["editorSaveBtn", "editorPrevBtn", "editorNextBtn", "editorUndoBtn", "editorClearBtn"].forEach(id => {
    document.getElementById(id).disabled = false;
  });
  st.textContent = "";
  renderEditorPage();
});

async function renderEditorPage() {
  if (!editorFile) return;
  document.getElementById("editorPageLabel").textContent = `${editorCurPage} / ${editorPageCount}`;
  const fd = new FormData();
  fd.append("file", editorFile);
  fd.append("page", String(editorCurPage));
  fd.append("zoom", "1.5");
  const res = await fetch("/api/render-page", { method: "POST", body: fd });
  if (!res.ok) return;
  if (editorLastImgUrl) URL.revokeObjectURL(editorLastImgUrl);
  editorLastImgUrl = URL.createObjectURL(await res.blob());

  const stage = document.getElementById("editorStage");
  stage.innerHTML = `
    <div class="page-canvas-box" id="editorCanvasBox">
      <img id="editorBgImg" src="${editorLastImgUrl}" alt="Editor Page" />
      <canvas id="editorOverlay" class="overlay-canvas"></canvas>
    </div>`;

  const img = document.getElementById("editorBgImg");
  img.onload = () => {
    const ov = document.getElementById("editorOverlay");
    ov.width = img.naturalWidth;
    ov.height = img.naturalHeight;
    bindEditorCanvasEvents(ov);
    redrawEditorOverlay();
  };
}

function bindEditorCanvasEvents(ov) {
  let drawing = false;
  let startPt = null;
  let freePts = [];

  ov.addEventListener("pointerdown", e => {
    const r = ov.getBoundingClientRect();
    const nx = (e.clientX - r.left) / r.width;
    const ny = (e.clientY - r.top) / r.height;
    const color = document.getElementById("editorColor").value;
    const size = Number(document.getElementById("editorSize").value || 18);

    if (editorTool === "text") {
      const txt = document.getElementById("editorTextInput").value.trim();
      if (!txt) {
        const st = document.getElementById("editorStatus");
        st.style.color = "var(--amber)";
        st.textContent = "請先在工具列的文字輸入框填寫要放置的內容。";
        return;
      }
      editorAnnotations.push({ page: editorCurPage, type: "text", x: nx, y: ny, text: txt, fontsize: size, color });
      redrawEditorOverlay();
      return;
    }

    if (editorTool === "signature") {
      if (!pendingSignatureB64) {
        document.getElementById("sigDrawer").style.display = "block";
        return;
      }
      editorAnnotations.push({
        page: editorCurPage,
        type: "signature",
        x: Math.max(0, nx - 0.12),
        y: Math.max(0, ny - 0.04),
        w: 0.25,
        h: 0.08,
        image_b64: pendingSignatureB64
      });
      redrawEditorOverlay();
      return;
    }

    if (editorTool === "stamp") {
      if (!pendingStampB64) {
        const st = document.getElementById("editorStatus");
        st.style.color = "var(--amber)";
        st.textContent = "請先點擊上方「選擇印章圖」上傳 PNG/JPG 圖片。";
        return;
      }
      editorAnnotations.push({
        page: editorCurPage,
        type: "image",
        x: Math.max(0, nx - 0.09),
        y: Math.max(0, ny - 0.06),
        w: 0.18,
        h: 0.12,
        image_b64: pendingStampB64
      });
      redrawEditorOverlay();
      return;
    }

    drawing = true;
    startPt = [nx, ny];
    freePts = [[nx, ny]];
  });

  ov.addEventListener("pointermove", e => {
    if (!drawing) return;
    const r = ov.getBoundingClientRect();
    const nx = (e.clientX - r.left) / r.width;
    const ny = (e.clientY - r.top) / r.height;
    if (editorTool === "draw") {
      freePts.push([nx, ny]);
      redrawEditorOverlay({ tempDraw: freePts });
    } else {
      redrawEditorOverlay({
        tempRect: {
          x: Math.min(startPt[0], nx),
          y: Math.min(startPt[1], ny),
          w: Math.abs(nx - startPt[0]),
          h: Math.abs(ny - startPt[1])
        }
      });
    }
  });

  ov.addEventListener("pointerup", e => {
    if (!drawing) return;
    drawing = false;
    const r = ov.getBoundingClientRect();
    const nx = (e.clientX - r.left) / r.width;
    const ny = (e.clientY - r.top) / r.height;
    const color = document.getElementById("editorColor").value;
    const size = Number(document.getElementById("editorSize").value || 18);

    if (editorTool === "draw" && freePts.length > 1) {
      editorAnnotations.push({ page: editorCurPage, type: "draw", points: freePts, color, width: Math.max(1.5, size / 6) });
    } else if (["highlight", "rect", "redact_rect"].includes(editorTool)) {
      const w = Math.abs(nx - startPt[0]);
      const h = Math.abs(ny - startPt[1]);
      if (w > 0.005 && h > 0.005) {
        editorAnnotations.push({
          page: editorCurPage,
          type: editorTool,
          x: Math.min(startPt[0], nx),
          y: Math.min(startPt[1], ny),
          w,
          h,
          color: editorTool === "highlight" ? "#facc15" : color,
          width: 2.5
        });
      }
    }
    redrawEditorOverlay();
  });
}

function redrawEditorOverlay(preview = {}) {
  const ov = document.getElementById("editorOverlay");
  if (!ov) return;
  const ctx = ov.getContext("2d");
  const W = ov.width, H = ov.height;
  ctx.clearRect(0, 0, W, H);

  const pageAnns = editorAnnotations.filter(a => a.page === editorCurPage);
  for (const a of pageAnns) {
    if (a.type === "text") {
      ctx.fillStyle = a.color || "#000";
      ctx.font = `${Math.round((a.fontsize || 16) * 1.5)}px sans-serif`;
      ctx.fillText(a.text, a.x * W, (a.y * H) + (a.fontsize || 16) * 1.5);
    } else if (a.type === "highlight") {
      ctx.fillStyle = "rgba(250, 204, 21, 0.42)";
      ctx.fillRect(a.x * W, a.y * H, a.w * W, a.h * H);
    } else if (a.type === "rect") {
      ctx.strokeStyle = a.color || "#ef4444";
      ctx.lineWidth = 3;
      ctx.strokeRect(a.x * W, a.y * H, a.w * W, a.h * H);
    } else if (a.type === "redact_rect") {
      ctx.fillStyle = "#000000";
      ctx.fillRect(a.x * W, a.y * H, a.w * W, a.h * H);
    } else if (a.type === "draw" && a.points.length > 1) {
      ctx.strokeStyle = a.color || "#000";
      ctx.lineWidth = (a.width || 2.5) * 1.5;
      ctx.beginPath();
      ctx.moveTo(a.points[0][0] * W, a.points[0][1] * H);
      for (const [px, py] of a.points.slice(1)) ctx.lineTo(px * W, py * H);
      ctx.stroke();
    } else if (a.type === "signature" || a.type === "image") {
      const im = new Image();
      im.src = a.image_b64;
      im.onload = () => ctx.drawImage(im, a.x * W, a.y * H, a.w * W, a.h * H);
      if (im.complete) ctx.drawImage(im, a.x * W, a.y * H, a.w * W, a.h * H);
    }
  }

  if (preview.tempRect) {
    const tr = preview.tempRect;
    ctx.strokeStyle = "#00e5ff";
    ctx.setLineDash([6, 4]);
    ctx.lineWidth = 2;
    ctx.strokeRect(tr.x * W, tr.y * H, tr.w * W, tr.h * H);
    ctx.setLineDash([]);
  }
  if (preview.tempDraw && preview.tempDraw.length > 1) {
    ctx.strokeStyle = document.getElementById("editorColor").value;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(preview.tempDraw[0][0] * W, preview.tempDraw[0][1] * H);
    for (const [px, py] of preview.tempDraw.slice(1)) ctx.lineTo(px * W, py * H);
    ctx.stroke();
  }
}

document.getElementById("editorPrevBtn").onclick = () => { if (editorCurPage > 1) { editorCurPage--; renderEditorPage(); } };
document.getElementById("editorNextBtn").onclick = () => { if (editorCurPage < editorPageCount) { editorCurPage++; renderEditorPage(); } };
document.getElementById("editorUndoBtn").onclick = () => { editorAnnotations.pop(); redrawEditorOverlay(); };
document.getElementById("editorClearBtn").onclick = () => {
  editorAnnotations = editorAnnotations.filter(a => a.page !== editorCurPage);
  redrawEditorOverlay();
};

document.getElementById("editorSaveBtn").onclick = async () => {
  const st = document.getElementById("editorStatus");
  if (!editorFile || !editorAnnotations.length) {
    st.style.color = "var(--amber)";
    st.textContent = "請先在頁面上新增至少一項標註、簽名或塗黑。";
    return;
  }
  st.style.color = "var(--accent)";
  st.textContent = "⏳ 正在永久寫入標註與簽名...";
  const fd = new FormData();
  fd.append("file", editorFile);
  fd.append("annotations_json", JSON.stringify(editorAnnotations));
  try {
    const res = await fetch("/api/edit", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await parseErrorResponse(res));
    const blob = await res.blob();
    triggerDownload(blob, "edited_signed.pdf");
    addSessionRecord("互動編輯 & 簽名", "edited_signed.pdf", blob);
    st.style.color = "var(--green)";
    st.textContent = "✅ 編輯完成！edited_signed.pdf 已自動下載。";
  } catch (err) {
    st.style.color = "var(--red)";
    st.textContent = "❌ 錯誤：" + err.message;
  }
};

// ============================================================
// VIEW 5: COMPARE PDF
// ============================================================
document.getElementById("compareForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fA = document.getElementById("compareFileA").files[0];
  const fB = document.getElementById("compareFileB").files[0];
  const st = document.getElementById("compareStatus");
  const out = document.getElementById("compareResults");
  if (!fA || !fB) return;

  st.style.color = "var(--accent)";
  st.textContent = "⏳ 正在逐頁執行文字與視覺像素比對...";
  out.innerHTML = "";
  const fd = new FormData();
  fd.append("file_a", fA);
  fd.append("file_b", fB);

  try {
    const res = await fetch("/api/compare", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await parseErrorResponse(res));
    const data = await res.json();
    st.style.color = data.identical ? "var(--green)" : "var(--amber)";
    st.textContent = data.identical
      ? `✅ 兩份檔案完全一致（共 ${data.pages_a} 頁）。`
      : `⚠ 偵測到差異：A 共 ${data.pages_a} 頁 / B 共 ${data.pages_b} 頁（文字新增 ${data.total_added_lines} 行、刪除 ${data.total_removed_lines} 行）。`;

    out.innerHTML = data.pages.map(p => `
      <div class="compare-page-card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong>第 ${p.page} 頁</strong>
          <span style="font-family:monospace;color:${p.has_diff ? "var(--red)" : "var(--green)"};">
            ${p.has_diff ? `像素差異 ${p.diff_percent}% · +${p.added_lines} / -${p.removed_lines} 行` : "無差異"}
          </span>
        </div>
        <div class="compare-imgs">
          <figure><figcaption>原始版本 (A)</figcaption><img src="${p.img_a}" /></figure>
          <figure><figcaption>修訂版本 (B)</figcaption><img src="${p.img_b}" /></figure>
          <figure><figcaption>紅色差異標記</figcaption><img src="${p.img_diff}" /></figure>
        </div>
        ${p.text_diff ? `<pre class="diff-pre">${escapeHtml(p.text_diff)}</pre>` : ""}
      </div>
    `).join("");
  } catch (err) {
    st.style.color = "var(--red)";
    st.textContent = "❌ 錯誤：" + err.message;
  }
});

// ============================================================
// VIEW 6: CHAINED TASKS PIPELINE
// ============================================================
const pipelineSteps = [];

const PIPELINE_DEFAULTS = {
  rotate: { label: "旋轉頁面", params: { angle: 90, page_range: "all" } },
  compress: { label: "壓縮 PDF", params: { level: "medium" } },
  page_numbers: { label: "加入頁碼", params: { position: "bottom-center", fmt: "{n} / {total}" } },
  watermark: { label: "加上浮水印", params: { text: "CONFIDENTIAL", opacity: 0.35, angle: -45 } },
  redact: { label: "密文塗黑 & 清軌跡", params: { keywords: "", scrub_metadata: true } },
  remove_pages: { label: "刪除頁面", params: { page_range: "1" } },
  encrypt: { label: "AES-256 加密", params: { password: "" } }
};

function renderPipelineSteps() {
  const list = document.getElementById("pipelineStepList");
  if (!pipelineSteps.length) {
    list.innerHTML = `<p style="color:var(--muted);font-size:0.86rem;">尚未加入步驟，請從上方選單新增至少 1 個處理動作。</p>`;
    return;
  }
  list.innerHTML = pipelineSteps.map((s, idx) => {
    let controls = "";
    if (s.op === "rotate") {
      controls = `角度 <input type="number" value="${escapeHtml(s.params.angle)}" onchange="updatePipeParam(${idx},'angle',Number(this.value))" style="width:80px;" /> 頁碼 <input type="text" value="${escapeHtml(s.params.page_range)}" onchange="updatePipeParam(${idx},'page_range',this.value)" style="width:90px;" />`;
    } else if (s.op === "compress") {
      controls = `等級 <select onchange="updatePipeParam(${idx},'level',this.value)" style="width:120px;"><option value="low" ${s.params.level==="low"?"selected":""}>low</option><option value="medium" ${s.params.level==="medium"?"selected":""}>medium</option><option value="high" ${s.params.level==="high"?"selected":""}>high</option></select>`;
    } else if (s.op === "page_numbers") {
      controls = `格式 <input type="text" value="${escapeHtml(s.params.fmt)}" onchange="updatePipeParam(${idx},'fmt',this.value)" style="width:140px;" />`;
    } else if (s.op === "watermark") {
      controls = `文字 <input type="text" value="${escapeHtml(s.params.text)}" onchange="updatePipeParam(${idx},'text',this.value)" style="width:180px;" />`;
    } else if (s.op === "redact") {
      controls = `關鍵字 <input type="text" value="${escapeHtml(s.params.keywords)}" placeholder="逗號分隔" onchange="updatePipeParam(${idx},'keywords',this.value)" style="width:180px;" />`;
    } else if (s.op === "remove_pages") {
      controls = `頁碼 <input type="text" value="${escapeHtml(s.params.page_range)}" onchange="updatePipeParam(${idx},'page_range',this.value)" style="width:100px;" />`;
    } else if (s.op === "encrypt") {
      controls = `密碼 <input type="password" value="${escapeHtml(s.params.password)}" placeholder="設定密碼" onchange="updatePipeParam(${idx},'password',this.value)" style="width:140px;" />`;
    }
    return `
      <div class="pipeline-step">
        <div><strong>#${idx + 1} ${escapeHtml(PIPELINE_DEFAULTS[s.op].label)}</strong></div>
        <div class="toolbar">${controls} <button class="mini-btn" style="color:var(--red);" onclick="removePipeStep(${idx})">移除</button></div>
      </div>`;
  }).join("");
}

window.updatePipeParam = (idx, key, val) => { pipelineSteps[idx].params[key] = val; };
window.removePipeStep = (idx) => { pipelineSteps.splice(idx, 1); renderPipelineSteps(); };

document.getElementById("pipelineAddStepBtn").onclick = () => {
  const op = document.getElementById("pipelineOpSelect").value;
  pipelineSteps.push({ op, params: { ...PIPELINE_DEFAULTS[op].params } });
  renderPipelineSteps();
};

document.getElementById("pipelineRunBtn").onclick = async () => {
  const f = document.getElementById("pipelineFileInput").files[0];
  const st = document.getElementById("pipelineStatus");
  if (!f) { st.style.color = "var(--red)"; st.textContent = "❌ 請先選擇 PDF 檔案"; return; }
  if (!pipelineSteps.length) { st.style.color = "var(--red)"; st.textContent = "❌ 請至少加入 1 個步驟"; return; }

  st.style.color = "var(--accent)";
  st.textContent = `⏳ 正在依序執行 ${pipelineSteps.length} 個純記憶體步驟...`;
  const fd = new FormData();
  fd.append("file", f);
  fd.append("steps_json", JSON.stringify(pipelineSteps));
  try {
    const res = await fetch("/api/pipeline", { method: "POST", body: fd });
    if (!res.ok) throw new Error(await parseErrorResponse(res));
    const blob = await res.blob();
    triggerDownload(blob, "chained_output.pdf");
    addSessionRecord(`串聯任務 (${pipelineSteps.length} 步)`, "chained_output.pdf", blob);
    st.style.color = "var(--green)";
    st.textContent = "✅ 串聯任務全部完成！chained_output.pdf 已自動下載。";
  } catch (err) {
    st.style.color = "var(--red)";
    st.textContent = "❌ 錯誤：" + err.message;
  }
};

renderPipelineSteps();
