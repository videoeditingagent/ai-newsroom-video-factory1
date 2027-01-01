const LOCAL_API = "http://127.0.0.1:8000/api";
const IS_LOCAL_HOST = ["localhost", "127.0.0.1"].includes(window.location.hostname);
const API = window.NEWSROOM_API || (IS_LOCAL_HOST ? LOCAL_API : "/api");
const list = document.querySelector("#project-list");
const dialog = document.querySelector("#project-dialog");
const form = document.querySelector("#project-form");
const errorBox = document.querySelector("#form-error");
const detailDialog = document.querySelector("#detail-dialog");
let activeProjectId = null;
let timelineClips = [];
let subtitleCues = [];
let previewIndex = 0;
let previewPlaying = false;
let previewTimer = null;
let previewStartedAt = 0;
let subtitleRefreshTimer = null;
let dashboardProjects = [];

async function request(path, options) {
  const response = await fetch(API + path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}
function openDialog() {
  errorBox.textContent = "";
  form.reset();
  dialog.showModal();
}
function renderProjects(projects) {
  dashboardProjects = projects;
  document.querySelector("#project-count").textContent = projects.length;
  document.querySelector("#progress-count").textContent = projects.filter(p => p.status === "draft").length;
  document.querySelector("#review-count").textContent = projects.filter(p => p.status === "approved").length;
  document.querySelector("#rendered-count").textContent = projects.filter(p => p.status === "rendered").length;
  document.querySelector("#media-count").textContent = projects.reduce((sum, p) => sum + (p.assets || []).length, 0);
  const query = (document.querySelector("#project-search")?.value || "").trim().toLocaleLowerCase();
  const filter = document.querySelector("#project-filter")?.value || "all";
  const visible = projects.filter(p => (filter === "all" || p.status === filter) && (!query || (p.title + " " + (p.reporter || "")).toLocaleLowerCase().includes(query)));
  if (!visible.length) {
    list.innerHTML = '<div class="empty"><div class="empty-icon">▧</div><h3>No stories yet</h3><p>Create your first newsroom project to organize its script and media assets.</p><button class="primary" id="empty-create">Create first project</button></div>';
    document.querySelector("#empty-create").addEventListener("click", openDialog);
    return;
  }
  list.replaceChildren(...visible.map(project => {
    const card = document.createElement("article");
    card.className = "project-card";
    const info = document.createElement("div");
    const title = document.createElement("h3");
    title.textContent = project.title;
    const meta = document.createElement("p");
    meta.textContent = [project.reporter || "রিপোর্টার নির্ধারিত নয়", (project.assets || []).length + " মিডিয়া", (project.renders || []).length + " ভিডিও"].join(" · ");
    info.append(title, meta);
    const status = document.createElement("span");
    status.className = "status-chip status-" + (project.status || "draft");
    status.textContent = ({draft:"Draft · প্রস্তুত হচ্ছে",approved:"Approved · রেন্ডারের অপেক্ষায়",rendered:"Rendered · ভিডিও তৈরি"}[project.status] || project.status || "draft");
    const open = document.createElement("button");
    open.className = "secondary";
    open.textContent = "প্রজেক্ট খুলুন";
    open.addEventListener("click", () => openProject(project.id));
    card.append(info, open, status);
    return card;
  }));
}
async function loadProjects() {
  try { renderProjects(await request("/projects")); }
  catch (error) {
    list.innerHTML = '<div class="empty"><h3>API connection unavailable</h3><p>Cloud backend is not connected yet. The dashboard interface is online, but project storage and video rendering are not active here.</p></div>';
    document.querySelector("#project-count").textContent = "—";
    document.querySelector("#progress-count").textContent = "—";
  }
}
function stopPreview() {
  previewPlaying = false;
  if (previewTimer) clearTimeout(previewTimer);
  previewTimer = null;
  if (subtitleRefreshTimer) clearInterval(subtitleRefreshTimer);
  subtitleRefreshTimer = null;
  const video = document.querySelector("#preview-video");
  video.pause();
  document.querySelector("#preview-play").textContent = "▶ Play preview";
}
function previewAssetUrl(asset) {
  return API + "/projects/" + encodeURIComponent(activeProjectId) + "/assets/" + encodeURIComponent(asset);
}
function showFinalRender(file) {
  const panel = document.querySelector("#final-review-panel");
  const player = document.querySelector("#final-review-video");
  const download = document.querySelector("#final-review-download");
  const meta = document.querySelector("#final-review-meta");
  if (!file) {
    player.pause();
    player.removeAttribute("src");
    player.load();
    panel.hidden = true;
    return;
  }
  const base = "/projects/" + encodeURIComponent(activeProjectId) + "/renders/" + encodeURIComponent(file);
  player.src = API + base + "/preview";
  download.href = API + base;
  meta.textContent = file;
  panel.hidden = false;
  player.load();
}
function updatePreviewSubtitle() {
  const subtitle = document.querySelector("#preview-subtitle");
  if (!timelineClips.length) { subtitle.hidden = true; return; }
  const prior = timelineClips.slice(0, previewIndex).reduce((sum, item) => sum + item.duration, 0);
  const video = document.querySelector("#preview-video");
  const elapsedInClip = previewPlaying
    ? (!video.hidden && Number.isFinite(video.currentTime) ? video.currentTime : Math.max(0, (Date.now() - previewStartedAt) / 1000))
    : 0;
  const elapsed = prior + elapsedInClip;
  const cue = subtitleCues.find(item => elapsed >= item.start && elapsed < item.end);
  subtitle.textContent = cue ? cue.text : "";
  subtitle.hidden = !cue;
  const counter = document.querySelector("#preview-counter");
  const total = timelineClips.reduce((sum, item) => sum + item.duration, 0);
  counter.textContent = (previewIndex + 1) + " / " + timelineClips.length + " · " +
    Math.min(total, elapsed).toFixed(1) + " / " + total.toFixed(1) + " sec";
}
function showPreviewClip() {
  const image = document.querySelector("#preview-image");
  const video = document.querySelector("#preview-video");
  const placeholder = document.querySelector("#preview-placeholder");
  const lower = document.querySelector("#preview-lower-third");
  const logoPreview = document.querySelector("#preview-logo");
  const breaking = document.querySelector("#preview-breaking");
  const ticker = document.querySelector("#preview-ticker");
  const subtitle = document.querySelector("#preview-subtitle");
  image.hidden = true; video.hidden = true; placeholder.hidden = true;
  if (!timelineClips.length) {
    stopPreview(); placeholder.hidden = false; placeholder.textContent = "Add a clip to see your video preview";
    document.querySelector("#preview-counter").textContent = "No clips";
    lower.hidden = true; ticker.hidden = true; subtitle.hidden = true; breaking.hidden = true; return;
  }
  previewIndex = Math.max(0, Math.min(previewIndex, timelineClips.length - 1));
  const clip = timelineClips[previewIndex];
  const ext = (clip.asset.split(".").pop() || "").toLowerCase();
  const url = previewAssetUrl(clip.asset);
  video.pause();
  if (["mp4","mov"].includes(ext)) {
    video.src = url; video.hidden = false; video.currentTime = 0;
    video.controls = !previewPlaying;
  } else {
    image.src = url; image.hidden = false;
  }
  document.querySelector("#preview-counter").textContent = (previewIndex + 1) + " / " + timelineClips.length + " · " + clip.duration + " sec";
  const title = document.querySelector("#graphic-title").value.trim();
  const detail = document.querySelector("#graphic-detail").value.trim();
  const reporter = document.querySelector("#graphic-reporter").value.trim();
  document.querySelector("#preview-title").textContent = title;
  document.querySelector("#preview-detail").textContent = detail;
  document.querySelector("#preview-reporter").textContent = reporter;
  const selectedPhoto = document.querySelector("#graphic-reporter-photo").value;
  const photoPreview = document.querySelector("#preview-reporter-photo");
  if (selectedPhoto && activeProjectId) {
    photoPreview.src = API + "/projects/" + encodeURIComponent(activeProjectId) + "/assets/" + encodeURIComponent(selectedPhoto);
    photoPreview.hidden = false;
  } else { photoPreview.hidden = true; photoPreview.removeAttribute("src"); }
  const selectedLogo = document.querySelector("#graphic-logo").value;
  if (selectedLogo && activeProjectId) {
    logoPreview.src = API + "/projects/" + encodeURIComponent(activeProjectId) + "/assets/" + encodeURIComponent(selectedLogo);
    logoPreview.hidden = false;
  } else { logoPreview.hidden = true; logoPreview.removeAttribute("src"); }
  const reporterRole = document.querySelector("#graphic-reporter-role").value.trim();
  document.querySelector("#preview-reporter-role").textContent = reporterRole;
  lower.hidden = !(title || detail || reporter || reporterRole);
  lower.style.setProperty("--channel-accent", document.querySelector("#graphic-accent").value || "#b91c1c");
  lower.dataset.layout = document.querySelector("#graphic-layout").value || "standard";
  const breakingEnabled = document.querySelector("#breaking-enabled").checked;
  const breakingText = document.querySelector("#breaking-text").value.trim();
  document.querySelector("#preview-breaking-text").textContent = breakingText;
  breaking.hidden = !(breakingEnabled && breakingText);
  const tickerText = document.querySelector("#ticker-text").value.trim();
  ticker.textContent = tickerText; ticker.hidden = !tickerText;
  updatePreviewSubtitle();
  if (previewPlaying) startCurrentPreviewClip();
}
function startCurrentPreviewClip() {
  if (!previewPlaying || !timelineClips.length) return;
  const clip = timelineClips[previewIndex];
  const video = document.querySelector("#preview-video");
  const isVideo = !video.hidden;
  previewStartedAt = Date.now() - (isVideo ? (video.currentTime || 0) * 1000 : 0);
  if (!subtitleRefreshTimer) subtitleRefreshTimer = setInterval(updatePreviewSubtitle, 120);
  if (isVideo) {
    video.controls = false;
    const remaining = Math.max(0.1, clip.duration - (video.currentTime || 0));
    previewTimer = setTimeout(nextPreviewClip, remaining * 1000);
    video.play().catch(() => { stopPreview(); document.querySelector("#timeline-status").textContent = "ভিডিও প্রিভিউ চালাতে ব্রাউজারের Play অনুমতি দিন।"; });
  } else {
    previewTimer = setTimeout(nextPreviewClip, clip.duration * 1000);
  }
}
function nextPreviewClip() {
  if (previewTimer) clearTimeout(previewTimer);
  if (previewIndex + 1 >= timelineClips.length) { stopPreview(); return; }
  previewIndex += 1; showPreviewClip();
}
function drawSubtitles() {
  const container = document.querySelector("#subtitle-list");
  if (!subtitleCues.length) {
    container.innerHTML = '<li class="timeline-empty">No subtitles added.</li>';
    return;
  }
  container.replaceChildren(...subtitleCues.map((cue, index) => {
    const item = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = cue.start + "–" + cue.end + " sec · " + cue.text;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "clip-remove";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => { subtitleCues.splice(index, 1); drawSubtitles(); showPreviewClip(); });
    item.append(label, remove);
    return item;
  }));
}
function drawTimeline() {
  const container = document.querySelector("#timeline-clips");
  if (!timelineClips.length) {
    container.innerHTML = '<li class="timeline-empty">No clips added yet.</li>';
    return;
  }
  container.replaceChildren(...timelineClips.map((clip, index) => {
    const item = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = (index + 1) + ". " + clip.name + " — " + clip.duration + " sec";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "clip-remove";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => { stopPreview(); timelineClips.splice(index, 1); previewIndex = Math.min(previewIndex, timelineClips.length - 1); drawTimeline(); showPreviewClip(); });
    item.append(label, remove);
    return item;
  }));
}
async function openProject(id) {
  try {
    const project = await request("/projects/" + encodeURIComponent(id));
    activeProjectId = id;
    const previousRenders = project.renders || [];
    showFinalRender(previousRenders.length ? previousRenders[previousRenders.length - 1].file : null);
    document.querySelector("#detail-title").textContent = project.title;
    document.querySelector("#detail-meta").textContent = (project.reporter || "Reporter not assigned") + " · " + (project.status || "draft");
    document.querySelector("#detail-script").value = project.script || "";
    const assets = project.assets || [];
    document.querySelector("#asset-count").textContent = assets.length + " media file(s)";
    const assetList = document.querySelector("#asset-list");
    assetList.replaceChildren(...assets.map(asset => {
      const item = document.createElement("li");
      item.className = "asset-preview-item";
      const label = document.createElement("span");
      label.textContent = asset.name + " (" + asset.type + ")";
      item.append(label);
      const url = API + "/projects/" + encodeURIComponent(id) + "/assets/" + encodeURIComponent(asset.stored_as);
      if (["jpg","jpeg","png","webp"].includes(asset.type)) {
        const preview = document.createElement("img");
        preview.src = url; preview.alt = asset.name; preview.loading = "lazy";
        item.append(preview);
      } else if (["mp4","mov"].includes(asset.type)) {
        const preview = document.createElement("video");
        preview.src = url; preview.controls = true; preview.preload = "metadata";
        item.append(preview);
      } else {
        const preview = document.createElement("audio");
        preview.src = url; preview.controls = true; preview.preload = "none";
        item.append(preview);
      }
      return item;
    }));
    const videoAssets = assets.filter(asset => ["jpg","jpeg","png","webp","mp4","mov"].includes(asset.type));
    const audioAssets = assets.filter(asset => ["mp3","wav","m4a","aac"].includes(asset.type));
    const logoSelector = document.querySelector("#graphic-logo");
    logoSelector.replaceChildren();
    const noLogo = document.createElement("option");
    noLogo.value = ""; noLogo.textContent = "No logo";
    logoSelector.append(noLogo);
    assets.filter(asset => ["jpg","jpeg","png","webp"].includes(asset.type)).forEach(asset => {
      const option = document.createElement("option");
      option.value = asset.stored_as; option.textContent = asset.name;
      logoSelector.append(option);
    });
    const photoSelector = document.querySelector("#graphic-reporter-photo");
    photoSelector.replaceChildren();
    const noPhoto = document.createElement("option");
    noPhoto.value = ""; noPhoto.textContent = "No reporter photo";
    photoSelector.append(noPhoto);
    assets.filter(asset => ["jpg","jpeg","png","webp"].includes(asset.type)).forEach(asset => {
      const option = document.createElement("option");
      option.value = asset.stored_as; option.textContent = asset.name;
      photoSelector.append(option);
    });
    const audioSelector = document.querySelector("#timeline-audio");
    audioSelector.replaceChildren();
    const noAudio = document.createElement("option");
    noAudio.value = ""; noAudio.textContent = "No audio track";
    audioSelector.append(noAudio);
    audioAssets.forEach(asset => {
      const option = document.createElement("option");
      option.value = asset.stored_as; option.textContent = asset.name;
      audioSelector.append(option);
    });
    const selector = document.querySelector("#timeline-asset");
    selector.replaceChildren();
    if (!videoAssets.length) {
      const option = document.createElement("option");
      option.value = ""; option.textContent = "Upload an image or video first";
      selector.append(option);
    } else {
      videoAssets.forEach(asset => {
        const option = document.createElement("option");
        option.value = asset.stored_as;
        option.textContent = asset.name;
        selector.append(option);
      });
    }
    timelineClips = (project.timeline?.clips || []).map(clip => ({
      asset: clip.asset, duration: clip.duration,
      name: assets.find(asset => asset.stored_as === clip.asset)?.name || clip.asset
    }));
    audioSelector.value = project.timeline?.audio_asset || "";
    document.querySelector("#audio-volume").value = project.timeline?.audio_volume ?? 1;
    document.querySelector("#export-preset").value = project.timeline?.export_preset || "youtube_1080p";
    document.querySelector("#graphic-title").value = project.timeline?.graphics?.title || "";
    document.querySelector("#graphic-detail").value = project.timeline?.graphics?.detail || "";
    document.querySelector("#graphic-reporter").value = project.timeline?.graphics?.reporter || "";
    document.querySelector("#graphic-reporter-role").value = project.timeline?.graphics?.reporter_role || "";
    logoSelector.value = project.timeline?.graphics?.logo_asset || "";
    photoSelector.value = project.timeline?.graphics?.reporter_photo_asset || "";
    document.querySelector("#graphic-accent").value = project.timeline?.graphics?.accent_color || "#b91c1c";
    document.querySelector("#graphic-layout").value = project.timeline?.graphics?.layout || "standard";
    document.querySelector("#breaking-enabled").checked = Boolean(project.timeline?.breaking_enabled);
    document.querySelector("#breaking-text").value = project.timeline?.breaking_text || "";
    document.querySelector("#ticker-text").value = project.timeline?.ticker || "";
    document.querySelector("#ticker-speed").value = project.timeline?.ticker_speed ?? 90;
    subtitleCues = (project.timeline?.subtitles || []).map(cue => ({start:cue.start,end:cue.end,text:cue.text}));
    drawSubtitles();
    drawTimeline();
    document.querySelector("#timeline-status").textContent =
      project.approval?.approved ? "Approved. You can render this saved timeline." : "Save the timeline, then approve it before rendering.";
    document.querySelector("#asset-error").textContent = "";
    document.querySelector("#asset-file").value = "";
    detailDialog.showModal();
  } catch (error) { alert(error.message); }
}

document.querySelector("#new-project").addEventListener("click", openDialog);
document.querySelector("#refresh-dashboard").addEventListener("click", loadProjects);
document.querySelector("#project-search").addEventListener("input", () => renderProjects(dashboardProjects));
document.querySelector("#project-filter").addEventListener("change", () => renderProjects(dashboardProjects));
document.querySelector("#close-dialog").addEventListener("click", () => dialog.close());
document.querySelector("#close-detail").addEventListener("click", () => { stopPreview(); detailDialog.close(); });

form.addEventListener("submit", async event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(form));
  try {
    await request("/projects", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(values)});
    dialog.close();
    await loadProjects();
  } catch (error) { errorBox.textContent = error.message; }
});

document.querySelector("#asset-form").addEventListener("submit", async event => {
  event.preventDefault();
  const file = document.querySelector("#asset-file").files[0];
  if (!file || !activeProjectId) return;
  const body = new FormData();
  body.append("file", file);
  try {
    await request("/projects/" + encodeURIComponent(activeProjectId) + "/assets", {method:"POST", body});
    await openProject(activeProjectId);
    await loadProjects();
  } catch (error) { document.querySelector("#asset-error").textContent = error.message; }
});

document.querySelector("#add-clip").addEventListener("click", () => {
  const asset = document.querySelector("#timeline-asset").value;
  const duration = Number(document.querySelector("#clip-duration").value);
  if (!asset) { document.querySelector("#timeline-status").textContent = "Upload an image or video first."; return; }
  if (!Number.isFinite(duration) || duration < 0.5 || duration > 300) {
    document.querySelector("#timeline-status").textContent = "Duration must be between 0.5 and 300 seconds."; return;
  }
  const option = document.querySelector("#timeline-asset").selectedOptions[0];
  timelineClips.push({asset, duration, name:option.textContent});
  drawTimeline();
  document.querySelector("#timeline-status").textContent = "Clip added. Save the timeline when ready.";
});
document.querySelector("#add-subtitle").addEventListener("click", () => {
  const start = Number(document.querySelector("#subtitle-start").value);
  const end = Number(document.querySelector("#subtitle-end").value);
  const text = document.querySelector("#subtitle-text").value.trim();
  const duration = timelineClips.reduce((sum, clip) => sum + clip.duration, 0);
  const status = document.querySelector("#timeline-status");
  if (!text || !Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end <= start || end > duration) {
    status.textContent = "Subtitle text and valid start/end times within the current timeline are required.";
    return;
  }
  if (subtitleCues.length >= 200) { status.textContent = "Maximum 200 subtitle lines allowed."; return; }
  subtitleCues.push({start, end, text});
  subtitleCues.sort((a,b) => a.start - b.start);
  document.querySelector("#subtitle-text").value = "";
  drawSubtitles();
  status.textContent = "Subtitle added. Save the timeline to keep it.";
});
document.querySelector("#save-timeline").addEventListener("click", async () => {
  if (!activeProjectId || !timelineClips.length) {
    document.querySelector("#timeline-status").textContent = "Add at least one clip before saving."; return;
  }
  try {
    await request("/projects/" + encodeURIComponent(activeProjectId) + "/timeline", {
      method:"PUT", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({
        clips:timelineClips.map(({asset,duration})=>({asset,duration})),
        audio_asset:document.querySelector("#timeline-audio").value || null,
        audio_volume:Number(document.querySelector("#audio-volume").value),
        export_preset:document.querySelector("#export-preset").value,
        graphics:{
          title:document.querySelector("#graphic-title").value,
          detail:document.querySelector("#graphic-detail").value,
          reporter:document.querySelector("#graphic-reporter").value,
          reporter_role:document.querySelector("#graphic-reporter-role").value,
          logo_asset:document.querySelector("#graphic-logo").value || null,
          reporter_photo_asset:document.querySelector("#graphic-reporter-photo").value || null,
          accent_color:document.querySelector("#graphic-accent").value,
          layout:document.querySelector("#graphic-layout").value
        },
        breaking_enabled:document.querySelector("#breaking-enabled").checked,
        breaking_text:document.querySelector("#breaking-text").value,
        ticker:document.querySelector("#ticker-text").value,
        ticker_speed:Number(document.querySelector("#ticker-speed").value),
        subtitles:subtitleCues
      })
    });
    document.querySelector("#timeline-status").textContent = "Timeline saved. Approval is required before rendering.";
    showPreviewClip();
    await loadProjects();
  } catch (error) { document.querySelector("#timeline-status").textContent = error.message; }
});
document.querySelector("#approve-project").addEventListener("click", async () => {
  if (!activeProjectId) return;
  if (!confirm("আপনি কি এই ভিডিও টাইমলাইনটি রেন্ডারের জন্য অনুমোদন করছেন?")) return;
  try {
    await request("/projects/" + encodeURIComponent(activeProjectId) + "/approve", {method:"POST"});
    document.querySelector("#timeline-status").textContent = "Approved by your action. You may now render.";
    await loadProjects();
  } catch (error) { document.querySelector("#timeline-status").textContent = error.message; }
});
document.querySelector("#preview-prev").addEventListener("click", () => { stopPreview(); previewIndex = Math.max(0, previewIndex - 1); showPreviewClip(); });
document.querySelector("#preview-next").addEventListener("click", () => { stopPreview(); previewIndex = Math.min(timelineClips.length - 1, previewIndex + 1); showPreviewClip(); });
document.querySelector("#preview-play").addEventListener("click", () => {
  if (previewPlaying) { stopPreview(); return; }
  if (!timelineClips.length) { showPreviewClip(); return; }
  previewPlaying = true;
  document.querySelector("#preview-play").textContent = "Ⅱ Pause preview";
  showPreviewClip();
});
["graphic-title","graphic-detail","graphic-reporter","graphic-reporter-role","graphic-logo","graphic-reporter-photo","graphic-accent","graphic-layout","breaking-enabled","breaking-text","ticker-text"].forEach(id => document.querySelector("#" + id).addEventListener("input", showPreviewClip));
document.querySelector("#render-project").addEventListener("click", async () => {
  if (!activeProjectId) return;
  if (!confirm("Render the approved timeline as a 1080p MP4?")) return;
  const status = document.querySelector("#timeline-status");
  const button = document.querySelector("#render-project");
  const projectId = activeProjectId;
  button.disabled = true;
  status.textContent = "Render job starting…";
  try {
    const job = await request("/projects/" + encodeURIComponent(projectId) + "/render", {method:"POST"});
    let current;
    do {
      await new Promise(resolve => setTimeout(resolve, 1200));
      current = await request("/projects/" + encodeURIComponent(projectId) + "/render-jobs/" + encodeURIComponent(job.job_id));
      if (current.status === "running") {
        status.textContent = "ভিডিও তৈরি হচ্ছে… " + current.progress + "%";
      }
    } while (current.status === "running");
    if (current.status !== "completed") throw new Error(current.error || "Render failed");
    status.replaceChildren();
    status.append(document.createTextNode("Render complete: "));
    const download = document.createElement("a");
    download.href = API + "/projects/" + encodeURIComponent(projectId) + "/renders/" + encodeURIComponent(current.file);
    download.textContent = "Download MP4";
    download.className = "download-link";
    status.append(download);
    showFinalRender(current.file);
    document.querySelector("#final-review-panel").scrollIntoView({behavior:"smooth", block:"nearest"});
    await loadProjects();
  } catch (error) { status.textContent = error.message; }
  finally { button.disabled = false; }
});

loadProjects();
