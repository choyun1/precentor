// ---------- chant card ----------
function stars(rating) { return rating == null ? "" : `<span class="stars" title="your rating">${"★".repeat(rating)}${"☆".repeat(Math.max(0, 5 - rating))}</span>`; }
function chantCard(chant, opts = {}) {
  const mood = val(chant, "mood"), uses = usedBy[chant.id] || [];
  const last = uses.length ? uses.slice().sort((a, b) => a.date < b.date ? 1 : -1)[0] : null;
  const usedTxt = uses.length ? `Used ${uses.length}× · last ${last.date} (${esc(textTitle[last.text] || last.text)}${last.verses ? " " + last.verses : ""})` : "Not used yet";
  const editing = opts.editing, details = !editing && detailsOpen.has(chant.id);
  let panel = editing ? editBox(chant) : details ? detailsBox(chant) : "";
  if (panel && JUST === (editing ? "edit:" : "details:") + chant.id) panel = panel.replace('class="edit"', 'class="edit opening"');
  return `<div class="card ${JUST === "row:" + chant.id ? "opening" : ""}" id="card-${esc(chant.id)}">
    <button class="small play" onclick="play('${esc(chant.id)}', this)">▶ Play</button>${pinButtons(chant)}
    <h2>${esc(CN(chant.id))}</h2><span class="who">${esc(chant.id)} · ${esc(chant.composer)}${chant.years ? " (" + esc(chant.years) + ")" : ""}</span>
    <div class="facts"><b>${esc(keyName(chant))}</b> · ${sdName(chant)}
      ${chant.range ? " · soprano " + esc(chant.range.join("–")) : ""} ${chant.acp ? " · ACP sets it to Ps " + esc(chant.acp) : ""} ${stars(val(chant, "rating"))}</div>
    <div class="moodrow">${mood.length ? mood.map(tag => chip(tag)).join("") : '<span class="hint">no mood tags yet</span>'}</div>
    ${chant.img ? `<div class="notation"><img loading="lazy" src="${esc(chantImg(chant))}" alt="${esc(chant.id)}"></div>` : ""}
    ${notesBox(val(chant, "notes"))}
    <div class="used">${usedTxt} ${uses.length > 1 ? `<span class="link" onclick="showUses('${esc(chant.id)}')">all</span>` : ""}</div>
    ${actionRow(chant, editing, details)}${panel}
  </div>`;
}
// what can be done with a chant: two panels that open in the card (▸/▾), a window (…), and the planner (→)
function actionRow(chant, editing, details) {
  const id = esc(chant.id), panel = (on, label, action) =>
    `<button class="act ${on ? "on" : ""}" aria-expanded="${on}" onclick="${action}('${id}')"><span class="caret">▸</span>${label}</button>`;
  return `<div class="actions">${panel(editing, "Edit mood, rating, notes", "toggleEdit")}
    ${SERVER ? panel(details, "Edit details", "toggleDetails") + `<button class="act" title="Opens the music editor" onclick="editMusic('${id}')">Edit music…</button>` : ""}
    <button class="act" onclick="dlg.close(); useInBuilder('${id}')">Use in the Service planner →</button></div>`;
}
function editBox(chant) {
  const mood = val(chant, "mood"), rating = val(chant, "rating");
  return `<div class="edit">
    ${PAGE.vocabulary.map(group => `<div class="moodpick">${group.tags.map(tag => `<button class="chip g-${esc(group.group)} ${mood.includes(tag) ? "on" : ""}" onclick="toggleMood('${esc(chant.id)}','${esc(tag)}')">${esc(tag)}</button>`).join("")}</div>`).join("")}
    <div class="rate">Rating: ${starPicker(chant.id, rating)}</div>
    <textarea placeholder="Notes on its character" onchange="setEdit('${esc(chant.id)}','notes', this.value)">${esc(val(chant, "notes"))}</textarea>
    <p style="margin:8px 0 0"><button class="small" onclick="closeEdit('${esc(chant.id)}')">Done</button></p>
  </div>`;
}
// click a star to rate 1–5; click the lit one again (or "clear") to take the rating off
function starPicker(id, rating) {
  const quoted = esc(id);
  return `<span class="starpick" role="group" aria-label="Rating">${[1, 2, 3, 4, 5].map(n =>
    `<button type="button" class="star ${rating >= n ? "on" : ""}" data-n="${n}" aria-pressed="${rating === n}"
      aria-label="${n} star${n > 1 ? "s" : ""}" title="${rating === n ? "Clear the rating" : n + " star" + (n > 1 ? "s" : "")}"
      onclick="rate('${quoted}', ${n})">★</button>`).join("")}</span>${rating ? ` <span class="link" role="button" tabindex="0"
      onclick="rate('${quoted}', null)" onkeydown="if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); rate('${quoted}', null); }">clear</span>` : ""}`;
}
function rate(id, n) {
  if (n != null && val(CHANTS[id], "rating") === n) n = null;
  setEdit(id, "rating", n);
  refreshCard(id);
  const star = document.querySelector(`#card-${CSS.escape(id)} .starpick .star[data-n="${n || 1}"]`);
  if (star) star.focus();                   // the card was redrawn: keep the keyboard where it was
}
const openEdits = new Set();
const OPEN = new Set();               // chants opened in the Chants list

// opening and closing, with a slide (none if the system asks for less motion)
let JUST = "";                        // what was just opened ("row:Turle-2", "edit:…", "details:…"): it slides open
const STILL = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
function slideOpen() {                // after drawing: whatever was just opened grows to its height
  document.querySelectorAll(".opening").forEach(element => {
    element.classList.remove("opening");
    if (STILL() || !element.animate) return;
    element.animate([{height: "0px", opacity: 0, overflow: "hidden"}, {height: element.scrollHeight + "px", opacity: 1, overflow: "hidden"}],
               {duration: 180, easing: "ease-out"});
  });
  JUST = "";
}
function slideShut(els, then) {       // shrink these away, then redraw (then)
  els = els.filter(Boolean);
  if (!els.length || STILL() || !els[0].animate) return then();
  let done = false;
  const go = () => { if (!done) { done = true; then(); } };
  els.forEach(element => element.animate([{height: element.offsetHeight + "px", opacity: 1, overflow: "hidden"}, {height: "0px", opacity: 0, overflow: "hidden"}],
                               {duration: 150, easing: "ease-in", fill: "forwards"}).onfinish = go);
  setTimeout(go, 400);
}
function toggleRow(id) {
  const row = document.querySelector(`#clist .crow[data-id="${CSS.escape(id)}"]`);
  if (OPEN.has(id)) {
    if (row) row.classList.remove("open");                         // the ▾ turns back while the card shuts
    slideShut([document.querySelector("#clist #card-" + CSS.escape(id))], () => { OPEN.delete(id); renderChants(); });
  } else {
    OPEN.add(id); JUST = "row:" + id; renderChants(); slideOpen();
  }
}
function cardPanels(id) { return [...document.querySelectorAll("#card-" + CSS.escape(id) + " .edit")]; }
function shutPanel(id, change) {
  document.querySelectorAll(`#card-${CSS.escape(id)} .act.on`).forEach(button => button.classList.remove("on"));
  slideShut(cardPanels(id), () => { change(); refreshCard(id); });
}
function toggleEdit(id) {
  if (openEdits.has(id)) return closeEdit(id);
  detailsOpen.delete(id); openEdits.add(id); JUST = "edit:" + id; refreshCard(id);
}
function openEdit(id) { if (!openEdits.has(id)) toggleEdit(id); }
function closeEdit(id) { shutPanel(id, () => openEdits.delete(id)); }
function toggleMood(id, tag) {
  const moods = val(CHANTS[id], "mood").slice(), i = moods.indexOf(tag);
  if (i >= 0) moods.splice(i, 1); else moods.push(tag);
  setEdit(id, "mood", moods); refreshCard(id);
}
function refreshCard(id) {
  const just = JUST;
  document.querySelectorAll("#card-" + CSS.escape(id)).forEach(element => {
    JUST = just;
    element.outerHTML = chantCard(CHANTS[id], {editing: openEdits.has(id)}).replace('class="card opening"', 'class="card "');
  });
  slideOpen();
}
function showUses(id) {
  const rows = (usedBy[id] || []).slice().sort((a, b) => a.date < b.date ? 1 : -1);
  $("#dlgbody").innerHTML = `<h2 style="font-weight:normal">${esc(id)}: every use</h2><table class="hist">${rows.map(use =>
    `<tr><td>${esc(use.date)}</td><td>${esc(textTitle[use.text] || use.text)} ${esc(use.verses)}</td><td class="hint">${esc(use.note)}</td></tr>`).join("")}</table>`;
  dlg.showModal();
}
function showChant(id) { $("#dlgbody").innerHTML = chantCard(CHANTS[id], {editing: openEdits.has(id)}); dlg.showModal(); }

// ---------- keys ----------
// semitones above C of a letter and its accidental (# or ♯ a sharp, b or ♭ a flat): Cb is -1, B# 12
const LETTER_SEMITONES = {C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11};
const semitonesOf = (letter, accidental) => LETTER_SEMITONES[letter] + (/[#♯]/.test(accidental) ? 1 : /[b♭]/.test(accidental) ? -1 : 0);
// a key's tonic as the catalog writes it ("Bb", "F#") -> its pitch class, 0-11; null for anything else
const pitchClass = name => { const match = String(name || "").trim().match(/^([A-G])([#b♯♭]?)$/); return match ? (semitonesOf(match[1], match[2]) + 12) % 12 : null; };
const pretty = key => key.replace("#", "♯").replace(/([A-G])b/, "$1♭");
function tonic(chant) { return (chant.key || "").split("/")[0].trim(); }
const MODES = {mix: "mixolydian", dor: "dorian", phr: "phrygian", lyd: "lydian", aeo: "aeolian"};
// transposing: a chant moved up or down so many semitones, and how chants are named on screen
const SPELLD = {major: ["C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"],
                minor: ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "G♯", "A", "B♭", "B"]};
function keyAt(chant, shift) {
  if (!shift) return keyName(chant);
  const mode = (chant.mode || "").toLowerCase();
  const moveOne = (key, minor) => {               // 'Bb' up 2 -> 'C'
    const start = pitchClass(key); if (start == null) return null;
    const semitone = (start + shift + 120) % 12;
    return SPELLD[minor ? "minor" : "major"][semitone];
  };
  const parts = (chant.key || "").split("/");
  if (parts.length === 2 && mode === "m/m") {     // a chant in two keys: major / minor
    const major = moveOne(parts[0], false), relativeMinor = moveOne(parts[1], true);
    if (major && relativeMinor) return `${major} major / ${relativeMinor} minor`;
  }
  const minorish = ["min", "dor", "phr", "aeo"].includes(mode.slice(0, 3));
  const moved = moveOne(parts[0], minorish);
  if (!moved) return keyName(chant);
  return moved + " " + (mode.startsWith("min") ? "minor" : mode.startsWith("maj") || !mode ? "major" : MODES[mode.slice(0, 3)] || mode);
}
function shiftWords(semitones) { return semitones ? `${semitones > 0 ? "up" : "down"} ${Math.abs(semitones)}` : ""; }
function CN(id) { return (CHANTS[id] && CHANTS[id].label) || id; }
// your notes, with the chants they mention by file name (Turle-2, or an old name such as Turle-5) named as on screen
let NOTE_REFS = null;
function notesHTML(text, links = true) {
  if (!NOTE_REFS) {
    const names = Object.keys(CHANTS).concat(Object.keys(PAGE.aliases || {})).filter(n => /\d$/.test(n))   // Turle-2, not a bare surname
      .sort((a, b) => b.length - a.length);
    const escRe = n => n.replace(/[.*+?^$()|[\]\\{}]/g, "\\$&");
    NOTE_REFS = names.length ? new RegExp("(?<![\\w-])(" + names.map(escRe).join("|") + ")(?![\\w-])", "g") : null;
  }
  const html = esc(text);
  return NOTE_REFS ? html.replace(NOTE_REFS, ref => {
    const parsed = chantRef(ref), label = CN(parsed.name) + (parsed.shift ? ` (in ${keyAt(CHANTS[parsed.name], parsed.shift)})` : "");
    return links && CHANTS[parsed.name] ? `<span class="link" title="${esc(ref)}" onclick="showChant('${esc(parsed.name)}')">${esc(label)}</span>` : `<span title="${esc(ref)}">${esc(label)}</span>`;
  }) : html;
}
const notesBox = (text, links = true) => text ? `<div class="notes"><span class="nlabel">Notes</span>${notesHTML(text, links)}</div>` : "";
function chantRef(text) {           // 'Turle-2 down 2' -> {name: 'Turle-2', shift: -2}; an old name is the chant it copied
  const trimmed = String(text || "").trim(), match = trimmed.match(/^(.*?)\s+(up|down)\s+(\d+)$/i);
  let name = match ? match[1].trim() : trimmed, shift = match ? +match[3] * (match[2].toLowerCase() === "up" ? 1 : -1) : 0;
  const alias = (PAGE.aliases || {})[name];
  if (alias) { name = alias[0]; shift += alias[1]; }
  return {name, shift};
}
function chantText(text) { const ref = chantRef(text); return CHANTS[ref.name] ? CN(ref.name) + (ref.shift ? ` (in ${keyAt(CHANTS[ref.name], ref.shift)})` : "") : text; }
// single, double or quadruple (four verses to the chant)
function sdName(chant) { return chant.quad ? "quadruple" : chant.double ? "double" : "single"; }
function sdCode(chant) { return chant.quad ? "q" : chant.double ? "d" : "s"; }
function keyName(chant) {
  const key = chant.key || "", mode = (chant.mode || "").toLowerCase();
  if (key.includes("/") && mode === "m/m") { const [majorKey, minorKey] = key.split("/"); return `${pretty(majorKey.trim())} major / ${pretty(minorKey.trim())} minor`; }
  return pretty(tonic(chant)) + " " + (MODES[mode.slice(0, 3)] || mode);
}
function keyRank(chant, fifths) {
  const pitch = pitchClass(tonic(chant)) ?? 99;
  const minor = /^min/i.test(chant.mode || ""), modal = !/^(maj|min)/i.test(chant.mode || "");
  // circle of fifths: C G D A E B F♯ D♭ A♭ E♭ B♭ F; minor keys sit with their relative major
  const pos = fifths ? (((minor ? (pitch + 3) % 12 : pitch) * 7) % 12) : pitch;
  return pos * 10 + (minor ? 1 : modal ? 2 : 0);
}
const KEYS_PRESENT = [...new Set(PAGE.chants.slice().sort((a, b) => keyRank(a, false) - keyRank(b, false)).map(keyName))];

// ---------- sorting: several levels, "sort by …, then by …", each ascending or descending ----------
// a composer's years as the catalog gives them: '1768-1814', 'c. 1664-1717', '1770/1-1833', 'b. 1934', '?-1682', '1835-?'
function lifeYears(chant) {
  const [birth, death] = String(chant.years || "").split(/\s*[-–]\s*/), year = part => { const match = String(part || "").match(/\d{3,4}/); return match ? +match[0] : null; };
  return {born: year(birth), died: year(death)};
}
const born = chant => lifeYears(chant).born;
// a period of English church music, placed by when the composer was writing: about 30 years after birth, or else
// 20 years before death. Plainsong tones and traditional chants with no composer come first.
const PERIODS = [[1603, "Tudor (to 1603)"], [1660, "Jacobean and Commonwealth (1603–1660)"], [1714, "Restoration (1660–1714)"],
  [1837, "Georgian (1714–1837)"], [1901, "Victorian (1837–1901)"], [1945, "Early 20th century (1901–1945)"], [Infinity, "Since 1945"]];
const traditional = chant => /\b(tone|tonus)\b|\bchant$/i.test(chant.composer || "");     // Tonus Peregrinus, Parisian Tone, Cambridge Chant
function active(chant) {
  if (traditional(chant)) return 0;
  const {born: birth, died: death} = lifeYears(chant);
  return birth ? birth + 30 : death ? death - 20 : null;
}
const periodName = chant => { const activeYear = active(chant); return activeYear === 0 ? "Plainsong and traditional" : activeYear == null ? "Dates unknown" : PERIODS.find(([end]) => activeYear < end)[1]; };
function topNote(chant) {                                   // the soprano's highest note, as a MIDI number
  const n = String([].concat(chant.range || []).slice(-1)[0] || "").split(/[–-]/).pop().trim().match(/^([A-G])([#♯b♭]?)(-?\d)$/);
  return n ? 12 * (+n[3] + 1) + semitonesOf(n[1], n[2]) : null;
}
// pins: a heart for a favorite (the stars are the rating), a pushpin for one to try, ⚑ one to check (a doubt about a
// note); kept with the ratings in
// chant_notes.csv. Each is hollow when off and filled when on, drawn in the text's color.
const pushpin = filled => `<svg class="pinicon" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6l-1 6 3 3v2H7v-2l3-3z" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 14v7" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
const heart = filled => `<svg class="pinicon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7.5-4.6-7.5-10A4.2 4.2 0 0 1 12 7.4 4.2 4.2 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10z" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>`;
const PINS = [["favorite", heart(true), heart(false), "favorite"], ["to try", pushpin(true), pushpin(false), "to try"], ["to check", "⚑", "⚐", "to check"]];
const pinMarks = chant => PINS.filter(([pin]) => pinned(chant, pin)).map(([, on]) => on).join(" ");
const pinned = (chant, pin) => (val(chant, "pins") || []).includes(pin);
function togglePin(id, pin) {
  const cur = val(CHANTS[id], "pins") || [];
  setEdit(id, "pins", cur.includes(pin) ? cur.filter(x => x !== pin) : PINS.map(x => x[0]).filter(x => x === pin || cur.includes(x)));
  document.querySelectorAll(`[data-pins="${CSS.escape(id)}"]`).forEach(element => element.outerHTML = pinButtons(CHANTS[id]));
  if (!$("#tab-chants").hidden && !CHANT_VIEW.tones) renderChants();          // the marks in its row
}
function pinButtons(chant) {
  return `<span data-pins="${esc(chant.id)}" style="float:right;margin-right:6px">${PINS.map(([pin, on, off, label]) =>
    `<button class="small pin ${pinned(chant, pin) ? "on" : ""}" title="${pinned(chant, pin) ? "remove from " : "mark as "}${label}" onclick="togglePin('${esc(chant.id)}','${pin}')">${pinned(chant, pin) ? on : off}${pinned(chant, pin) ? " " + label : ""}</button>`).join(" ")}</span>`;
}
// where a chant comes from, short enough for a column: 'ACP 074', 'New Cathedral no. 12' (1909); the whole Source in the tooltip
const srcShort = chant => { const source = chant.source || "", match = source.match(/New Cathedral Psalter.*?no\.\s*(\d+)/i); return match ? "New Cathedral no. " + match[1] : source; };
// the book a chant comes from, for the Source filter and the headings when sorted by source
const SOURCE_GROUPS = ["The Anglican Chant Psalter (1987)", "The New Cathedral Psalter Chants (1909)", "Other sources", "Source not given"];
const srcGroup = chant => SOURCE_GROUPS[/^ACP/.test(chant.source || "") ? 0 : /New Cathedral/i.test(chant.source || "") ? 1 : chant.source ? 2 : 3];
const SOURCES_PRESENT = SOURCE_GROUPS.filter(group => PAGE.chants.some(chant => srcGroup(chant) === group));
const pinFilter = (chant, want) => !want || pinned(chant, want);
const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
const modeRank = chant => /^maj/i.test(chant.mode || "") ? 0 : /^min/i.test(chant.mode || "") ? 1 : 2;
// each field: its label, its usual direction (1 ascending, -1 descending), the value to sort on, and,
// for some, a heading to group by when it's the first level. x is the picker's match (its score).
const SORT_FIELDS = {
  match:    {label: "best match", dir: -1, val: (chant, x) => x ? x.s : 0, picker: true},
  composer: {label: "composer", dir: 1, val: chant => (chant.composer || chant.id).toLowerCase()},
  period:   {label: "period (Tudor, Georgian, Victorian …)", dir: 1, val: active, head: periodName},
  born:     {label: "composer's birth year", dir: 1, val: born, head: chant => born(chant) ? `Born in the ${ordinal(Math.floor((born(chant) - 1) / 100) + 1)} century` : "Birth year unknown"},
  mode:     {label: "major / minor", dir: 1, val: modeRank, head: chant => ["Major", "Minor", "Modal and other"][modeRank(chant)]},
  key:      {label: "key (C, D♭, D …)", dir: 1, val: chant => keyRank(chant, false), head: chant => keyName(chant)},
  fifths:   {label: "key (circle of fifths)", dir: 1, val: chant => keyRank(chant, true), head: chant => keyName(chant)},
  sd:       {label: "single / double / quadruple", dir: 1, val: chant => chant.quad ? 2 : chant.double ? 1 : 0, head: chant => sdName(chant)[0].toUpperCase() + sdName(chant).slice(1) + " chants"},
  rating:   {label: "rating", dir: -1, val: chant => val(chant, "rating") || null},
  pinned:   {label: "pinned first (favorites, to try, to check)", dir: 1, val: chant => pinned(chant, "favorite") ? 0 : pinned(chant, "to try") ? 1 : pinned(chant, "to check") ? 2 : null,
             head: chant => pinned(chant, "favorite") ? "Favorites" : pinned(chant, "to try") ? "To try" : pinned(chant, "to check") ? "To check" : "The rest"},
  source:   {label: "source", dir: 1, val: chant => srcShort(chant).toLowerCase().replace(/\d+/g, n => n.padStart(4, "0")) || null,
             head: srcGroup},
  stale:    {label: "last used", dir: 1, val: chant => lastUsed(chant.id)},
  used:     {label: "times used", dir: -1, val: chant => (usedBy[chant.id] || []).length},
  range:    {label: "highest soprano note", dir: 1, val: topNote},
};
function sortLevels(name, fallback) {
  try { const saved = JSON.parse(localStorage.getItem("precentor-sort-" + name)); if (Array.isArray(saved) && saved.length && saved.every(level => SORT_FIELDS[level.f])) return saved; } catch (error) {}
  return fallback;
}
function sortCompare(levels, chantOf) {
  return (a, b) => {
    for (const level of levels) {
      const field = SORT_FIELDS[level.f], valueA = field.val(chantOf(a), a), valueB = field.val(chantOf(b), b);
      if (valueA === valueB) continue;
      if (valueA == null || valueA === "") return 1;           // unknown last, whichever way
      if (valueB == null || valueB === "") return -1;
      return (valueA < valueB ? -1 : 1) * level.d;
    }
    // a tie (the same composer, say) goes by the name on screen: Alcock in A♭, in B♭ (1), in B♭ (2), in E♭ …
    const chantA = chantOf(a), chantB = chantOf(b);
    return CN(chantA.id).localeCompare(CN(chantB.id), undefined, {numeric: true}) || chantA.id.localeCompare(chantB.id, undefined, {numeric: true});
  };
}
// the control: one row per level; view is "chants" or "picker"
const SORTS = {};
function sortControl(view, picker) {
  const levels = SORTS[view].levels;
  const opts = sel => Object.entries(SORT_FIELDS).filter(([key, field]) => picker || !field.picker)
    .map(([key, field]) => `<option value="${key}" ${key === sel ? "selected" : ""}>${esc(field.label)}</option>`).join("");
  return `<div class="sortlevels">${levels.map((level, i) => `<div class="row" style="gap:4px;margin-bottom:4px;flex-wrap:nowrap">
      <span class="hint" style="width:52px;flex:none">${i ? "then by" : "sort by"}</span>
      <select onchange="sortSet('${view}', ${i}, this.value)" style="min-width:0;flex:1">${opts(level.f)}</select>
      <button class="small" title="${level.d > 0 ? "ascending: click for descending" : "descending: click for ascending"}" onclick="sortDir('${view}', ${i})">${level.d > 0 ? "↑" : "↓"}</button>
      ${i ? `<span class="link" title="remove" onclick="sortDel('${view}', ${i})">✕</span>` : ""}</div>`).join("")}
    ${levels.length < 5 ? `<span class="link hint" onclick="sortAdd('${view}')">+ then by</span>` : ""}</div>`;
}
function sortChanged(view) {
  try { localStorage.setItem("precentor-sort-" + view, JSON.stringify(SORTS[view].levels)); } catch (error) {}
  SORTS[view].render();
}
function sortSet(view, i, field) { SORTS[view].levels[i] = {f: field, d: SORT_FIELDS[field].dir}; sortChanged(view); }
function sortDir(view, i) { SORTS[view].levels[i].d *= -1; sortChanged(view); }
function sortDel(view, i) { SORTS[view].levels.splice(i, 1); sortChanged(view); }
// a column heading in the Chants list, as in a spreadsheet: sort by it; again, the other way round. The sort
// levels underneath stay, after it.
function colSort(field) {
  const current = SORTS.chants.levels;
  if (current[0].f === field) current[0].d *= -1;
  else SORTS.chants.levels = [{f: field, d: SORT_FIELDS[field].dir}].concat(current.filter(level => level.f !== field)).slice(0, 5);
  sortChanged("chants");
}
function sortAdd(view) {
  const used = new Set(SORTS[view].levels.map(level => level.f));
  const field = ["mode", "key", "born", "composer", "rating"].find(candidate => !used.has(candidate)) || "composer";
  SORTS[view].levels.push({f: field, d: SORT_FIELDS[field].dir}); sortChanged(view);
}

// ---------- chants tab ----------
const CHANT_FILTER = {moods: new Set(), mode: "", sd: "", key: "", src: "", minRating: 0, q: "", pin: ""};
SORTS.chants = {levels: sortLevels("chants", [{f: "composer", d: 1}]), render: () => { $("#sortbox").innerHTML = sortControl("chants", false); renderChants(); }};
function renderChantsShell() {
  $("#tab-chants").innerHTML = `${layoutOpen("chants")}
    <input type="search" id="q" placeholder="Composer or chant" class="paneq">
    <h3>Mood</h3>${PAGE.vocabulary.map(group => `<div class="row" style="margin-bottom:5px">${group.tags.map(tag =>
      `<button class="chip g-${esc(group.group)}" data-mood="${esc(tag)}">${esc(tag)}</button>`).join("")}</div>`).join("")}
    <h3>Pinned</h3><select id="pinf"><option value="">all chants</option><option value="favorite">favorites</option><option value="to try">to try</option><option value="to check">to check</option></select>
    <h3>Mode</h3><select id="mode"><option value="">any</option><option>Major</option><option>Minor</option><option value="other">modal / other</option></select>
    <h3>Key</h3><select id="keyf"><option value="">any</option>${KEYS_PRESENT.map(key => `<option>${esc(key)}</option>`).join("")}</select>
    <h3>Source</h3><select id="srcf"><option value="">any</option>${SOURCES_PRESENT.map(group => `<option value="${esc(group)}">${esc(group.replace(/^The /, "").replace(" Chants", "").replace(/^[OS]/, x => x.toLowerCase()))}</option>`).join("")}</select>
    <h3>Single, double, or quadruple</h3><select id="sd"><option value="">any</option><option value="s">single</option><option value="d">double</option><option value="q">quadruple</option></select>
    <h3>Rating at least</h3><select id="rating"><option value="0">any</option>${[1, 2, 3, 4, 5].map(n => `<option>${n}</option>`).join("")}</select>
    <h3>Sort</h3><div id="sortbox">${sortControl("chants", false)}</div>
  </aside><div>
    <div class="seg" style="max-width:440px;margin-bottom:10px"><button class="${CHANT_VIEW.tones ? "" : "on"}" onclick="CHANT_VIEW.tones=false; renderChantsShell(); renderChants()">Anglican chants</button><button class="${CHANT_VIEW.tones ? "on" : ""}" onclick="CHANT_VIEW.tones=true; renderChantsShell(); renderChants()">Plainchant psalm tones</button></div>
    ${SERVER && !CHANT_VIEW.tones ? '<p style="margin:0 0 8px"><span class="link" onclick="newChant()">+ New chant</span></p>' : ""}
    <p class="count" id="ccount"></p><div id="clist"></div></div></div>`;
  if (CHANT_VIEW.tones) { $("#tab-chants aside").style.display = "none"; $("#tab-chants .layout").style.gridTemplateColumns = "1fr"; }
  // the controls show the filters still in force (after the tones and back)
  $("#q").value = CHANT_FILTER.q; $("#pinf").value = CHANT_FILTER.pin || ""; $("#mode").value = CHANT_FILTER.mode || "";
  $("#sd").value = CHANT_FILTER.sd || ""; $("#keyf").value = CHANT_FILTER.key || ""; $("#srcf").value = CHANT_FILTER.src || ""; $("#rating").value = String(CHANT_FILTER.minRating || 0);
  document.querySelectorAll("[data-mood]").forEach(button => button.classList.toggle("on", CHANT_FILTER.moods.has(button.dataset.mood)));
  $("#q").oninput = event => { CHANT_FILTER.q = event.target.value.toLowerCase(); renderChants(); };
  document.querySelectorAll("[data-mood]").forEach(button => button.onclick = () => {
    const tag = button.dataset.mood; CHANT_FILTER.moods.has(tag) ? CHANT_FILTER.moods.delete(tag) : CHANT_FILTER.moods.add(tag); button.classList.toggle("on"); renderChants(); });
  $("#pinf").onchange = event => { CHANT_FILTER.pin = event.target.value; renderChants(); };
  $("#mode").onchange = event => { CHANT_FILTER.mode = event.target.value; renderChants(); };
  $("#sd").onchange = event => { CHANT_FILTER.sd = event.target.value; renderChants(); };
  $("#keyf").onchange = event => { CHANT_FILTER.key = event.target.value; renderChants(); };
  $("#srcf").onchange = event => { CHANT_FILTER.src = event.target.value; renderChants(); };
  $("#rating").onchange = event => { CHANT_FILTER.minRating = +event.target.value; renderChants(); };
}
const CHANT_VIEW = {tones: false, mode: 0};
function renderTones() {
  const groups = PAGE.toneGroups || [], ends = {}; (PAGE.tones || []).forEach(ending => ends[ending.name] = ending);
  const shown = groups.filter(group => !CHANT_VIEW.mode || (CHANT_VIEW.mode === -1 ? group.mode === 0 : group.mode === CHANT_VIEW.mode));
  const modes = [...new Set(groups.map(group => group.mode))];
  $("#ccount").innerHTML = `${groups.filter(group => group.mode).length} tones with ${(PAGE.tones || []).length - 1} endings, and the tonus peregrinus, from the Liber usualis · mode: ` +
    [0].concat(modes.filter(mode => mode)).map(mode => `<span class="link" style="${CHANT_VIEW.mode === mode ? "font-weight:bold" : ""}" onclick="CHANT_VIEW.mode=${mode}; renderChants()">${mode ? ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII"][mode] : "all"}</span>`).join(" · ") +
    (modes.includes(0) ? ` · <span class="link" style="${CHANT_VIEW.mode === -1 ? "font-weight:bold" : ""}" onclick="CHANT_VIEW.mode=-1; renderChants()">peregrinus</span>` : "");
  $("#clist").innerHTML = `<p class="hint" style="margin:0 0 10px">Each tone is printed as sung: the intonation (first verse only), the reciting note, and the mediant cadence; then the reciting note and an ending. A tone's endings all share its first half, so pick whichever ending you like: the Liber chooses one to lead back into an antiphon, and without an antiphon the choice is yours. Notes in brackets are added or left out as the words need; ´ marks the notes that take an accented syllable. In the psalm builder, type <i>tone 1g2</i> in a chant box, or choose a tone and then its ending.</p>` +
    shown.map(group => `<div class="card">
      <h3 style="font-weight:normal;margin:0">${esc(group.label)}</h3>
      <div class="hint" style="margin:2px 0 6px">${esc(group.character)}${group.mode ? " · the spirit of the mode" : ""}</div>
      ${group.img ? `<div class="hint">First half (intonation, reciting note, mediant):</div><img src="notation/${encodeURIComponent(group.img)}" alt="${esc(group.label)}" style="max-width:100%;max-height:80px">` : ""}
      ${group.mode ? `<div class="hint" style="margin-top:6px">${group.endings.length > 1 ? group.endings.length + " endings" : "Its ending"}:</div>` : ""}
      <div class="endings">${group.endings.map(n => ends[n]).map(ending => `<div class="ending">
        <div><b style="font-weight:normal">${ending.ending && group.mode ? "Ending " + esc(ending.ending) : esc(group.label)}</b> <span class="hint">· tone ${esc(ending.name)}</span></div>
        ${ending.img ? `<img src="notation/${encodeURIComponent(ending.img)}" alt="${esc(ending.label)}">` : ""}
        <div><button class="small play" onclick="playTone('${esc(ending.name)}', this)">▶ Play</button>
          <span class="link" onclick="useInBuilder('tone ${esc(ending.name)}')">Use</span>${toneUses(ending)}</div></div>`).join("")}</div></div>`).join("");
}
function toneUses(tone) {
  const want = tone.name.toLowerCase().replace(/\W/g, "");
  const roman = tone.label.replace(/^Tone /, "").toLowerCase().replace(/\W/g, "");
  const uses = PAGE.history.filter(use => /^tone/i.test(use.chant || "") && [want, roman].includes(String(use.chant).replace(/^tone[:\s]*/i, "").toLowerCase().replace(/\W/g, "")));
  return uses.length ? ` <span class="hint">· used ${uses.length}×, last ${esc(uses.map(use => use.date).sort().pop())}</span>` : "";
}
function renderChants() {
  if (CHANT_VIEW.tones) { renderTones(); return; }
  let list = PAGE.chants.filter(chant => {
    const mood = val(chant, "mood"), rating = val(chant, "rating") || 0;
    if (CHANT_FILTER.q && !(chant.id + " " + chant.composer + " " + chant.label + " " + (chant.source || "")).toLowerCase().includes(CHANT_FILTER.q)) return false;
    if (CHANT_FILTER.moods.size && ![...CHANT_FILTER.moods].some(tag => mood.includes(tag))) return false;
    if (!pinFilter(chant, CHANT_FILTER.pin)) return false;
    if (CHANT_FILTER.mode === "other" ? ["Major", "Minor"].includes(chant.mode) : CHANT_FILTER.mode && chant.mode !== CHANT_FILTER.mode) return false;
    if (CHANT_FILTER.sd && CHANT_FILTER.sd !== sdCode(chant)) return false;
    if (CHANT_FILTER.key && keyName(chant) !== CHANT_FILTER.key) return false;
    if (CHANT_FILTER.src && srcGroup(chant) !== CHANT_FILTER.src) return false;
    if (rating < CHANT_FILTER.minRating) return false;
    return true;
  });
  const levels = SORTS.chants.levels;
  list.sort(sortCompare(levels, chant => chant));
  const tagged = PAGE.chants.filter(chant => val(chant, "mood").length).length;
  $("#ccount").textContent = `${list.length} of ${PAGE.chants.length} chants · ${tagged} have mood tags`;
  let prevKey = null;
  const heading = SORT_FIELDS[levels[0].f].head;
  const first = SORTS.chants.levels[0];
  const col = (field, label, cls = "") => `<span class="meta sortable ${cls} ${first.f === field ? "on" : ""}" title="Sort by ${esc(SORT_FIELDS[field].label)} (click again to reverse)" onclick="colSort('${field}')">${label}${first.f === field ? (first.d > 0 ? " ▲" : " ▼") : ""}</span>`;
  $("#clist").innerHTML = `<div class="clist"><div class="crow head">${col("composer", "Chant")}${col("key", "Key")}${col("sd", "Type")}<span class="meta mo">Moods</span>${col("rating", "Rating")}${col("stale", "Last sung")}${col("source", "Source", "src")}</div>` + list.map(chant => {
    let head = "";
    if (heading) {
      const groupHeading = heading(chant);
      if (groupHeading !== prevKey) head = `<h3 class="grp">${esc(groupHeading)}</h3>`;
      prevKey = groupHeading;
    }
    const open = OPEN.has(chant.id);
    return head + `<div class="crow ${open ? "open" : ""} ${JUST === "row:" + chant.id ? "just" : ""}" data-id="${esc(chant.id)}" onclick="toggleRow('${esc(chant.id)}')" title="${open ? "Close" : "Open"} ${esc(CN(chant.id))}"><span class="nm"><span class="caret">▸</span>${pinMarks(chant) ? pinMarks(chant) + " " : ""}${esc(CN(chant.id))}</span>
      <span class="meta">${esc(keyName(chant))}</span><span class="meta">${sdName(chant)}</span><span class="mo">${val(chant, "mood").map(tag => chip(tag)).join(" ")}</span><span>${stars(val(chant, "rating"))}</span>
      <span class="meta">${esc(lastUsed(chant.id) || "never")}</span><span class="meta src" title="${esc(chant.source || "")}">${esc(srcShort(chant))}</span></div>`
      + (open ? chantCard(chant, {editing: openEdits.has(chant.id)}) : "");
  }).join("") + `</div>`;
}

// ---------- matching ----------
function score(textTags, chantTags) {
  if (!textTags.length || !chantTags.length) return {s: 0, hits: []};
  let points = 0; const hits = [];
  textTags.forEach((tag, i) => {
    const weight = i === 0 ? 1.0 : 0.75;            // the first tag is the main character
    if (chantTags.includes(tag)) { points += weight; hits.push(tag); }
    else if (chantTags.some(chantTag => GROUP[chantTag] && GROUP[chantTag] === GROUP[tag])) points += 0.4 * weight;
  });
  return {s: points / textTags.length, hits};
}
function suggestions(sec) {
  return PAGE.chants.map(chant => ({c: chant, ...score(sec.mood, val(chant, "mood"))}))
    .filter(x => x.s > 0)
    .sort((a, b) => b.s - a.s || (val(b.c, "rating") || 0) - (val(a.c, "rating") || 0) || lastUsed(a.c.id).localeCompare(lastUsed(b.c.id)))
    .slice(0, 10);
}
