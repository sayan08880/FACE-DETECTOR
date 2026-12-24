"use strict";

const $ = (id) => document.getElementById(id);
const pct = (v) => (v === null || v === undefined ? "—" : `${(v * 100).toFixed(1)}%`);
const secs = (v) => (v === null || v === undefined ? "—" : `${v.toFixed(2)} s`);
const DEFAULT_THRESHOLD = Math.round(Number(document.body.dataset.defaultThreshold) * 100);
const MAX_BYTES = Number(document.body.dataset.maxMb) * 1024 * 1024;
const API_BASE = (window.FACE_API_URL || document.body.dataset.apiBase || "").replace(/\/+$/, "");

// Images exist only here, in browser memory, for this tab's session.
const state = { file: null, originalUrl: null, annotatedUrl: null, zoom: null, view: "split", page: 1, pages: 1, request: null, epoch: 0 };
const charts = {};

async function api(path, options) {
  const response = await fetch(`${API_BASE}${path}`, { credentials: "include", ...options });
  const body = await response.json().catch(() => null);
  if (!body || !response.ok) throw new Error(body?.error?.message || `Request failed (${response.status})`);
  return body;
}

function setStatus(message, isError = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", isError);
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function fillKv(list, pairs) {
  list.replaceChildren(...pairs.flatMap(([k, v]) => [el("dt", k), el("dd", String(v ?? "—"))]));
}

/* ---------- navigation ---------- */
const PAGES = ["dashboard", "detection", "analytics", "history", "about"];
function route() {
  const name = PAGES.includes(location.hash.slice(1)) ? location.hash.slice(1) : "dashboard";
  PAGES.forEach((p) => ($(`page-${p}`).hidden = p !== name));
  document.querySelectorAll("nav a").forEach((a) =>
    a.hash === `#${name}` ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  window.scrollTo(0, 0);
  if (name === "dashboard" || name === "analytics") loadStatistics();
  if (name === "history") loadHistory();
  if (name === "about") loadModelInfo();
  if (name === "detection") applyZoom();
}

/* ---------- upload ---------- */
function formatSize(bytes) {
  return bytes < 1048576 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1048576).toFixed(2)} MB`;
}

function selectFile(file) {
  if (!file) return;
  if (!/\.(jpe?g|png)$/i.test(file.name)) return setStatus("Only JPG, JPEG and PNG files are supported.", true);
  if (file.size > MAX_BYTES) return setStatus(`File is ${formatSize(file.size)}; the limit is ${formatSize(MAX_BYTES)}.`, true);
  clearSession();
  state.file = file;
  state.originalUrl = URL.createObjectURL(file);
  $("preview").src = state.originalUrl;
  $("preview").hidden = false;
  $("dropText").hidden = true;
  $("fileMeta").textContent = `${file.name} · ${formatSize(file.size)}`;
  setButtons(false);
  setStatus("Ready.");
}

function setButtons(busy) {
  $("detectBtn").disabled = $("compareBtn").disabled = busy || !state.file;
  $("clearImageBtn").disabled = !state.file;
}

// XMLHttpRequest, because fetch() cannot report upload progress.
function upload(path, fields) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    state.request = xhr;
    const form = new FormData();
    form.append("image", state.file);
    Object.entries(fields).forEach(([k, v]) => form.append(k, v));
    const progress = $("progress");
    progress.hidden = false;
    progress.classList.remove("busy");
    $("progressBar").style.width = "0";
    xhr.upload.onprogress = (e) => {
      if (!e.lengthComputable) return;
      $("progressBar").style.width = `${(e.loaded / e.total) * 100}%`;
      setStatus(`Uploading… ${Math.round((e.loaded / e.total) * 100)}%`);
    };
    xhr.upload.onload = () => { progress.classList.add("busy"); setStatus("Running the model…"); };
    xhr.onload = () => {
      let body = null;
      try { body = JSON.parse(xhr.responseText); } catch { /* not JSON */ }
      if (xhr.status === 200 && body) resolve(body);
      else reject(new Error(body?.error?.message || `Request failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Could not reach the server."));
    xhr.onabort = () => reject(new Error("aborted"));
    xhr.onloadend = () => { if (state.request === xhr) { progress.hidden = true; state.request = null; } };
    xhr.open("POST", path);
    xhr.send(form);
  });
}

async function run(task) {
  const epoch = state.epoch;
  setButtons(true);
  try {
    await task(() => epoch !== state.epoch);
  } catch (error) {
    if (epoch === state.epoch) setStatus(error.message, true);
  } finally {
    setButtons(false);
  }
}

function dataUrlToBlob(dataUrl) {
  const [header, data] = dataUrl.split(",");
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
  return new Blob([bytes], { type: header.slice(5, header.indexOf(";")) });
}

const detect = () => run(async (stale) => {
  const body = await upload("/api/detect", { confidence: $("slider").value / 100 });
  if (stale()) return;
  showResults(body);
  const n = body.statistics.total_faces;
  setStatus(`Found ${n} face${n === 1 ? "" : "s"}.${body.saved_to_history ? "" : " (Could not save to history.)"}`);
});

const compare = () => run(async (stale) => {
  const body = await upload("/api/compare", {});
  if (stale()) return;
  showComparison(body.results);
  setStatus("Comparison ready.");
  location.hash = "analytics";
});

/* ---------- results ---------- */
function showResults({ statistics: s, faces, annotated_image: image, confidence_distribution: dist }) {
  if (state.annotatedUrl) URL.revokeObjectURL(state.annotatedUrl);
  state.annotatedUrl = URL.createObjectURL(dataUrlToBlob(image));

  $("resFaces").textContent = s.total_faces;
  $("resAvg").textContent = pct(s.average_confidence);
  $("resHigh").textContent = pct(s.highest_confidence);
  $("resLow").textContent = pct(s.lowest_confidence);
  $("resTime").textContent = secs(s.processing_time);
  $("resSize").textContent = `${s.image_width}×${s.image_height}`;
  $("resThreshold").textContent = `${Math.round(s.confidence_threshold * 100)}%`;

  $("faceList").replaceChildren(...faces.map((f) => faceItem(f)));
  $("noFaces").hidden = faces.length > 0;

  $("originalImg").src = state.originalUrl;
  $("annotatedImg").onload = applyZoom;
  $("originalImg").onload = applyZoom;
  $("annotatedImg").src = state.annotatedUrl;
  $("downloadBtn").href = state.annotatedUrl;
  $("downloadBtn").download = `${state.file.name.replace(/\.[^.]+$/, "")}-faces.jpg`;
  $("results").hidden = false;
  state.zoom = null;
  applyZoom();
  drawBars("distChart", "distEmpty", dist.map((d) => d.label), dist.map((d) => d.count), "Faces");
  $("results").scrollIntoView({ behavior: "smooth", block: "start" });
}

function faceItem(face) {
  const b = face.bounding_box;
  const item = el("li");
  item.append(el("strong", `#${face.face_number} · ${pct(face.confidence)}`),
    el("div", `x ${b.x1}, y ${b.y1} · ${b.width}×${b.height} px`, "muted"));
  const meter = el("div", undefined, "meter");
  const fill = el("i");
  fill.style.width = `${face.confidence * 100}%`;
  meter.append(fill);
  item.append(meter);
  return item;
}

function showComparison(results) {
  drawBars("compareChart", "compareEmpty", results.map((r) => `${Math.round(r.threshold * 100)}%`),
    results.map((r) => r.total_faces), "Faces");
  $("compareTable").hidden = false;
  $("compareTable").tBodies[0].replaceChildren(...results.map((r) => {
    const row = el("tr");
    [`${Math.round(r.threshold * 100)}%`, r.total_faces, pct(r.average_confidence), pct(r.highest_confidence), pct(r.lowest_confidence)]
      .forEach((v) => row.append(el("td", v)));
    return row;
  }));
}

/* ---------- viewer ---------- */
function visiblePanes() {
  return [...$("viewer").querySelectorAll("figure:not([hidden]) .scroll")];
}

function fitScale() {
  const pane = visiblePanes()[0];
  const img = pane?.querySelector("img");
  if (!img?.naturalWidth || !pane.clientWidth) return 1;
  return Math.min(pane.clientWidth / img.naturalWidth, pane.clientHeight / img.naturalHeight, 1);
}

function applyZoom() {
  const scale = state.zoom ?? fitScale();
  visiblePanes().forEach((pane) => {
    const img = pane.querySelector("img");
    if (!img.naturalWidth) return;
    img.style.width = `${Math.floor(img.naturalWidth * scale)}px`;
    pane.classList.toggle("zoomed", state.zoom !== null);
  });
  $("zoomLabel").textContent = state.zoom === null ? "Fit" : `${Math.round(scale * 100)}%`;
}

function zoomBy(factor) {
  state.zoom = Math.min(8, Math.max(0.05, (state.zoom ?? fitScale()) * factor));
  applyZoom();
}

function setView(view) {
  state.view = view;
  document.querySelectorAll("#viewModes .chip").forEach((c) => c.classList.toggle("active", c.dataset.view === view));
  $("viewer").classList.toggle("split-view", view === "split");
  $("viewer").querySelectorAll("figure").forEach((f) => (f.hidden = view !== "split" && f.dataset.pane !== view));
  applyZoom();
}

function setupPanning() {
  const panes = [...$("viewer").querySelectorAll(".scroll")];
  panes.forEach((pane, index) => {
    // Keep the two images aligned while comparing.
    pane.addEventListener("scroll", () => {
      const other = panes[1 - index];
      if (Math.abs(other.scrollLeft - pane.scrollLeft) > 1) other.scrollLeft = pane.scrollLeft;
      if (Math.abs(other.scrollTop - pane.scrollTop) > 1) other.scrollTop = pane.scrollTop;
    });
    let last = null;
    pane.addEventListener("pointerdown", (e) => {
      if (e.pointerType !== "mouse") return;
      e.preventDefault();
      last = [e.clientX, e.clientY];
      pane.setPointerCapture(e.pointerId);
    });
    pane.addEventListener("pointermove", (e) => {
      if (!last) return;
      pane.scrollBy(last[0] - e.clientX, last[1] - e.clientY);
      last = [e.clientX, e.clientY];
    });
    pane.addEventListener("pointerup", () => (last = null));
    pane.addEventListener("pointercancel", () => (last = null));
  });
}

/* ---------- session ---------- */
function clearSession() {
  state.epoch += 1;
  state.request?.abort();
  state.request = null;
  [state.originalUrl, state.annotatedUrl].forEach((url) => url && URL.revokeObjectURL(url));
  state.file = state.originalUrl = state.annotatedUrl = null;
  state.zoom = null;
  ["preview", "originalImg", "annotatedImg"].forEach((id) => $(id).removeAttribute("src"));
  $("preview").hidden = true;
  $("dropText").hidden = false;
  $("downloadBtn").removeAttribute("href");
  $("fileInput").value = "";
  $("fileMeta").textContent = "No image selected";
  $("progress").hidden = true;
  $("results").hidden = true;
  $("faceList").replaceChildren();
  ["distChart", "compareChart"].forEach(destroyChart);
  $("distEmpty").hidden = $("compareEmpty").hidden = false;
  $("compareTable").hidden = true;
  setButtons(false);
  setStatus("");
}

/* ---------- threshold ---------- */
function setThreshold(value) {
  const v = Math.min(95, Math.max(5, Math.round(Number(value) || DEFAULT_THRESHOLD)));
  $("slider").value = $("thresholdInput").value = v;
  document.querySelectorAll("#presets .chip").forEach((c) => c.classList.toggle("active", Number(c.dataset.value) === v));
}

/* ---------- charts ---------- */
function destroyChart(id) {
  charts[id]?.destroy();
  delete charts[id];
  $(id).parentElement.hidden = true;
}

function drawBars(canvasId, emptyId, labels, values, name) {
  destroyChart(canvasId);
  const hasData = values.length > 0 && (canvasId === "compareChart" || values.some((v) => v > 0));
  $(emptyId).hidden = hasData;
  if (!hasData) {
    if (canvasId === "distChart") $(emptyId).textContent = "No faces to chart for this image.";
    return;
  }
  $(canvasId).parentElement.hidden = false;
  const grid = { color: "rgba(255,255,255,.08)" };
  charts[canvasId] = new Chart($(canvasId), {
    type: "bar",
    data: { labels, datasets: [{ label: name, data: values, backgroundColor: "#3987e5", borderRadius: 4, maxBarThickness: 36 }] },
    options: {
      maintainAspectRatio: false,
      animation: false, // charts are often built while their page is hidden
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { color: "#a2a7bd" } },
        y: { beginAtZero: true, grid, ticks: { color: "#a2a7bd", precision: 0 } },
      },
    },
  });
}

/* ---------- server data ---------- */
async function loadStatistics() {
  try {
    const { statistics: s } = await api("/api/history/statistics");
    $("dashImages").textContent = s.total_detections;
    $("dashFaces").textContent = s.total_faces;
    $("dashConf").textContent = pct(s.average_confidence);
    $("dashTime").textContent = secs(s.average_processing_time);
    fillKv($("statsList"), [["Images analysed", s.total_detections], ["Faces detected", s.total_faces],
      ["Average faces per image", s.average_faces_per_image], ["Average confidence", pct(s.average_confidence)],
      ["Average processing time", secs(s.average_processing_time)]]);
    drawBars("histDistChart", "histDistEmpty", s.confidence_distribution.map((d) => d.label),
      s.confidence_distribution.map((d) => d.count), "Faces");
    destroyChart("trendChart");
    $("trendEmpty").hidden = s.recent.length > 0;
    if (s.recent.length) {
      drawBars("trendChart", "trendEmpty", s.recent.map((r) => `#${r.id}`), s.recent.map((r) => r.total_faces), "Faces");
    }
  } catch (error) {
    fillKv($("statsList"), [["Error", error.message]]);
  }
}

async function loadHealth() {
  try {
    await api("/api/health");
    $("health").textContent = "SYSTEM REDY";
  } catch {
    $("health").textContent = "SYSTEM UNAVAILABLE";
  }
}

async function loadHistory() {
  try {
    const data = await api(`/api/history?page=${state.page}`);
    state.pages = Math.max(1, data.pages);
    if (state.page > state.pages) { state.page = state.pages; return loadHistory(); }
    $("historyBody").replaceChildren(...data.items.map(historyRow));
    $("historyEmpty").textContent = "No detections saved yet.";
    $("historyEmpty").hidden = data.items.length > 0;
    $("pageLabel").textContent = `Page ${state.page} of ${state.pages} · ${data.total} total`;
    $("prevPage").disabled = state.page <= 1;
    $("nextPage").disabled = state.page >= state.pages;
    $("deleteAllBtn").disabled = data.total === 0;
  } catch (error) {
    $("historyEmpty").textContent = error.message;
    $("historyEmpty").hidden = false;
  }
}

function historyRow(item) {
  const row = el("tr");
  [item.id, item.image_filename || "—", item.total_faces, pct(item.average_confidence),
    `${Math.round(item.confidence_threshold * 100)}%`, secs(item.processing_time),
    new Date(item.created_at).toLocaleString()].forEach((v, i) => row.append(el("td", v, i === 1 ? "file" : undefined)));
  const view = el("button", "View", "btn small");
  view.onclick = () => showDetail(item.id);
  const remove = el("button", "Delete", "btn small danger");
  remove.onclick = () => confirmDelete(`Delete detection #${item.id}?`, `/api/history/${item.id}`, {});
  const actions = el("td");
  actions.append(view, " ", remove);
  row.append(actions);
  return row;
}

function openDialog(title, content, canConfirm) {
  $("dialogTitle").textContent = title;
  $("dialogBody").replaceChildren(content);
  $("dialogConfirm").hidden = !canConfirm;
  $("dialog").returnValue = "";
  $("dialog").showModal();
  return new Promise((resolve) =>
    $("dialog").addEventListener("close", () => resolve($("dialog").returnValue === "confirm"), { once: true }));
}

async function showDetail(id) {
  try {
    const { detection: d } = await api(`/api/history/${id}`);
    const box = el("div");
    const list = el("dl", undefined, "kv");
    fillKv(list, [["File", d.image_filename], ["Size", `${d.image_width}×${d.image_height}`], ["Faces", d.total_faces],
      ["Average", pct(d.average_confidence)], ["Highest", pct(d.highest_confidence)], ["Lowest", pct(d.lowest_confidence)],
      ["Threshold", `${Math.round(d.confidence_threshold * 100)}%`], ["Processing", secs(d.processing_time)]]);
    const faces = el("ol", undefined, "faces");
    faces.append(...d.faces.map(faceItem));
    box.append(list, el("p", "The image itself was never stored.", "note"), faces);
    openDialog(`Detection #${d.id}`, box, false);
  } catch (error) {
    openDialog("Error", el("p", error.message), false);
  }
}

async function confirmDelete(question, path, payload) {
  if (!(await openDialog(question, el("p", "This cannot be undone."), true))) return;
  try {
    await api(path, { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    loadHistory();
  } catch (error) {
    openDialog("Error", el("p", error.message), false);
  }
}

async function loadModelInfo() {
  try {
    const { model: m } = await api("/api/model-info");
    const k = m.checkpoint_metrics || {};
    fillKv($("modelList"), [["Status", m.loaded ? "Loaded" : "Not loaded"], ["File", m.model_file], ["Device", m.device],
      ["Classes", m.classes?.join(", ")], ["Parameters", m.parameters?.toLocaleString()],
      ["File size", m.file_size_bytes ? formatSize(m.file_size_bytes) : null], ["Input size", m.input_size],
      ["Training epochs", m.training_epochs], ["Precision", pct(k.precision)], ["Recall", pct(k.recall)],
      ["mAP50", pct(k.map50)], ["mAP50-95", pct(k.map50_95)]]);
  } catch (error) {
    fillKv($("modelList"), [["Error", error.message]]);
  }
}

/* ---------- wiring ---------- */
$("fileInput").addEventListener("change", (e) => selectFile(e.target.files[0]));
$("browseBtn").onclick = () => $("fileInput").click();
["dragenter", "dragover"].forEach((t) => $("dropzone").addEventListener(t, (e) => { e.preventDefault(); $("dropzone").classList.add("over"); }));
["dragleave", "drop"].forEach((t) => $("dropzone").addEventListener(t, (e) => { e.preventDefault(); $("dropzone").classList.remove("over"); }));
$("dropzone").addEventListener("drop", (e) => selectFile(e.dataTransfer.files[0]));
// A file dropped outside the box must not make the browser open it.
["dragover", "drop"].forEach((t) => window.addEventListener(t, (e) => e.preventDefault()));
$("clearImageBtn").onclick = clearSession;
$("clearSessionBtn").onclick = () => { clearSession(); setStatus("Session cleared. History is unchanged."); };
$("resetBtn").onclick = () => { clearSession(); setThreshold(DEFAULT_THRESHOLD); setView("split"); };
$("detectBtn").onclick = detect;
$("compareBtn").onclick = compare;
$("slider").oninput = (e) => setThreshold(e.target.value);
$("thresholdInput").onchange = (e) => setThreshold(e.target.value);
document.querySelectorAll("#presets .chip").forEach((c) => (c.onclick = () => setThreshold(c.dataset.value)));
document.querySelectorAll("#viewModes .chip").forEach((c) => (c.onclick = () => setView(c.dataset.view)));
$("zoomIn").onclick = () => zoomBy(1.25);
$("zoomOut").onclick = () => zoomBy(0.8);
$("zoomFit").onclick = () => { state.zoom = null; applyZoom(); };
$("prevPage").onclick = () => { state.page -= 1; loadHistory(); };
$("nextPage").onclick = () => { state.page += 1; loadHistory(); };
$("deleteAllBtn").onclick = () => confirmDelete("Delete ALL detection history?", "/api/history", { confirm: true });
window.addEventListener("resize", applyZoom);
window.addEventListener("hashchange", route);
window.addEventListener("pagehide", clearSession);

setupPanning();
setThreshold(DEFAULT_THRESHOLD);
loadHealth();
route();
