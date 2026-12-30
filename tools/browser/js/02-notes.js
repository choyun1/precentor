// ---------- local edits (kept in this browser until exported) ----------
const KEY = "precentor-edits-v1";
let edits = {};
try { edits = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (error) { edits = {}; }
function saveEdits() { try { localStorage.setItem(KEY, JSON.stringify(edits)); } catch (error) {} renderSavebar(); }
const CHANTS = {}; PAGE.chants.forEach(chant => CHANTS[chant.id] = chant);
Object.keys(edits).forEach(id => {
  if (!CHANTS[id]) { delete edits[id]; return; }
  Object.keys(edits[id]).forEach(field => { if (JSON.stringify(CHANTS[id][field]) === JSON.stringify(edits[id][field])) delete edits[id][field]; });
  if (!Object.keys(edits[id]).length) delete edits[id];
});
try { localStorage.setItem(KEY, JSON.stringify(edits)); } catch (error) {}
function val(chant, field) { return edits[chant.id] && field in edits[chant.id] ? edits[chant.id][field] : chant[field]; }
function setEdit(id, field, value) {
  edits[id] = edits[id] || {};
  const orig = CHANTS[id][field];
  if (JSON.stringify(orig) === JSON.stringify(value)) delete edits[id][field]; else edits[id][field] = value;
  if (!Object.keys(edits[id]).length) delete edits[id];
  saveEdits();
}
let savedNote = "";
function renderSavebar() {
  const n = Object.keys(edits).length;
  const canWrite = SERVER || "showSaveFilePicker" in window;
  $("#savebar").innerHTML = (savedNote ? `<span>${esc(savedNote)}</span> ` : "") + (n ? `${n} chant${n > 1 ? "s" : ""} edited here
    <button class="small primary" onclick="saveCatalog()">${canWrite ? "Save" : "Download chant_notes.csv"}</button>
    <button class="small" onclick="discardEdits()">Discard</button>` : "");
}
function discardEdits() { if (window.confirm("Discard the edits made in this browser?")) { edits = {}; savedNote = ""; saveEdits(); renderChants(); } }
function csvField(value) { value = String(value ?? ""); return /[",\n]/.test(value) ? '"' + value.replace(/"/g, '""') + '"' : value; }
function catalogText() {
  const cols = ["Chant", "Rating", "Mood", "Notes", "Pin"];
  const lines = [cols.join(",")];
  PAGE.chants.forEach(chant => {
    const rating = val(chant, "rating");
    lines.push([chant.id, rating == null ? "" : rating, val(chant, "mood").join("; "), val(chant, "notes"), (val(chant, "pins") || []).join("; ")].map(csvField).join(","));
  });
  return lines.join("\n") + "\n";
}
// remember the catalog file between visits (Chrome and Edge only)
function idb(mode, action) {
  return new Promise((res, rej) => {
    const request = indexedDB.open("precentor", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("kv");
    request.onerror = () => rej(request.error);
    request.onsuccess = () => { const transaction = request.result.transaction("kv", mode); const request = action(transaction.objectStore("kv")); transaction.oncomplete = () => res(request && request.result); transaction.onerror = () => rej(transaction.error); };
  });
}
async function saveCatalog() {
  const text = catalogText();
  if (SERVER) {
    savedNote = "Saving…"; renderSavebar();
    const j = await post("/api/notes", {csv: text});
    savedNote = !j.ok ? "Could not save: " + (j.error || j.log)
      : j.rebuilt === false ? "Saved to chant_notes.csv, but the page couldn't be refreshed: " + (j.log || "").trim().split("\n").pop()
      : "Saved.";
    if (j.ok) {                                   // what was saved is now the chant's own value: nothing left pending
      Object.entries(edits).forEach(([id, edit]) => { if (CHANTS[id]) Object.assign(CHANTS[id], edit); });
      edits = {}; saveEdits();
    }
    renderSavebar(); return;
  }
  if (!("showSaveFilePicker" in window)) {
    const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([text], {type: "text/csv"})); link.download = "chant_notes.csv"; link.click();
    savedNote = "Downloaded: save it over parish/chant_notes.csv.";
    renderSavebar(); return;
  }
  try {
    let handle = null;
    try { handle = await idb("readonly", store => store.get("notes")); } catch (error) {}
    if (handle && (await handle.requestPermission({mode: "readwrite"})) !== "granted") handle = null;
    if (!handle) {
      window.alert("Choose parish/chant_notes.csv in your precentor folder. The browser will remember it next time.");
      handle = await window.showSaveFilePicker({suggestedName: "chant_notes.csv", types: [{description: "CSV", accept: {"text/csv": [".csv"]}}]});
      try { await idb("readwrite", store => store.put(handle, "notes")); } catch (error) {}
    }
    const writable = await handle.createWritable(); await writable.write(text); await writable.close();
    savedNote = "Saved to " + handle.name + ". Run tools/browser.py to refresh, then commit.";
    renderSavebar();
  } catch (error) {
    if (error && error.name !== "AbortError") window.alert("Could not save: " + error.message);
  }
}
