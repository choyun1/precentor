// ---------- the launcher: saving, Undo and Changes, Sync with GitHub ----------
let SERVER = false, SETUP = null;        // SETUP: the feasts to offer, when the launcher has no parish folder yet
if (location.protocol.startsWith("http") && !PAGE.demo) fetch("/api/ping").then(response => response.ok && response.json()).then(j => { if (j && j.ok) { SERVER = true; SETUP = j.setup ? j.feasts : null; if (j.library) Object.assign(LIBRARY, j.library); if (!$("#tab-upcoming").hidden) renderUpcoming(); renderSavebar(); renderHistory(); refreshGit(); renderChantsShell(); renderChants(); if (!$("#tab-builder").hidden) renderBuilder(); renderLibrary(); } }).catch(() => {});
let CHANGES = [], PENDING = {n: 0, files: []};
// a cloud with two arrows going round: syncing with an online copy
const SYNC_ICON = `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 18h10a4 4 0 0 0 .6-7.95A6 6 0 0 0 6.1 9.2 4.5 4.5 0 0 0 7 18z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><g class="arrows"><path d="M9.5 12.5a2.6 2.6 0 0 1 4.6-1.2M14.5 13.5a2.6 2.6 0 0 1-4.6 1.2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/><path d="M14.6 9.6v1.9h-1.9M9.4 16.4v-1.9h1.9" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></g></svg>`;
let SYNCING = false;        // the arrows go round while a sync runs
async function refreshGit() {
  if (!SERVER) return;
  try {
    const [git, history] = await Promise.all([fetch("/api/git").then(response => response.json()), fetch("/api/history").then(response => response.json())]);
    CHANGES = history.changes || [];
    const n = git.repos.reduce((sum, repo) => sum + repo.unpushed + repo.files.length, 0);
    const synced = !n && git.repos.length && git.repos.every(repo => repo.online !== false);   // all of it on GitHub
    const last = CHANGES[0];
    $("#gitbar").innerHTML = (last ? ` <button class="small" title="Undo: ${esc(last.message)}" onclick="undoChange(0)">↶ Undo</button>
      <button class="small" onclick="showChanges()">Changes</button>` : "")
      + ` <button class="small sync${SYNCING ? " busy" : ""}" title="${n ? n + " change(s) not on GitHub yet" : synced ? "Everything here is on GitHub" : "No GitHub copy is set up for this folder"}" onclick="showSync()">${SYNC_ICON} Sync with GitHub${
        n ? ` <span class="badge">${n}</span>` : synced ? ' <span class="ok">✓</span>' : ""}</button><span class="info" style="cursor:pointer" title="${esc(SYNC_WHY)}" onclick="showSyncWhy()">i</span>`;
    PENDING = {n, files: git.repos.flatMap(repo => repo.files.map(file => repo.repo + ": " + file))};
    if (dlg.open && $("#changes")) showChanges();
  } catch (error) {}
}
function whenText(seconds) {
  const date = new Date(seconds * 1000), now = new Date();
  const time = date.toLocaleTimeString([], {hour: "numeric", minute: "2-digit"});
  if (date.toDateString() === now.toDateString()) return "today " + time;
  const y = new Date(now); y.setDate(now.getDate() - 1);
  if (date.toDateString() === y.toDateString()) return "yesterday " + time;
  return date.toLocaleDateString([], {month: "short", day: "numeric", year: date.getFullYear() === now.getFullYear() ? undefined : "numeric"}) + " " + time;
}
function showChanges() {
  $("#dlgbody").innerHTML = `<h3>Changes</h3>
    <p class="muted">Every save here is kept, newest first. Undo puts back what a change changed, as a new change, so an undo can itself be undone. Sync with GitHub brings in what's new there and sends a copy of these.</p>
    <table id="changes">${CHANGES.map((change, i) => `<tr><td class="muted" style="white-space:nowrap">${whenText(change.time)}</td>
      <td>${esc(change.message)}${change.pushed ? "" : ' <span class="muted" title="Recorded on this computer, not yet saved to GitHub">•</span>'}</td>
      <td><button class="small" onclick="undoChange(${i})">Undo</button></td></tr>`).join("") || '<tr><td class="muted">Nothing yet.</td></tr>'}</table>`;
  if (!dlg.open) dlg.showModal();
}
async function undoChange(i) {
  const change = CHANGES[i];
  if (!change || !window.confirm(`Undo this change?\n\n${change.message} (${whenText(change.time)})`)) return;
  $("#gitbar").textContent = " Undoing…";
  const j = await post("/api/undo", {repo: change.repo, sha: change.sha});
  if (!j.ok) { window.alert("Could not undo: " + (j.error || "something went wrong")); return refreshGit(); }
  location.reload();                    // the page was rebuilt without that change
}
// Sync with GitHub: the button asks right beside it, then syncs; the (i) beside it says why one would
const SYNC_WHY = "Everything you save here is kept on this computer at once, and Undo works without GitHub. Syncing does three more things.\n" +
  "• A backup of your parish folder is kept in your own GitHub account, in case this computer is lost.\n" +
  "• Changes made on your other computers come here, and yours go there, so sync before you switch.\n" +
  "• Updates to Precentor itself come in, and it then starts again on its own.";
function syncPop(html, keep) {
  let pop = $("#syncpop");
  if (!pop) { pop = Object.assign(document.createElement("div"), {id: "syncpop", className: "pop"}); document.body.appendChild(pop); }
  const button = $("button.sync"), box = button ? button.getBoundingClientRect() : {right: innerWidth - 16, bottom: 60};
  pop.style.top = (box.bottom + 6) + "px";
  pop.style.right = Math.max(8, innerWidth - box.right) + "px";
  pop.innerHTML = html; pop.hidden = false;
  if (pop.getBoundingClientRect().left < 8) pop.style.right = Math.max(8, innerWidth - pop.offsetWidth - 8) + "px";   // (a narrow window)
  clearTimeout(syncPop.t);
  if (!keep) syncPop.t = setTimeout(() => { pop.hidden = true; }, 5000);
}
function closeSyncPop() { const popup = $("#syncpop"); if (popup) popup.hidden = true; }
// a click outside closes it; not the click on its own Sync button, which replaced what was clicked with the progress
document.addEventListener("click", event => { if (event.target.isConnected && !event.target.closest("#syncpop, button.sync")) closeSyncPop(); });
document.addEventListener("keydown", event => { if (event.key === "Escape") closeSyncPop(); });
function showSync() {
  const waiting = CHANGES.filter(change => !change.pushed);
  syncPop(`<div>${PENDING.n ? `Send <b>${PENDING.n}</b> change${PENDING.n > 1 ? "s" : ""} to GitHub, and bring in anything new?` : "Nothing to send. Bring in anything new from GitHub?"}</div>
    ${waiting.length ? `<div class="hint" style="margin-top:4px">${waiting.slice(0, 3).map(change => esc(change.message)).join("<br>")}${waiting.length > 3 ? `<br>and ${waiting.length - 3} more` : ""}</div>` : ""}
    <div style="margin-top:8px;text-align:right"><button class="small" onclick="closeSyncPop()">Cancel</button> <button class="small primary" onclick="commitAll()">Sync</button></div>`, true);
}
function showSyncWhy() { $("#dlgbody").innerHTML = `<h3>${SYNC_ICON} Why sync with GitHub</h3><p style="white-space:pre-line">${esc(SYNC_WHY)}</p>`; dlg.showModal(); }
// while it syncs: a bar that fills step by step (save, ask GitHub, bring in, send, for each folder), and the step
const syncBar = (done, total, step) => `<div class="hint">Syncing with GitHub…</div>
  <div class="bar"><span style="width:${total ? Math.max(6, Math.round(100 * done / total)) : 6}%"></span></div>
  <div class="hint step" style="font-size:13px;margin-top:3px">${esc(step && step !== "starting" ? step : "starting")}</div>`;
async function commitAll() {
  SYNCING = true; const btn = $("button.sync"); if (btn) btn.classList.add("busy");
  syncPop(syncBar(0, 0, ""), true);
  let j, polling = true;
  const poll = async () => {
    while (polling) {
      try {
        const progress = await fetch("/api/sync/progress").then(response => response.json()), bar = $("#syncpop .bar span");
        if (!polling) break;
        if (bar) { bar.style.width = (progress.total ? Math.max(6, Math.round(100 * progress.done / progress.total)) : 6) + "%"; $("#syncpop .step").textContent = progress.step && progress.step !== "starting" ? progress.step : "starting"; }
        else syncPop(syncBar(progress.done, progress.total, progress.step), true);
      } catch (error) {}
      await new Promise(resolve => setTimeout(resolve, 250));
    }
  };
  poll();
  try { j = await post("/api/commit", {}); } catch (error) { j = {ok: false, error: "the launcher didn't answer: is it still running?"}; }
  polling = false;
  if (!j.restarting) { SYNCING = false; const button = $("button.sync"); if (button) button.classList.remove("busy"); }
  if (j.ok && j.restarting) {                        // an update to Precentor itself: the launcher starts again
    syncPop(`<span class="ok">✓</span> Brought in an update to Precentor: starting it again…`, true);
    for (let i = 0; i < 120; i++) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      try { if ((await fetch("/api/ping").then(response => response.json())).ok && i > 0) { location.reload(); return; } } catch (error) {}
    }
    syncPop(`<span class="warn">Precentor didn't start again:</span> close its window and open it again.`); return;
  }
  if (j.ok && /brought in/.test(j.log || "")) { location.reload(); return; }     // new things came: show them
  if (j.ok) syncPop(`<span class="ok">✓</span> ${esc(j.log || "Done.").replace(/\n/g, "<br>")}`);
  else syncPop(`<span class="warn">Could not sync:</span> ${esc(j.error || j.log || "something went wrong").replace(/\n/g, "<br>")}
    <div style="margin-top:8px;text-align:right"><button class="small" onclick="closeSyncPop()">Close</button></div>`, true);
  refreshGit();
}
setInterval(refreshGit, 30000);
async function post(url, obj) {
  const response = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(obj)});
  setTimeout(refreshGit, 800);
  return response.json();
}
