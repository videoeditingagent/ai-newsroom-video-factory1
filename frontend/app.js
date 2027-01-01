const API = window.NEWSROOM_API || "http://127.0.0.1:8000/api";
const list = document.querySelector("#project-list");
const dialog = document.querySelector("#project-dialog");
const form = document.querySelector("#project-form");
const errorBox = document.querySelector("#form-error");

async function request(path, options) {
  const response = await fetch(API + path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}
function renderProjects(projects) {
  document.querySelector("#project-count").textContent = projects.length;
  document.querySelector("#progress-count").textContent = projects.filter(p => p.status === "draft").length;
  if (!projects.length) {
    list.innerHTML = '<div class="empty"><div class="empty-icon">▧</div><h3>No stories yet</h3><p>Create your first newsroom project to organize its script and media assets.</p><button class="primary" id="empty-create">Create first project</button></div>';
    document.querySelector("#empty-create").addEventListener("click", openDialog);
    return;
  }
  list.replaceChildren(...projects.map(project => {
    const card = document.createElement("article");
    card.className = "project-card";
    const info = document.createElement("div");
    const title = document.createElement("h3");
    title.textContent = project.title;
    const meta = document.createElement("p");
    meta.textContent = [project.reporter || "Reporter not assigned", (project.assets || []).length + " media files"].join(" · ");
    info.append(title, meta);
    const status = document.createElement("span");
    status.className = "draft";
    status.textContent = project.status || "draft";
    const open = document.createElement("button");
    open.className = "secondary";
    open.textContent = "Open project";
    open.addEventListener("click", () => openProject(project.id));
    card.append(info, open, status);
    return card;
  }));
}
async function loadProjects() {
  try { renderProjects(await request("/projects")); }
  catch (error) {
    list.innerHTML = '<div class="empty"><h3>API connection unavailable</h3><p>Start the backend server, then refresh this page.</p></div>';
    document.querySelector("#project-count").textContent = "—";
    document.querySelector("#progress-count").textContent = "—";
  }
}
function openDialog() { errorBox.textContent = ""; form.reset(); dialog.showModal(); }
document.querySelector("#new-project").addEventListener("click", openDialog);
document.querySelector("#empty-create")?.addEventListener("click", openDialog);
document.querySelector("#close-dialog").addEventListener("click", () => dialog.close());
form.addEventListener("submit", async event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(form));
  try {
    await request("/projects", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(values)});
    dialog.close();
    await const detailDialog = document.querySelector("#detail-dialog");
let activeProjectId = null;
async function openProject(id) {
  try {
    const project = await request("/projects/" + encodeURIComponent(id));
    activeProjectId = id;
    document.querySelector("#detail-title").textContent = project.title;
    document.querySelector("#detail-meta").textContent = (project.reporter || "Reporter not assigned") + " · Draft";
    document.querySelector("#detail-script").value = project.script || "";
    const assets = project.assets || [];
    document.querySelector("#asset-count").textContent = assets.length + " media file(s)";
    const assetList = document.querySelector("#asset-list");
    assetList.replaceChildren(...assets.map(asset => {
      const item = document.createElement("li");
      item.textContent = asset.name + " (" + asset.type + ")";
      return item;
    }));
    document.querySelector("#asset-error").textContent = "";
    document.querySelector("#asset-file").value = "";
    detailDialog.showModal();
  } catch (error) { alert(error.message); }
}
document.querySelector("#close-detail").addEventListener("click", () => detailDialog.close());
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
loadProjects();
  } catch (error) { errorBox.textContent = error.message; }
});
loadProjects();
