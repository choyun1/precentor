// ---------- editing a chant: its details (the catalog row) and its music (the .ly file), with the launcher ----------
// a chant's picture: the one just drawn in the editor, if it was saved this session, else the browser's
const chantImg = chant => chant.previewImg || `notation/${encodeURIComponent(chant.id)}.png`;

// details, in the card (like the moods)
const detailsOpen = new Set();
function detailsBox(chant) {
  const input = (key, label, value, width = "100%") => `<label class="hint" style="display:block;margin:4px 0">${label}<br><input type="text" data-f="${key}" value="${esc(value || "")}" style="width:${width}"></label>`;
  return `<div class="edit" id="details-${esc(chant.id)}">
    ${input("Composer", "Composer (Surname, Given names)", chant.composer)}
    <div style="display:flex;gap:10px;flex-wrap:wrap">${input("Years", "Years", chant.years, "120px")}${input("Key", "Key (A, Bb, F#)", chant.key, "90px")}${input("Mode", "Mode (Major, Minor, Mix…)", chant.mode, "130px")}
      <label class="hint" style="display:block;margin:4px 0">Single, double, or quadruple<br><select data-f="Single/Double">${["Single", "Double", "Quadruple"].map(key => `<option ${sdName(chant) === key.toLowerCase() ? "selected" : ""}>${key}</option>`).join("")}</select></label></div>
    ${input("Source", "Source (ACP 074, a book…)", chant.source)}${input("ACP Psalm", "Psalms the ACP sets it to (35, 78-1)", chant.acp)}
    <p style="margin:6px 0 0"><button class="small primary" onclick="saveDetails('${esc(chant.id)}')">Save details</button>
      <button class="small" onclick="toggleDetails('${esc(chant.id)}')">Cancel</button> <span class="hint" id="dmsg-${esc(chant.id)}"></span></p>
  </div>`;
}
function toggleDetails(id) {
  if (detailsOpen.has(id)) return shutPanel(id, () => detailsOpen.delete(id));
  openEdits.delete(id); detailsOpen.add(id); JUST = "details:" + id; refreshCard(id);
}
function openDetails(id) { if (!detailsOpen.has(id)) toggleDetails(id); }
async function saveDetails(id) {
  const box = $("#details-" + CSS.escape(id)), fields = {};
  box.querySelectorAll("[data-f]").forEach(element => fields[element.dataset.f] = element.value.trim());
  $("#dmsg-" + CSS.escape(id)).textContent = "Saving…";
  const j = await post("/api/chant/details", {name: id, fields});
  if (!j.ok) { $("#dmsg-" + CSS.escape(id)).textContent = j.error || "Could not save"; return; }
  Object.assign(CHANTS[id], {composer: fields.Composer, years: fields.Years, key: fields.Key, mode: fields.Mode,
                        double: fields["Single/Double"] !== "Single", quad: fields["Single/Double"] === "Quadruple", source: fields.Source, acp: fields["ACP Psalm"]});
  shutPanel(id, () => detailsOpen.delete(id));
}

// the music: each voice in LilyPond's note language, with a picture that redraws as you type
const MUSIC_EDITOR = {name: "", parts: null, img: "", problems: [], error: "", voices: null, busy: false, isNew: false, details: null, timer: 0, after: null};
const TONICS = ["c", "cis", "des", "d", "dis", "ees", "e", "f", "fis", "ges", "g", "gis", "aes", "a", "ais", "bes", "b"];
const tonicName = tonic => tonic[0].toUpperCase() + tonic.slice(1).replace("is", "♯").replace(/e?s$/, "♭");     // aes -> A♭
const catalogKey = tonic => tonic[0].toUpperCase() + tonic.slice(1).replace("is", "#").replace(/e?s$/, "b");    // aes -> Ab
async function editMusic(name, after, opts = {}) {
  const j = await post("/api/chant/open", {name});
  if (!j.ok) { window.alert(j.error || "Could not open it"); return; }
  // for one service (from the planner): the chant's own music with this service's changes; saved in the Sunday file
  const mine = opts.service ? (B.music || {})[name] || {} : null, own = JSON.parse(JSON.stringify(j.parts));
  if (mine) j.parts.voices.forEach(voice => { if (voice.var in mine) Object.assign(voice, mine[voice.var] ? {start: mine[voice.var].start, body: mine[voice.var].body} : {body: ""}); });
  Object.assign(MUSIC_EDITOR, {name, parts: j.parts, own: opts.service ? own : null, service: !!opts.service,
                     img: "", problems: [], error: "", voices: null, phrases: null, isNew: !j.exists, after: after || null, details: null});
  drawMusicEditor(); dlg.classList.add("wide"); if (!dlg.open) dlg.showModal();
  previewMusic();
}
function drawMusicEditor() {
  const musicParts = MUSIC_EDITOR.parts, key = musicParts.key || {tonic: "c", mode: "major"};
  const modes = [...new Set(["major", "minor", key.mode])];
  $("#dlgbody").innerHTML = `<h3 style="margin:4px 0">${MUSIC_EDITOR.service ? "Music for this service: " : MUSIC_EDITOR.isNew ? "New chant: " : "Music: "}${esc(CHANTS[MUSIC_EDITOR.name] ? CN(MUSIC_EDITOR.name) : MUSIC_EDITOR.name)} <span class="hint">${esc(MUSIC_EDITOR.name)}${MUSIC_EDITOR.service ? "" : ".ly"}</span></h3>
    ${MUSIC_EDITOR.service ? `<p class="hint" style="margin:0 0 6px">Changes here are for this service only, kept in its Sunday file (like pointing changed for a service); the chant itself stays as it is. Leave a voice empty and it doesn't sing; edit a chord (<code>&lt;a f&gt;2</code>) to one note to drop a part. The key and the time stay the chant's; to move the key, transpose it in the planner.</p>` : ""}
    <div class="me-grid"><div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end;${MUSIC_EDITOR.service ? "display:none" : ""}">
        <label class="hint">Key<br><select id="me-tonic">${TONICS.map(tonic => `<option value="${tonic}" ${tonic === key.tonic ? "selected" : ""}>${esc(tonicName(tonic))}</option>`).join("")}</select>
          <select id="me-mode">${modes.map(mode => `<option ${mode === key.mode ? "selected" : ""}>${mode}</option>`).join("")}</select></label>
        <label class="hint">Time<br><input type="text" id="me-time" value="${esc(musicParts.time)}" style="width:60px"></label>
        <label class="hint" style="flex:1;min-width:200px">Credit line<br><input type="text" id="me-credit" value="${esc(musicParts.credit)}" style="width:100%"></label>
      </div>
      ${musicParts.voices.map((voice, i) => `<label class="hint" style="display:block;margin-top:8px">${esc(voice.label)} <span title="the pitch the first note is counted from (LilyPond's \\relative)">from <input type="text" class="me-start" data-i="${i}" value="${esc(voice.start)}" style="width:44px"></span>
        <textarea class="me-voice" data-i="${i}" spellcheck="false" rows="${Math.max(3, voice.body.split("\n").length)}" style="width:100%;font:14px/1.5 ui-monospace,Menlo,Consolas,monospace">${esc(voice.body)}</textarea></label>`).join("")}
      <p class="hint" style="margin:6px 0">Notes as LilyPond writes them: <code>aes2</code> a half-note A♭, <code>c4.</code> a dotted quarter, <code>'</code> up an octave, <code>,</code> down; <code>|</code> a bar, <code>\\bar "||"</code> the end of a phrase.</p>
    </div><div>
      <div id="me-pic" class="notation">${musicPicture()}</div>
      <p style="margin:6px 0"><button class="small play" onclick="playEdited(this)">▶ Play</button> <span class="hint" id="me-state"></span></p>
    </div></div>
    <p style="margin:10px 0 0">${MUSIC_EDITOR.service
      ? `<button class="small primary" id="me-save" onclick="useForService()">Use for this service</button>
         ${(B.music || {})[MUSIC_EDITOR.name] ? `<button class="small" onclick="delete B.music[MUSIC_EDITOR.name]; const a = MUSIC_EDITOR.after; dlg.close(); if (a) a()">Put the chant's own music back</button>` : ""}`
      : `<button class="small primary" id="me-save" onclick="saveMusic()">${MUSIC_EDITOR.isNew ? "Add the chant" : "Save the music"}</button>`}
      <button class="small" onclick="dlg.close()">Cancel</button></p>`;
  $("#dlgbody").querySelectorAll("select, input, textarea").forEach(element => element.addEventListener("input", () => { clearTimeout(MUSIC_EDITOR.timer); MUSIC_EDITOR.timer = setTimeout(previewMusic, 700); }));
}
function musicPicture() {
  return `${MUSIC_EDITOR.img ? `<img src="${esc(MUSIC_EDITOR.img)}" alt="the chant as edited" style="max-height:220px">` : '<p class="hint">Drawing…</p>'}
    ${MUSIC_EDITOR.error ? `<p class="warn">${esc(MUSIC_EDITOR.error)}</p>` : ""}
    ${MUSIC_EDITOR.problems.map(x => `<p class="warn" style="margin:2px 0">⚠ ${esc(x)}</p>`).join("")}${MUSIC_EDITOR.img && !MUSIC_EDITOR.error && !MUSIC_EDITOR.problems.length ? '<p class="hint"><span class="ok">✓</span> the voices agree, phrase by phrase</p>' : ""}`;
}
function editedParts() {
  const edited = JSON.parse(JSON.stringify(MUSIC_EDITOR.parts));
  if ($("#me-tonic")) edited.key = {tonic: $("#me-tonic").value, mode: $("#me-mode").value};
  if ($("#me-time")) edited.time = $("#me-time").value.trim();
  if ($("#me-credit")) edited.credit = $("#me-credit").value;
  document.querySelectorAll(".me-voice").forEach(area => edited.voices[+area.dataset.i].body = area.value);
  document.querySelectorAll(".me-start").forEach(area => edited.voices[+area.dataset.i].start = area.value.trim());
  return edited;
}
async function previewMusic() {
  const parts = editedParts(), state = $("#me-state");
  if (state) state.textContent = "Drawing…";
  let j;
  try { j = await post("/api/chant/preview", {name: MUSIC_EDITOR.name, parts, credit: parts.credit}); } catch (error) { j = {ok: false, error: "the launcher didn't answer"}; }
  MUSIC_EDITOR.parts = parts;
  Object.assign(MUSIC_EDITOR, {img: j.img || MUSIC_EDITOR.img, error: j.ok ? "" : (j.error || "could not draw it"), problems: j.problems || [], voices: j.voices || MUSIC_EDITOR.voices,
                     double: j.double, quad: j.quad, phrases: j.phrases});
  if ($("#me-pic")) $("#me-pic").innerHTML = musicPicture();
  if (state) state.textContent = "";
}
// for one service: keep in B.music only the voices that differ from the chant's own (empty: that voice is silent)
function useForService() {
  const parts = editedParts(), own = MUSIC_EDITOR.own, mine = {};
  parts.voices.forEach(voice => {
    const ownVoice = own.voices.find(x => x.var === voice.var);
    if (!voice.body.trim()) mine[voice.var] = null;
    else if (!ownVoice || ownVoice.body.replace(/\s+/g, " ").trim() !== voice.body.replace(/\s+/g, " ").trim() || ownVoice.start !== voice.start) mine[voice.var] = {start: voice.start, body: voice.body.trim()};
  });
  if (Object.keys(mine).length) B.music[MUSIC_EDITOR.name] = mine; else delete B.music[MUSIC_EDITOR.name];
  const after = MUSIC_EDITOR.after; dlg.close();
  if (after) after();
}
function playEdited(btn) { if (MUSIC_EDITOR.voices) playVoices(MUSIC_EDITOR.voices, btn, MUSIC_EDITOR.phrases); }
async function saveMusic() {
  const parts = editedParts();
  if (MUSIC_EDITOR.details) Object.assign(MUSIC_EDITOR.details, {Key: catalogKey(parts.key.tonic), Mode: parts.key.mode[0].toUpperCase() + parts.key.mode.slice(1),
                                             "Single/Double": MUSIC_EDITOR.double === false ? "Single" : MUSIC_EDITOR.quad ? "Quadruple" : "Double"});
  $("#me-save").disabled = true;
  const j = await post("/api/chant/save", {name: MUSIC_EDITOR.name, parts, credit: parts.credit, details: MUSIC_EDITOR.details, private: MUSIC_EDITOR.details && MUSIC_EDITOR.details.private});
  $("#me-save").disabled = false;
  if (!j.ok) { $("#me-state").textContent = j.error || "Could not save"; return; }
  await previewMusic();
  if (!CHANTS[MUSIC_EDITOR.name]) {                               // a new chant: into the list now; the next rebuild fills in the rest
    const details = MUSIC_EDITOR.details || {}, chant = {id: MUSIC_EDITOR.name, composer: details.Composer || "", years: details.Years || "", key: details.Key || "", mode: details.Mode || "",
      double: details["Single/Double"] !== "Single", quad: details["Single/Double"] === "Quadruple", range: null, rating: null, mood: [], notes: "", pins: [], source: details.Source || "", acp: "", img: true, voices: MUSIC_EDITOR.voices, private: !!details.private, label: MUSIC_EDITOR.name};
    PAGE.chants.push(chant); CHANTS[chant.id] = chant;
  }
  Object.assign(CHANTS[MUSIC_EDITOR.name], {previewImg: MUSIC_EDITOR.img, voices: MUSIC_EDITOR.voices, img: true});
  const after = MUSIC_EDITOR.after; dlg.close();
  if (after) after(); else if (!$("#tab-chants").hidden) renderChants();
}

// a new chant: its name and facts first, then the music editor. It starts private, because a chant saved as
// public is published to GitHub at the next Sync; choosing public is a step taken on purpose.
function newChant() {
  MUSIC_EDITOR.imported = null;
  $("#dlgbody").innerHTML = `<h3>New chant</h3>
    <p style="margin:4px 0 8px"><label class="hint">Start from a score (optional): MusicXML from MuseScore, Finale, Sibelius, or Dorico<br>
      <input type="file" id="nc-file" accept=".musicxml,.mxl,.xml" onchange="importScore(this.files[0])"></label> <span class="hint" id="nc-imp"></span></p>
    <label class="hint" style="display:block;margin:4px 0">Composer (Surname, Given names)<br><input type="text" id="nc-composer" style="width:100%" oninput="ncName()"></label>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <label class="hint">Years<br><input type="text" id="nc-years" placeholder="1802-1882" style="width:110px"></label>
      <label class="hint">File name<br><input type="text" id="nc-name" placeholder="Turle-7" style="width:130px"></label>
      <label class="hint">Source<br><input type="text" id="nc-source" placeholder="ACP 065, a book…" style="width:200px"></label></div>
    <p style="margin:8px 0"><label class="hint"><input type="radio" name="nc-where" value="private" checked> private: still under copyright, or not yet checked (goes in parish/chants/)</label><br>
      <label class="hint"><input type="radio" name="nc-where" value="public"> public domain, checked (goes in chants/, which Sync publishes)</label></p>
    <p><button class="small primary" onclick="startNewChant()">Next: the music</button> <button class="small" onclick="dlg.close()">Cancel</button> <span class="hint" id="nc-msg"></span></p>`;
  dlg.showModal();
}
// a score exported as MusicXML: its four voices, key, time and composer, ready for the editor
async function importScore(file) {
  const msg = $("#nc-imp");
  MUSIC_EDITOR.imported = null;
  if (!file) { msg.textContent = ""; return; }                 // the choice canceled
  if (file.size > 5e6) { msg.innerHTML = '<span class="warn">that file is too big for a chant</span>'; return; }
  msg.textContent = "Reading…";
  let j;
  try {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let bin = ""; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    j = await post("/api/chant/import", {filename: file.name, file: btoa(bin)});
  } catch (error) { j = {ok: false, error: "the launcher didn't answer"}; }
  if ($("#nc-file") && $("#nc-file").files[0] !== file) return;   // another file was chosen meanwhile
  if (!j.ok) { msg.innerHTML = `<span class="warn">${esc(j.error || "could not read it")}</span>`; return; }
  MUSIC_EDITOR.imported = j.parts;
  const credit = (j.composer || "").trim(), paren = credit.match(/\(([^)]*)\)\s*$/);   // "James Turle (1802-1882)"
  const who = credit.replace(/\s*\([^)]*\)\s*$/, "").trim(), years = paren && paren[1].match(/^\s*(\d{3,4})\s*[-–]\s*(\d{3,4})?\s*$/);
  if (who && !$("#nc-composer").value) {
    const words = who.split(/\s+/), sur = words.pop();
    $("#nc-composer").value = words.length ? `${sur}, ${words.join(" ")}` : sur;
    ncName();
  }
  if (years && !$("#nc-years").value) $("#nc-years").value = years[1] + "-" + (years[2] || "");
  msg.innerHTML = `<span class="ok">✓</span> four voices in ${esc(tonicName(j.parts.key.tonic))} ${esc(j.parts.key.mode)}${j.title ? ", “" + esc(j.title) + "”" : ""}`
    + (j.warnings || []).map(warning => `<br><span class="warn">⚠ ${esc(warning)}</span>`).join("");
}
function ncName() {
  const sur = ($("#nc-composer").value.split(",")[0] || "").replace(/[^A-Za-z]/g, "");
  if (!sur) return;
  let n = 1; while (CHANTS[`${sur}-${n}`] || (PAGE.aliases || {})[`${sur}-${n}`]) n++;
  $("#nc-name").value = `${sur}-${n}`;
}
async function startNewChant() {
  const name = $("#nc-name").value.trim(), composer = $("#nc-composer").value.trim();
  if (!/^[A-Za-z][A-Za-z0-9]*-\d+$/.test(name)) { $("#nc-msg").textContent = "a file name like Turle-7"; return; }
  if (CHANTS[name] || (PAGE.aliases || {})[name]) { $("#nc-msg").textContent = name + " is taken"; return; }
  const years = $("#nc-years").value.trim(), given = composer.split(",")[1] || "", sur = composer.split(",")[0] || "";
  const credit = `${(given.trim() + " " + sur.trim()).trim()}${years ? " (" + years + ")" : ""}`;
  MUSIC_EDITOR.details = {Composer: composer, Years: years, Source: $("#nc-source").value.trim(), "Single/Double": "Double",
                private: document.querySelector('input[name="nc-where"]:checked').value === "private"};
  const j = await post("/api/chant/open", {name, credit});
  if (!j.ok) { $("#nc-msg").textContent = j.error || "Could not start it"; return; }
  const parts = MUSIC_EDITOR.imported ? Object.assign(JSON.parse(JSON.stringify(MUSIC_EDITOR.imported)), {credit: j.parts.credit}) : j.parts;
  Object.assign(MUSIC_EDITOR, {name, parts, service: false, own: null, img: "", problems: [], error: "", voices: null, isNew: true, after: null});
  drawMusicEditor(); dlg.classList.add("wide"); previewMusic();
}
