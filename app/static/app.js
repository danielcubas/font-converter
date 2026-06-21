"use strict";

const $ = (sel) => document.querySelector(sel);
const fmtBytes = (n) => {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(2)} MB`;
};

const state = {
  file: null,
  sourceFormat: null,   // detectado no cliente pela extensao (dica)
  previewFontFace: null,
};

// --- elementos ---
const dropzone = $("#dropzone");
const fileInput = $("#fileInput");
const fileMeta = $("#fileMeta");
const fmtBadge = $("#fmtBadge");
const fileNameEl = $("#fileName");
const fileSizeEl = $("#fileSize");
const clearFileBtn = $("#clearFile");
const convertBtn = $("#convertBtn");
const errorMsg = $("#errorMsg");
const resultsCard = $("#resultsCard");
const otfWrap = $("#otfWrap");
const otfCheckbox = otfWrap.querySelector("input");

// --------------------------------------------------------------------------
// Upload / dropzone
// --------------------------------------------------------------------------
dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
});
fileInput.addEventListener("change", () => { if (fileInput.files[0]) setFile(fileInput.files[0]); });

["dragenter", "dragover"].forEach((ev) =>
  dropzone.addEventListener(ev, (e) => { e.preventDefault(); dropzone.classList.add("drag"); })
);
["dragleave", "drop"].forEach((ev) =>
  dropzone.addEventListener(ev, (e) => { e.preventDefault(); dropzone.classList.remove("drag"); })
);
dropzone.addEventListener("drop", (e) => {
  const f = e.dataTransfer.files[0];
  if (f) setFile(f);
});

clearFileBtn.addEventListener("click", () => {
  state.file = null;
  fileInput.value = "";
  fileMeta.classList.add("hidden");
  convertBtn.disabled = true;
  resultsCard.classList.add("hidden");
});

function setFile(file) {
  const ext = (file.name.split(".").pop() || "").toLowerCase();
  const known = ["ttf", "otf", "woff", "woff2", "eot"];
  if (!known.includes(ext)) {
    showError("Extensao nao suportada. Use TTF, OTF, WOFF, WOFF2 ou EOT.");
    return;
  }
  hideError();
  state.file = file;
  state.sourceFormat = ext;
  fmtBadge.textContent = ext;
  fileNameEl.textContent = file.name;
  fileSizeEl.textContent = fmtBytes(file.size);
  fileMeta.classList.remove("hidden");
  convertBtn.disabled = false;

  // Dica de OTF: so faz sentido quando a origem ja e OpenType-CFF (otf/woff-cff)
  // O backend valida de fato; aqui apenas orientamos para ttf/eot/woff comuns.
  const cffLikely = ext === "otf";
  otfCheckbox.disabled = !cffLikely;
  otfWrap.classList.toggle("disabled", !cffLikely);
  if (!cffLikely) otfCheckbox.checked = false;
}

// --------------------------------------------------------------------------
// Converter
// --------------------------------------------------------------------------
convertBtn.addEventListener("click", convert);

async function convert() {
  if (!state.file) return;
  const formats = [...document.querySelectorAll(".formats input:checked")].map((c) => c.value);
  if (formats.length === 0) { showError("Selecione ao menos um formato de saida."); return; }
  hideError();

  const fd = new FormData();
  fd.append("file", state.file);
  fd.append("formats", formats.join(","));
  const family = $("#optFamily").value.trim();
  const weight = $("#optWeight").value.trim();
  const style = $("#optStyle").value;
  if (family) fd.append("family", family);
  if (weight) fd.append("weight", weight);
  if (style) fd.append("style", style);
  fd.append("font_display", $("#optDisplay").value);
  fd.append("url_base", $("#optUrlBase").value.trim());

  convertBtn.disabled = true;
  convertBtn.classList.add("loading");
  convertBtn.textContent = "Convertendo…";

  try {
    const res = await fetch("/api/convert", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Falha na conversao.");
    renderResults(data);
  } catch (err) {
    showError(err.message);
  } finally {
    convertBtn.disabled = false;
    convertBtn.classList.remove("loading");
    convertBtn.textContent = "Converter";
  }
}

// --------------------------------------------------------------------------
// Render resultados
// --------------------------------------------------------------------------
function renderResults(data) {
  // Preenche campos detectados se o usuario deixou em branco
  if (!$("#optFamily").value.trim()) $("#optFamily").value = data.detected.family;
  if (!$("#optWeight").value.trim()) $("#optWeight").value = data.detected.weight;

  // Notes
  const notesEl = $("#notes");
  if (data.notes && data.notes.length) {
    notesEl.innerHTML = "<ul>" + data.notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("") + "</ul>";
    notesEl.classList.remove("hidden");
  } else {
    notesEl.classList.add("hidden");
  }

  // Lista de arquivos
  const list = $("#fileList");
  list.innerHTML = "";
  data.files.forEach((f) => {
    const li = document.createElement("li");
    li.innerHTML =
      `<span class="fmt">${f.format}</span>` +
      `<span class="fname">${escapeHtml(f.filename)}</span>` +
      `<span class="fsize">${fmtBytes(f.size)}</span>` +
      `<a class="btn-secondary" href="${f.url}" download>⤓ Baixar</a>`;
    list.appendChild(li);
  });

  // ZIP
  $("#zipBtn").href = data.zip_url;

  // CSS
  $("#cssOut").textContent = data.css;

  // Preview: usa o melhor arquivo disponivel (woff2 > woff > ttf > otf)
  setupPreview(data);

  resultsCard.classList.remove("hidden");
  resultsCard.scrollIntoView({ behavior: "smooth", block: "start" });
}

// --------------------------------------------------------------------------
// Preview ao vivo via FontFace API
// --------------------------------------------------------------------------
const PREVIEW_PRIORITY = ["woff2", "woff", "ttf", "otf"];

async function setupPreview(data) {
  const byFmt = Object.fromEntries(data.files.map((f) => [f.format, f]));
  const pick = PREVIEW_PRIORITY.map((p) => byFmt[p]).find(Boolean);
  const box = $("#previewBox");
  if (!pick) { box.textContent = "(sem formato para pre-visualizar)"; return; }

  // Remove fonte anterior
  if (state.previewFontFace) {
    try { document.fonts.delete(state.previewFontFace); } catch (e) {}
  }
  try {
    const ff = new FontFace("FontPreview", `url(${pick.url})`);
    await ff.load();
    document.fonts.add(ff);
    state.previewFontFace = ff;
    box.style.fontFamily = '"FontPreview", sans-serif';
  } catch (e) {
    box.style.fontFamily = "sans-serif";
  }
}

$("#previewText").addEventListener("input", (e) => {
  $("#previewBox").textContent = e.target.value || " ";
});
$("#previewSize").addEventListener("input", (e) => {
  $("#previewBox").style.fontSize = `${e.target.value}px`;
});

// --------------------------------------------------------------------------
// Copiar CSS
// --------------------------------------------------------------------------
$("#copyCss").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("#cssOut").textContent);
    const btn = $("#copyCss");
    btn.textContent = "Copiado!";
    setTimeout(() => (btn.textContent = "Copiar"), 1500);
  } catch (e) {}
});

// --------------------------------------------------------------------------
// Util
// --------------------------------------------------------------------------
function showError(msg) { errorMsg.textContent = msg; errorMsg.classList.remove("hidden"); }
function hideError() { errorMsg.classList.add("hidden"); }
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
