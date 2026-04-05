"use strict";

// ── DOM references ──
const dropZone = document.getElementById("drop-zone");
const fileInput = document.getElementById("file-input");
const uploadSection = document.getElementById("upload-section");
const processingSection = document.getElementById("processing-section");
const errorBanner = document.getElementById("error-banner");
const resultSection = document.getElementById("result-section");
const imgBefore = document.getElementById("img-before");
const imgAfter = document.getElementById("img-after");
const imgSize = document.getElementById("img-size");
const downloadBtn = document.getElementById("download-btn");
const resetBtn = document.getElementById("reset-btn");
const beforePanel = document.getElementById("before-panel");
const divider = document.getElementById("divider");
const comparison = document.getElementById("comparison");

// ── State ──
let correctedDataUrl = null;
let isDragging = false;

// ── Show / hide helpers ──
function showSection(id) {
  ["upload-section", "processing-section", "result-section"].forEach((s) => {
    document.getElementById(s).classList.toggle("hidden", s !== id);
  });
}

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.remove("hidden");
  setTimeout(() => errorBanner.classList.add("hidden"), 6000);
}

// ── File handling ──
function handleFile(file) {
  errorBanner.classList.add("hidden");

  const allowedTypes = ["image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"];
  if (!allowedTypes.includes(file.type)) {
    showError("지원하지 않는 파일 형식입니다. JPG, PNG, WEBP, BMP, TIFF 파일을 업로드해 주세요.");
    return;
  }
  if (file.size > 16 * 1024 * 1024) {
    showError("파일 크기가 16MB를 초과합니다.");
    return;
  }

  uploadImage(file);
}

async function uploadImage(file) {
  showSection("processing-section");

  const formData = new FormData();
  formData.append("image", file);

  try {
    const response = await fetch("/api/correct", {
      method: "POST",
      body: formData,
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || "서버 오류가 발생했습니다.");
    }

    correctedDataUrl = data.corrected;
    renderResult(data);
  } catch (err) {
    showSection("upload-section");
    showError(err.message || "처리 중 오류가 발생했습니다. 다시 시도해 주세요.");
  }
}

function renderResult(data) {
  imgBefore.onload = () => {
    // After image needs identical natural size treatment
    imgAfter.onload = () => {
      resetSlider();
      showSection("result-section");
      imgAfter.onload = null;
    };
    imgAfter.src = data.corrected;
    imgBefore.onload = null;
  };
  imgBefore.src = data.original;

  imgSize.textContent = `해상도: ${data.size.width} × ${data.size.height} px`;
}

// ── Slider comparison ──
function setSliderPosition(percent) {
  const clamped = Math.max(2, Math.min(98, percent));
  beforePanel.style.width = clamped + "%";
  divider.style.left = clamped + "%";
}

function resetSlider() {
  setSliderPosition(50);
}

function getPercentFromEvent(e) {
  const rect = comparison.getBoundingClientRect();
  const clientX = e.touches ? e.touches[0].clientX : e.clientX;
  return ((clientX - rect.left) / rect.width) * 100;
}

comparison.addEventListener("mousedown", (e) => {
  isDragging = true;
  setSliderPosition(getPercentFromEvent(e));
  e.preventDefault();
});
document.addEventListener("mousemove", (e) => {
  if (!isDragging) return;
  setSliderPosition(getPercentFromEvent(e));
});
document.addEventListener("mouseup", () => { isDragging = false; });

comparison.addEventListener("touchstart", (e) => {
  isDragging = true;
  setSliderPosition(getPercentFromEvent(e));
}, { passive: true });
document.addEventListener("touchmove", (e) => {
  if (!isDragging) return;
  setSliderPosition(getPercentFromEvent(e));
}, { passive: true });
document.addEventListener("touchend", () => { isDragging = false; });

// ── Download ──
downloadBtn.addEventListener("click", () => {
  if (!correctedDataUrl) return;
  const a = document.createElement("a");
  a.href = correctedDataUrl;
  a.download = "corrected.jpg";
  a.click();
});

// ── Reset ──
resetBtn.addEventListener("click", () => {
  correctedDataUrl = null;
  fileInput.value = "";
  imgBefore.src = "";
  imgAfter.src = "";
  showSection("upload-section");
});

// ── Drag & Drop ──
dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropZone.classList.add("drag-over");
});
dropZone.addEventListener("dragleave", () => {
  dropZone.classList.remove("drag-over");
});
dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("drag-over");
  const files = e.dataTransfer.files;
  if (files.length > 0) handleFile(files[0]);
});

// Click on drop zone (excluding the label/button)
dropZone.addEventListener("click", (e) => {
  if (e.target.closest("label")) return;
  fileInput.click();
});
dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});

// File input change
fileInput.addEventListener("change", () => {
  if (fileInput.files.length > 0) handleFile(fileInput.files[0]);
});
