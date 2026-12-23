import { APP_CONFIG, getDefaultBackendUrl } from "./config.js";

const TWITTER_HOSTS = new Set([
  "twitter.com",
  "www.twitter.com",
  "mobile.twitter.com",
  "m.twitter.com",
  "x.com",
  "www.x.com",
  "mobile.x.com",
  "fxtwitter.com",
  "vxtwitter.com",
  "fixupx.com",
]);

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "music.youtube.com",
  "youtu.be",
  "www.youtu.be",
]);

const INSTAGRAM_HOSTS = new Set([
  "instagram.com",
  "www.instagram.com",
  "m.instagram.com",
  "instagr.am",
]);

// State
const state = {
  backendUrl: loadBackendUrl(),
  format: "mp3",
  quality: "720p",
  inspected: null,
  lastInspectedUrl: "",
  isConverting: false,
  pollTimer: null,
};

// DOM Elements
const els = {
  urlInput: document.getElementById("urlInput"),
  pasteBtn: document.getElementById("pasteBtn"),
  clearBtn: document.getElementById("clearBtn"),
  platformBadge: document.getElementById("platformBadge"),
  autoSwitchHint: document.getElementById("autoSwitchHint"),
  btnMp3: document.getElementById("btnMp3"),
  btnMp4: document.getElementById("btnMp4"),
  mp4QualityBox: document.getElementById("mp4QualityBox"),
  qualitySelect: document.getElementById("qualitySelect"),
  errorBanner: document.getElementById("errorBanner"),
  inspectLoader: document.getElementById("inspectLoader"),
  previewCard: document.getElementById("previewCard"),
  previewThumb: document.getElementById("previewThumb"),
  previewDuration: document.getElementById("previewDuration"),
  previewTitle: document.getElementById("previewTitle"),
  previewAuthor: document.getElementById("previewAuthor"),
  previewFileInfo: document.getElementById("previewFileInfo"),
  progressBox: document.getElementById("progressBox"),
  progressLabel: document.getElementById("progressLabel"),
  progressPercent: document.getElementById("progressPercent"),
  progressBar: document.getElementById("progressBar"),
  inspectBtn: document.getElementById("inspectBtn"),
  convertBtn: document.getElementById("convertBtn"),
  downloadReadyBox: document.getElementById("downloadReadyBox"),
  readyFilename: document.getElementById("readyFilename"),
  readySize: document.getElementById("readySize"),
  downloadLink: document.getElementById("downloadLink"),
  serverDot: document.getElementById("serverDot"),
  coldStartNotice: document.getElementById("coldStartNotice"),
  coldStartText: document.getElementById("coldStartText"),
  dismissNoticeBtn: document.getElementById("dismissNoticeBtn"),
  settingsBtn: document.getElementById("settingsBtn"),
  settingsModal: document.getElementById("settingsModal"),
  closeSettingsBtn: document.getElementById("closeSettingsBtn"),
  backendUrlInput: document.getElementById("backendUrlInput"),
  backendTestResult: document.getElementById("backendTestResult"),
  resetBackendBtn: document.getElementById("resetBackendBtn"),
  testBackendBtn: document.getElementById("testBackendBtn"),
  saveBackendBtn: document.getElementById("saveBackendBtn"),
};

function loadBackendUrl() {
  const saved = localStorage.getItem(APP_CONFIG.STORAGE_KEY_BACKEND_URL);
  return (saved || getDefaultBackendUrl()).replace(/\/+$/, "");
}

function detectMediaFromInput(rawUrl) {
  const trimmed = (rawUrl || "").trim();
  if (!trimmed) return { platform: null, autoMp4Reason: "" };
  try {
    const normalized = /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
    const parsed = new URL(normalized);
    const host = parsed.hostname.toLowerCase();
    const path = parsed.pathname.toLowerCase();
    if (TWITTER_HOSTS.has(host)) {
      return { platform: "twitter", autoMp4Reason: "Lien Twitter/X détecté → bascule auto sur MP4" };
    }
    if (YOUTUBE_HOSTS.has(host)) {
      return { platform: "youtube", autoMp4Reason: "" };
    }
    if (INSTAGRAM_HOSTS.has(host)) {
      const isReel = path.includes("/reel/") || path.includes("/reels/");
      return {
        platform: "instagram",
        autoMp4Reason: isReel ? "Reel Instagram détecté → bascule auto sur MP4" : "",
      };
    }
    return { platform: null, autoMp4Reason: "" };
  } catch {
    return { platform: null, autoMp4Reason: "" };
  }
}

function setFormat(fmt, { autoSwitched = false, autoReason = "" } = {}) {
  state.format = fmt;
  const isMp3 = fmt === "mp3";

  els.btnMp3.classList.toggle("active", isMp3);
  els.btnMp3.setAttribute("aria-checked", String(isMp3));
  els.btnMp4.classList.toggle("active", !isMp3);
  els.btnMp4.setAttribute("aria-checked", String(!isMp3));

  els.mp4QualityBox.classList.toggle("hidden", isMp3);
  if (autoSwitched && autoReason) {
    els.autoSwitchHint.textContent = autoReason;
  }
  els.autoSwitchHint.classList.toggle("hidden", !autoSwitched);

  updateConvertButtonLabel();
  updatePreviewFileInfo();
}

function updateConvertButtonLabel() {
  if (state.isConverting) {
    els.convertBtn.textContent = "Conversion en cours...";
    return;
  }
  if (state.format === "mp3") {
    els.convertBtn.textContent = "Convertir en MP3";
  } else {
    els.convertBtn.textContent = `Convertir en MP4 (${state.quality})`;
  }
}

function showError(message) {
  if (!message) {
    els.errorBanner.classList.add("hidden");
    els.errorBanner.textContent = "";
    return;
  }
  els.errorBanner.textContent = message;
  els.errorBanner.classList.remove("hidden");
}

function formatDuration(seconds) {
  if (!seconds || !Number.isFinite(seconds)) return "";
  const total = Math.round(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }
  return `${m}:${String(s).padStart(2, "0")}`;
}

function formatMb(mb) {
  if (mb == null || !Number.isFinite(mb)) return "taille inconnue";
  return `~${mb.toFixed(1).replace(".", ",")} Mo`;
}

function formatBytes(bytes) {
  if (!bytes || !Number.isFinite(bytes)) return "";
  const mb = bytes / (1024 * 1024);
  return `${mb.toFixed(2).replace(".", ",")} Mo`;
}

function updatePlatformBadge(platform) {
  els.platformBadge.className = "badge";
  if (!platform) {
    els.platformBadge.classList.add("hidden");
    return;
  }
  const labels = {
    youtube: "YouTube",
    instagram: "Instagram",
    twitter: "Twitter / X",
  };
  els.platformBadge.textContent = labels[platform];
  els.platformBadge.classList.add(`badge-${platform}`);
}

function updateQualityDropdown(qualities, defaultQuality = "720p") {
  els.qualitySelect.innerHTML = "";
  const list = qualities || [
    { quality: "360p", available: true, estimated_mb: null },
    { quality: "720p", available: true, estimated_mb: null },
    { quality: "1080p", available: true, estimated_mb: null },
  ];

  for (const item of list) {
    const opt = document.createElement("option");
    opt.value = item.quality;
    const defaultTag = item.quality === "720p" ? " (par défaut)" : "";
    if (!item.available) {
      opt.disabled = true;
      opt.textContent = `${item.quality} — Indisponible`;
    } else if (item.estimated_mb != null) {
      opt.textContent = `${item.quality}${defaultTag} — ${formatMb(item.estimated_mb)}`;
    } else {
      opt.textContent = `${item.quality}${defaultTag}`;
    }
    els.qualitySelect.appendChild(opt);
  }

  // Select 720p by default (neutral position), or backend fallback if 720p is unavailable
  const preferred = list.find((q) => q.quality === defaultQuality && q.available)
    || list.find((q) => q.available);
  if (preferred) {
    state.quality = preferred.quality;
    els.qualitySelect.value = preferred.quality;
  }
  updateConvertButtonLabel();
}

function updatePreviewFileInfo() {
  if (!state.inspected) return;
  if (state.format === "mp3") {
    const sizeText = state.inspected.mp3_estimated_mb
      ? ` · ${formatMb(state.inspected.mp3_estimated_mb)}`
      : "";
    els.previewFileInfo.textContent = `Fichier : ${state.inspected.mp3_filename}${sizeText}`;
  } else {
    const q = state.inspected.mp4_qualities.find((x) => x.quality === state.quality);
    const sizeText = q && q.estimated_mb ? ` (${formatMb(q.estimated_mb)})` : "";
    els.previewFileInfo.textContent = `Vidéo MP4 ${state.quality}${sizeText} · H.264 / AAC`;
  }
}

function renderPreview(data) {
  state.inspected = data;
  els.previewTitle.textContent = data.title;
  els.previewAuthor.textContent = data.author;

  if (data.thumbnail_url) {
    els.previewThumb.src = data.thumbnail_url;
  } else {
    els.previewThumb.src = "./icons/icon.svg";
  }

  const dur = formatDuration(data.duration);
  if (dur) {
    els.previewDuration.textContent = dur;
    els.previewDuration.classList.remove("hidden");
  } else {
    els.previewDuration.classList.add("hidden");
  }

  updatePlatformBadge(data.platform);
  updateQualityDropdown(data.mp4_qualities, data.default_mp4_quality || "720p");
  updatePreviewFileInfo();
  els.previewCard.classList.remove("hidden");
}

async function apiFetch(path, options = {}) {
  const url = `${state.backendUrl}${path}`;
  try {
    const res = await fetch(url, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || `Erreur serveur (${res.status}).`);
    }
    return data;
  } catch (err) {
    if (err instanceof TypeError) {
      throw new Error(
        `Serveur hors ligne ou inaccessible (${state.backendUrl}). Vérifiez l'URL dans les paramètres.`
      );
    }
    throw err;
  }
}

async function checkServerHealth(customUrl = null) {
  const target = (customUrl || state.backendUrl).replace(/\/+$/, "");
  try {
    const res = await fetch(`${target}/api/health`, { method: "GET" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (!customUrl) {
      els.serverDot.className = "status-dot status-online";
      if (els.coldStartNotice) {
        els.coldStartNotice.classList.add("notice-ready");
        els.coldStartText.innerHTML =
          "<strong>Serveur réveillé et prêt !</strong> (Astuce : en début de session, le serveur gratuit met parfois 30 à 50 s à démarrer — merci de soutenir un petit dev aux maigres moyens.)";
      }
    }
    return { ok: true, data };
  } catch (err) {
    if (!customUrl) {
      els.serverDot.className = "status-dot status-offline";
    }
    return { ok: false, error: err.message };
  }
}

async function inspectCurrentUrl() {
  const rawUrl = els.urlInput.value.trim();
  if (!rawUrl) {
    showError("Veuillez coller un lien YouTube, Instagram ou Twitter / X.");
    return false;
  }

  showError("");
  els.downloadReadyBox.classList.add("hidden");
  els.inspectLoader.classList.remove("hidden");
  els.inspectBtn.disabled = true;

  try {
    const data = await apiFetch("/api/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: rawUrl }),
    });
    state.lastInspectedUrl = rawUrl;
    if (data.recommended_format === "mp4" && state.format !== "mp4") {
      const reason =
        data.platform === "twitter"
          ? "Lien Twitter/X détecté → bascule auto sur MP4"
          : "Reel Instagram détecté → bascule auto sur MP4";
      setFormat("mp4", { autoSwitched: true, autoReason: reason });
    }
    renderPreview(data);
    return true;
  } catch (err) {
    els.previewCard.classList.add("hidden");
    state.inspected = null;
    showError(err.message);
    return false;
  } finally {
    els.inspectLoader.classList.add("hidden");
    els.inspectBtn.disabled = false;
  }
}

function stopPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

function setProgress(percent, label) {
  els.progressBox.classList.remove("hidden");
  els.progressPercent.textContent = `${percent}%`;
  els.progressLabel.textContent = label;
  els.progressBar.style.width = `${percent}%`;
}

async function startConversion() {
  const rawUrl = els.urlInput.value.trim();
  if (!rawUrl) {
    showError("Veuillez coller un lien avant de lancer la conversion.");
    return;
  }

  showError("");
  els.downloadReadyBox.classList.add("hidden");
  state.isConverting = true;
  els.convertBtn.disabled = true;
  els.inspectBtn.disabled = true;
  updateConvertButtonLabel();
  setProgress(3, "Initialisation de la conversion...");

  try {
    const started = await apiFetch("/api/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: rawUrl,
        format: state.format,
        quality: state.quality,
      }),
    });

    const jobId = started.job_id;
    stopPolling();

    state.pollTimer = setInterval(async () => {
      try {
        const status = await apiFetch(`/api/jobs/${jobId}`);
        setProgress(status.progress || 0, status.message || "Traitement...");

        if (status.status === "ready") {
          stopPolling();
          state.isConverting = false;
          els.convertBtn.disabled = false;
          els.inspectBtn.disabled = false;
          updateConvertButtonLabel();

          const dlUrl = `${state.backendUrl}${status.download_url}`;
          els.readyFilename.textContent = status.filename || "fichier";
          els.readySize.textContent = formatBytes(status.file_size_bytes);
          els.downloadLink.href = dlUrl;
          els.downloadLink.setAttribute("download", status.filename || "");
          els.downloadReadyBox.classList.remove("hidden");

          // Trigger automatic download
          const a = document.createElement("a");
          a.href = dlUrl;
          a.download = status.filename || "";
          document.body.appendChild(a);
          a.click();
          a.remove();
        } else if (status.status === "error") {
          stopPolling();
          state.isConverting = false;
          els.convertBtn.disabled = false;
          els.inspectBtn.disabled = false;
          updateConvertButtonLabel();
          els.progressBox.classList.add("hidden");
          showError(status.error || "Erreur pendant la conversion.");
        }
      } catch (pollErr) {
        stopPolling();
        state.isConverting = false;
        els.convertBtn.disabled = false;
        els.inspectBtn.disabled = false;
        updateConvertButtonLabel();
        els.progressBox.classList.add("hidden");
        showError(pollErr.message);
      }
    }, 900);
  } catch (err) {
    state.isConverting = false;
    els.convertBtn.disabled = false;
    els.inspectBtn.disabled = false;
    updateConvertButtonLabel();
    els.progressBox.classList.add("hidden");
    showError(err.message);
  }
}

// Handle URL typing & paste with automatic Twitter/X & Instagram Reels -> MP4 switching
let inspectDebounce = null;
function handleUrlChanged() {
  const val = els.urlInput.value.trim();
  els.clearBtn.classList.toggle("hidden", !val);
  showError("");

  const { platform, autoMp4Reason } = detectMediaFromInput(val);
  updatePlatformBadge(platform);

  if (autoMp4Reason) {
    setFormat("mp4", { autoSwitched: true, autoReason: autoMp4Reason });
  } else {
    els.autoSwitchHint.classList.add("hidden");
  }

  clearTimeout(inspectDebounce);
  if (platform && val !== state.lastInspectedUrl) {
    inspectDebounce = setTimeout(() => {
      inspectCurrentUrl();
    }, 450);
  }
}

// Event bindings
els.urlInput.addEventListener("input", handleUrlChanged);
els.urlInput.addEventListener("paste", () => {
  setTimeout(handleUrlChanged, 0);
});

els.pasteBtn.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      els.urlInput.value = text.trim();
      handleUrlChanged();
    }
  } catch {
    showError("Accès au presse-papiers refusé par le navigateur. Collez manuellement dans le champ.");
  }
});

els.clearBtn.addEventListener("click", () => {
  els.urlInput.value = "";
  state.inspected = null;
  state.lastInspectedUrl = "";
  els.clearBtn.classList.add("hidden");
  els.previewCard.classList.add("hidden");
  els.downloadReadyBox.classList.add("hidden");
  els.progressBox.classList.add("hidden");
  els.autoSwitchHint.classList.add("hidden");
  updatePlatformBadge(null);
  showError("");
  els.urlInput.focus();
});

els.btnMp3.addEventListener("click", () => setFormat("mp3"));
els.btnMp4.addEventListener("click", () => setFormat("mp4"));

els.qualitySelect.addEventListener("change", () => {
  state.quality = els.qualitySelect.value;
  updateConvertButtonLabel();
  updatePreviewFileInfo();
});

els.inspectBtn.addEventListener("click", inspectCurrentUrl);
els.convertBtn.addEventListener("click", startConversion);
if (els.dismissNoticeBtn) {
  els.dismissNoticeBtn.addEventListener("click", () => {
    els.coldStartNotice.classList.add("hidden");
  });
}

// Settings Modal
function openSettings() {
  els.backendUrlInput.value = state.backendUrl;
  els.backendTestResult.textContent = "";
  els.backendTestResult.className = "test-result";
  els.settingsModal.classList.remove("hidden");
}

function closeSettings() {
  els.settingsModal.classList.add("hidden");
}

els.settingsBtn.addEventListener("click", openSettings);
els.closeSettingsBtn.addEventListener("click", closeSettings);
els.settingsModal.addEventListener("click", (e) => {
  if (e.target === els.settingsModal) closeSettings();
});

els.resetBackendBtn.addEventListener("click", () => {
  els.backendUrlInput.value = getDefaultBackendUrl();
});

els.testBackendBtn.addEventListener("click", async () => {
  const candidate = els.backendUrlInput.value.trim().replace(/\/+$/, "");
  if (!candidate) return;
  els.backendTestResult.textContent = "Test de connexion...";
  els.backendTestResult.className = "test-result";
  const res = await checkServerHealth(candidate);
  if (res.ok) {
    els.backendTestResult.textContent = `Connecté (yt-dlp ${res.data.yt_dlp_version || "OK"})`;
    els.backendTestResult.className = "test-result ok";
  } else {
    els.backendTestResult.textContent = "Impossible de joindre le serveur à cette adresse.";
    els.backendTestResult.className = "test-result err";
  }
});

els.saveBackendBtn.addEventListener("click", () => {
  const candidate = els.backendUrlInput.value.trim().replace(/\/+$/, "");
  if (!candidate) return;
  state.backendUrl = candidate;
  localStorage.setItem(APP_CONFIG.STORAGE_KEY_BACKEND_URL, candidate);
  closeSettings();
  checkServerHealth();
});

// Init
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  });
}

checkServerHealth();
