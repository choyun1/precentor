// ---------- chant card ----------
function stars(r) { return r == null ? "" : `<span class="stars" title="your rating">${"★".repeat(r)}${"☆".repeat(Math.max(0, 5 - r))}</span>`; }
function chantCard(c, opts = {}) {
  const mood = val(c, "mood"), uses = usedBy[c.id] || [];
  const last = uses.length ? uses.slice().sort((a, b) => a.date < b.date ? 1 : -1)[0] : null;
  const usedTxt = uses.length ? `Used ${uses.length}× · last ${last.date} (${esc(textTitle[last.text] || last.text)}${last.verses ? " " + last.verses : ""})` : "Not used yet";
  const editing = opts.editing, details = !editing && detailsOpen.has(c.id);
  let panel = editing ? editBox(c) : details ? detailsBox(c) : "";
  if (panel && JUST === (editing ? "edit:" : "details:") + c.id) panel = panel.replace('class="edit"', 'class="edit opening"');
  return `<div class="card ${JUST === "row:" + c.id ? "opening" : ""}" id="card-${esc(c.id)}">
    <button class="small play" onclick="play('${esc(c.id)}', this)">▶ Play</button>${pinButtons(c)}
    <h2>${esc(CN(c.id))}</h2><span class="who">${esc(c.id)} · ${esc(c.composer)}${c.years ? " (" + esc(c.years) + ")" : ""}</span>
    <div class="facts"><b>${esc(keyName(c))}</b> · ${sdName(c)}
      ${c.range ? " · soprano " + esc(c.range.join("–")) : ""} ${c.acp ? " · ACP sets it to Ps " + esc(c.acp) : ""} ${stars(val(c, "rating"))}</div>
    <div class="moodrow">${mood.length ? mood.map(t => chip(t)).join("") : '<span class="hint">no mood tags yet</span>'}</div>
    ${c.img ? `<div class="notation"><img loading="lazy" src="${esc(chantImg(c))}" alt="${esc(c.id)}"></div>` : ""}
    ${notesBox(val(c, "notes"))}
    <div class="used">${usedTxt} ${uses.length > 1 ? `<span class="link" onclick="showUses('${esc(c.id)}')">all</span>` : ""}</div>
    ${actionRow(c, editing, details)}${panel}
  </div>`;
}
// what can be done with a chant: two panels that open in the card (▸/▾), a window (…), and the planner (→)
function actionRow(c, editing, details) {
  const id = esc(c.id), panel = (on, label, fn) =>
    `<button class="act ${on ? "on" : ""}" aria-expanded="${on}" onclick="${fn}('${id}')"><span class="caret">▸</span>${label}</button>`;
  return `<div class="actions">${panel(editing, "Edit mood, rating, notes", "toggleEdit")}
    ${SERVER ? panel(details, "Edit details", "toggleDetails") + `<button class="act" title="Opens the music editor" onclick="editMusic('${id}')">Edit music…</button>` : ""}
    <button class="act" onclick="dlg.close(); useInBuilder('${id}')">Use in the Service planner →</button></div>`;
}
function editBox(c) {
  const mood = val(c, "mood"), r = val(c, "rating");
  return `<div class="edit">
    ${PAGE.vocabulary.map(g => `<div class="moodpick">${g.tags.map(t => `<button class="chip g-${esc(g.group)} ${mood.includes(t) ? "on" : ""}" onclick="toggleMood('${esc(c.id)}','${esc(t)}')">${esc(t)}</button>`).join("")}</div>`).join("")}
    <div class="rate">Rating: ${starPicker(c.id, r)}</div>
    <textarea placeholder="Notes on its character" onchange="setEdit('${esc(c.id)}','notes', this.value)">${esc(val(c, "notes"))}</textarea>
    <p style="margin:8px 0 0"><button class="small" onclick="closeEdit('${esc(c.id)}')">Done</button></p>
  </div>`;
}
// click a star to rate 1–5; click the lit one again (or "clear") to take the rating off
function starPicker(id, r) {
  const q = esc(id);
  return `<span class="starpick" role="group" aria-label="Rating">${[1, 2, 3, 4, 5].map(n =>
    `<button type="button" class="star ${r >= n ? "on" : ""}" data-n="${n}" aria-pressed="${r === n}"
      aria-label="${n} star${n > 1 ? "s" : ""}" title="${r === n ? "Clear the rating" : n + " star" + (n > 1 ? "s" : "")}"
      onclick="rate('${q}', ${n})">★</button>`).join("")}</span>${r ? ` <span class="link" role="button" tabindex="0"
      onclick="rate('${q}', null)" onkeydown="if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); rate('${q}', null); }">clear</span>` : ""}`;
}
function rate(id, n) {
  if (n != null && val(CHANTS[id], "rating") === n) n = null;
  setEdit(id, "rating", n);
  refreshCard(id);
  const b = document.querySelector(`#card-${CSS.escape(id)} .starpick .star[data-n="${n || 1}"]`);
  if (b) b.focus();                   // the card was redrawn: keep the keyboard where it was
}
const openEdits = new Set();
const OPEN = new Set();               // chants opened in the Chants list

// opening and closing, with a slide (none if the system asks for less motion)
let JUST = "";                        // what was just opened ("row:Turle-2", "edit:…", "details:…"): it slides open
const STILL = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
function slideOpen() {                // after drawing: whatever was just opened grows to its height
  document.querySelectorAll(".opening").forEach(el => {
    el.classList.remove("opening");
    if (STILL() || !el.animate) return;
    el.animate([{height: "0px", opacity: 0, overflow: "hidden"}, {height: el.scrollHeight + "px", opacity: 1, overflow: "hidden"}],
               {duration: 180, easing: "ease-out"});
  });
  JUST = "";
}
function slideShut(els, then) {       // shrink these away, then redraw (then)
  els = els.filter(Boolean);
  if (!els.length || STILL() || !els[0].animate) return then();
  let done = false;
  const go = () => { if (!done) { done = true; then(); } };
  els.forEach(el => el.animate([{height: el.offsetHeight + "px", opacity: 1, overflow: "hidden"}, {height: "0px", opacity: 0, overflow: "hidden"}],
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
  document.querySelectorAll(`#card-${CSS.escape(id)} .act.on`).forEach(b => b.classList.remove("on"));
  slideShut(cardPanels(id), () => { change(); refreshCard(id); });
}
function toggleEdit(id) {
  if (openEdits.has(id)) return closeEdit(id);
  detailsOpen.delete(id); openEdits.add(id); JUST = "edit:" + id; refreshCard(id);
}
function openEdit(id) { if (!openEdits.has(id)) toggleEdit(id); }
function closeEdit(id) { shutPanel(id, () => openEdits.delete(id)); }
function toggleMood(id, t) {
  const m = val(CHANTS[id], "mood").slice(), i = m.indexOf(t);
  if (i >= 0) m.splice(i, 1); else m.push(t);
  setEdit(id, "mood", m); refreshCard(id);
}
function refreshCard(id) {
  const just = JUST;
  document.querySelectorAll("#card-" + CSS.escape(id)).forEach(el => {
    JUST = just;
    el.outerHTML = chantCard(CHANTS[id], {editing: openEdits.has(id)}).replace('class="card opening"', 'class="card "');
  });
  slideOpen();
}
function showUses(id) {
  const rows = (usedBy[id] || []).slice().sort((a, b) => a.date < b.date ? 1 : -1);
  $("#dlgbody").innerHTML = `<h2 style="font-weight:normal">${esc(id)}: every use</h2><table class="hist">${rows.map(h =>
    `<tr><td>${esc(h.date)}</td><td>${esc(textTitle[h.text] || h.text)} ${esc(h.verses)}</td><td class="hint">${esc(h.note)}</td></tr>`).join("")}</table>`;
  dlg.showModal();
}
function showChant(id) { $("#dlgbody").innerHTML = chantCard(CHANTS[id], {editing: openEdits.has(id)}); dlg.showModal(); }

// ---------- keys ----------
// semitones above C of a letter and its accidental (# or ♯ a sharp, b or ♭ a flat): Cb is -1, B# 12
const LETTER_SEMITONES = {C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11};
const semitonesOf = (letter, accidental) => LETTER_SEMITONES[letter] + (/[#♯]/.test(accidental) ? 1 : /[b♭]/.test(accidental) ? -1 : 0);
// a key's tonic as the catalog writes it ("Bb", "F#") -> its pitch class, 0-11; null for anything else
const pitchClass = name => { const m = String(name || "").trim().match(/^([A-G])([#b♯♭]?)$/); return m ? (semitonesOf(m[1], m[2]) + 12) % 12 : null; };
const pretty = k => k.replace("#", "♯").replace(/([A-G])b/, "$1♭");
function tonic(c) { return (c.key || "").split("/")[0].trim(); }
const MODES = {mix: "mixolydian", dor: "dorian", phr: "phrygian", lyd: "lydian", aeo: "aeolian"};
// transposing: a chant moved up or down so many semitones, and how chants are named on screen
const SPELLD = {major: ["C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"],
                minor: ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "G♯", "A", "B♭", "B"]};
function keyAt(c, shift) {
  if (!shift) return keyName(c);
  const m0 = (c.mode || "").toLowerCase();
  const moveOne = (k, minor) => {               // 'Bb' up 2 -> 'C'
    const start = pitchClass(k); if (start == null) return null;
    const pc = (start + shift + 120) % 12;
    return SPELLD[minor ? "minor" : "major"][pc];
  };
  const parts = (c.key || "").split("/");
  if (parts.length === 2 && m0 === "m/m") {     // a chant in two keys: major / minor
    const a = moveOne(parts[0], false), b = moveOne(parts[1], true);
    if (a && b) return `${a} major / ${b} minor`;
  }
  const minorish = ["min", "dor", "phr", "aeo"].includes(m0.slice(0, 3));
  const t = moveOne(parts[0], minorish);
  if (!t) return keyName(c);
  return t + " " + (m0.startsWith("min") ? "minor" : m0.startsWith("maj") || !m0 ? "major" : MODES[m0.slice(0, 3)] || m0);
}
function shiftWords(s) { return s ? `${s > 0 ? "up" : "down"} ${Math.abs(s)}` : ""; }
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
  return NOTE_REFS ? html.replace(NOTE_REFS, m => {
    const r = chantRef(m), label = CN(r.name) + (r.shift ? ` (in ${keyAt(CHANTS[r.name], r.shift)})` : "");
    return links && CHANTS[r.name] ? `<span class="link" title="${esc(m)}" onclick="showChant('${esc(r.name)}')">${esc(label)}</span>` : `<span title="${esc(m)}">${esc(label)}</span>`;
  }) : html;
}
const notesBox = (text, links = true) => text ? `<div class="notes"><span class="nlabel">Notes</span>${notesHTML(text, links)}</div>` : "";
function chantRef(text) {           // 'Turle-2 down 2' -> {name: 'Turle-2', shift: -2}; an old name is the chant it copied
  const t = String(text || "").trim(), m = t.match(/^(.*?)\s+(up|down)\s+(\d+)$/i);
  let name = m ? m[1].trim() : t, shift = m ? +m[3] * (m[2].toLowerCase() === "up" ? 1 : -1) : 0;
  const a = (PAGE.aliases || {})[name];
  if (a) { name = a[0]; shift += a[1]; }
  return {name, shift};
}
function chantText(text) { const r = chantRef(text); return CHANTS[r.name] ? CN(r.name) + (r.shift ? ` (in ${keyAt(CHANTS[r.name], r.shift)})` : "") : text; }
// single, double or quadruple (four verses to the chant)
function sdName(c) { return c.quad ? "quadruple" : c.double ? "double" : "single"; }
function sdCode(c) { return c.quad ? "q" : c.double ? "d" : "s"; }
function keyName(c) {
  const k = c.key || "", m = (c.mode || "").toLowerCase();
  if (k.includes("/") && m === "m/m") { const [a, b] = k.split("/"); return `${pretty(a.trim())} major / ${pretty(b.trim())} minor`; }
  return pretty(tonic(c)) + " " + (MODES[m.slice(0, 3)] || m);
}
function keyRank(c, fifths) {
  const p = pitchClass(tonic(c)) ?? 99;
  const minor = /^min/i.test(c.mode || ""), modal = !/^(maj|min)/i.test(c.mode || "");
  // circle of fifths: C G D A E B F♯ D♭ A♭ E♭ B♭ F; minor keys sit with their relative major
  const pos = fifths ? (((minor ? (p + 3) % 12 : p) * 7) % 12) : p;
  return pos * 10 + (minor ? 1 : modal ? 2 : 0);
}
const KEYS_PRESENT = [...new Set(PAGE.chants.slice().sort((a, b) => keyRank(a, false) - keyRank(b, false)).map(keyName))];

// ---------- sorting: several levels, "sort by …, then by …", each ascending or descending ----------
// a composer's years as the catalog gives them: '1768-1814', 'c. 1664-1717', '1770/1-1833', 'b. 1934', '?-1682', '1835-?'
function lifeYears(c) {
  const [b, d] = String(c.years || "").split(/\s*[-–]\s*/), year = s => { const m = String(s || "").match(/\d{3,4}/); return m ? +m[0] : null; };
  return {born: year(b), died: year(d)};
}
const born = c => lifeYears(c).born;
// a period of English church music, placed by when the composer was writing: about 30 years after birth, or else
// 20 years before death. Plainsong tones and traditional chants with no composer come first.
const PERIODS = [[1603, "Tudor (to 1603)"], [1660, "Jacobean and Commonwealth (1603–1660)"], [1714, "Restoration (1660–1714)"],
  [1837, "Georgian (1714–1837)"], [1901, "Victorian (1837–1901)"], [1945, "Early 20th century (1901–1945)"], [Infinity, "Since 1945"]];
const traditional = c => /\b(tone|tonus)\b|\bchant$/i.test(c.composer || "");     // Tonus Peregrinus, Parisian Tone, Cambridge Chant
function active(c) {
  if (traditional(c)) return 0;
  const {born: b, died: d} = lifeYears(c);
  return b ? b + 30 : d ? d - 20 : null;
}
const periodName = c => { const a = active(c); return a === 0 ? "Plainsong and traditional" : a == null ? "Dates unknown" : PERIODS.find(([end]) => a < end)[1]; };
function topNote(c) {                                   // the soprano's highest note, as a MIDI number
  const n = String([].concat(c.range || []).slice(-1)[0] || "").split(/[–-]/).pop().trim().match(/^([A-G])([#♯b♭]?)(-?\d)$/);
  return n ? 12 * (+n[3] + 1) + semitonesOf(n[1], n[2]) : null;
}
// pins: a heart for a favorite (the stars are the rating), a pushpin for one to try, ⚑ one to check (a doubt about a
// note); kept with the ratings in
// chant_notes.csv. Each is hollow when off and filled when on, drawn in the text's color.
const pushpin = filled => `<svg class="pinicon" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6l-1 6 3 3v2H7v-2l3-3z" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 14v7" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
const heart = filled => `<svg class="pinicon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7.5-4.6-7.5-10A4.2 4.2 0 0 1 12 7.4 4.2 4.2 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10z" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>`;
const PINS = [["favorite", heart(true), heart(false), "favorite"], ["to try", pushpin(true), pushpin(false), "to try"], ["to check", "⚑", "⚐", "to check"]];
const pinMarks = c => PINS.filter(([p]) => pinned(c, p)).map(([, on]) => on).join(" ");
const pinned = (c, p) => (val(c, "pins") || []).includes(p);
function togglePin(id, p) {
  const cur = val(CHANTS[id], "pins") || [];
  setEdit(id, "pins", cur.includes(p) ? cur.filter(x => x !== p) : PINS.map(x => x[0]).filter(x => x === p || cur.includes(x)));
  document.querySelectorAll(`[data-pins="${CSS.escape(id)}"]`).forEach(el => el.outerHTML = pinButtons(CHANTS[id]));
  if (!$("#tab-chants").hidden && !CHANT_VIEW.tones) renderChants();          // the marks in its row
}
function pinButtons(c) {
  return `<span data-pins="${esc(c.id)}" style="float:right;margin-right:6px">${PINS.map(([p, on, off, label]) =>
    `<button class="small pin ${pinned(c, p) ? "on" : ""}" title="${pinned(c, p) ? "remove from " : "mark as "}${label}" onclick="togglePin('${esc(c.id)}','${p}')">${pinned(c, p) ? on : off}${pinned(c, p) ? " " + label : ""}</button>`).join(" ")}</span>`;
}
// where a chant comes from, short enough for a column: 'ACP 074', 'New Cathedral no. 12' (1909); the whole Source in the tooltip
const srcShort = c => { const s = c.source || "", m = s.match(/New Cathedral Psalter.*?no\.\s*(\d+)/i); return m ? "New Cathedral no. " + m[1] : s; };
// the book a chant comes from, for the Source filter and the headings when sorted by source
const SOURCE_GROUPS = ["The Anglican Chant Psalter (1987)", "The New Cathedral Psalter Chants (1909)", "Other sources", "Source not given"];
const srcGroup = c => SOURCE_GROUPS[/^ACP/.test(c.source || "") ? 0 : /New Cathedral/i.test(c.source || "") ? 1 : c.source ? 2 : 3];
const SOURCES_PRESENT = SOURCE_GROUPS.filter(g => PAGE.chants.some(c => srcGroup(c) === g));
const pinFilter = (c, want) => !want || pinned(c, want);
const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
const modeRank = c => /^maj/i.test(c.mode || "") ? 0 : /^min/i.test(c.mode || "") ? 1 : 2;
// each field: its label, its usual direction (1 ascending, -1 descending), the value to sort on, and,
// for some, a heading to group by when it's the first level. x is the picker's match (its score).
const SORT_FIELDS = {
  match:    {label: "best match", dir: -1, val: (c, x) => x ? x.s : 0, picker: true},
  composer: {label: "composer", dir: 1, val: c => (c.composer || c.id).toLowerCase()},
  period:   {label: "period (Tudor, Georgian, Victorian …)", dir: 1, val: active, head: periodName},
  born:     {label: "composer's birth year", dir: 1, val: born, head: c => born(c) ? `Born in the ${ordinal(Math.floor((born(c) - 1) / 100) + 1)} century` : "Birth year unknown"},
  mode:     {label: "major / minor", dir: 1, val: modeRank, head: c => ["Major", "Minor", "Modal and other"][modeRank(c)]},
  key:      {label: "key (C, D♭, D …)", dir: 1, val: c => keyRank(c, false), head: c => keyName(c)},
  fifths:   {label: "key (circle of fifths)", dir: 1, val: c => keyRank(c, true), head: c => keyName(c)},
  sd:       {label: "single / double / quadruple", dir: 1, val: c => c.quad ? 2 : c.double ? 1 : 0, head: c => sdName(c)[0].toUpperCase() + sdName(c).slice(1) + " chants"},
  rating:   {label: "rating", dir: -1, val: c => val(c, "rating") || null},
  pinned:   {label: "pinned first (favorites, to try, to check)", dir: 1, val: c => pinned(c, "favorite") ? 0 : pinned(c, "to try") ? 1 : pinned(c, "to check") ? 2 : null,
             head: c => pinned(c, "favorite") ? "Favorites" : pinned(c, "to try") ? "To try" : pinned(c, "to check") ? "To check" : "The rest"},
  source:   {label: "source", dir: 1, val: c => srcShort(c).toLowerCase().replace(/\d+/g, n => n.padStart(4, "0")) || null,
             head: srcGroup},
  stale:    {label: "last used", dir: 1, val: c => lastUsed(c.id)},
  used:     {label: "times used", dir: -1, val: c => (usedBy[c.id] || []).length},
  range:    {label: "highest soprano note", dir: 1, val: topNote},
};
function sortLevels(name, fallback) {
  try { const v = JSON.parse(localStorage.getItem("precentor-sort-" + name)); if (Array.isArray(v) && v.length && v.every(l => SORT_FIELDS[l.f])) return v; } catch (e) {}
  return fallback;
}
function sortCompare(levels, chantOf) {
  return (a, b) => {
    for (const l of levels) {
      const f = SORT_FIELDS[l.f], va = f.val(chantOf(a), a), vb = f.val(chantOf(b), b);
      if (va === vb) continue;
      if (va == null || va === "") return 1;           // unknown last, whichever way
      if (vb == null || vb === "") return -1;
      return (va < vb ? -1 : 1) * l.d;
    }
    // a tie (the same composer, say) goes by the name on screen: Alcock in A♭, in B♭ (1), in B♭ (2), in E♭ …
    const ca = chantOf(a), cb = chantOf(b);
    return CN(ca.id).localeCompare(CN(cb.id), undefined, {numeric: true}) || ca.id.localeCompare(cb.id, undefined, {numeric: true});
  };
}
// the control: one row per level; view is "chants" or "picker"
const SORTS = {};
function sortControl(view, picker) {
  const levels = SORTS[view].levels;
  const opts = sel => Object.entries(SORT_FIELDS).filter(([k, f]) => picker || !f.picker)
    .map(([k, f]) => `<option value="${k}" ${k === sel ? "selected" : ""}>${esc(f.label)}</option>`).join("");
  return `<div class="sortlevels">${levels.map((l, i) => `<div class="row" style="gap:4px;margin-bottom:4px;flex-wrap:nowrap">
      <span class="hint" style="width:52px;flex:none">${i ? "then by" : "sort by"}</span>
      <select onchange="sortSet('${view}', ${i}, this.value)" style="min-width:0;flex:1">${opts(l.f)}</select>
      <button class="small" title="${l.d > 0 ? "ascending: click for descending" : "descending: click for ascending"}" onclick="sortDir('${view}', ${i})">${l.d > 0 ? "↑" : "↓"}</button>
      ${i ? `<span class="link" title="remove" onclick="sortDel('${view}', ${i})">✕</span>` : ""}</div>`).join("")}
    ${levels.length < 5 ? `<span class="link hint" onclick="sortAdd('${view}')">+ then by</span>` : ""}</div>`;
}
function sortChanged(view) {
  try { localStorage.setItem("precentor-sort-" + view, JSON.stringify(SORTS[view].levels)); } catch (e) {}
  SORTS[view].render();
}
function sortSet(view, i, f) { SORTS[view].levels[i] = {f, d: SORT_FIELDS[f].dir}; sortChanged(view); }
function sortDir(view, i) { SORTS[view].levels[i].d *= -1; sortChanged(view); }
function sortDel(view, i) { SORTS[view].levels.splice(i, 1); sortChanged(view); }
// a column heading in the Chants list, as in a spreadsheet: sort by it; again, the other way round. The sort
// levels underneath stay, after it.
function colSort(f) {
  const lv = SORTS.chants.levels;
  if (lv[0].f === f) lv[0].d *= -1;
  else SORTS.chants.levels = [{f, d: SORT_FIELDS[f].dir}].concat(lv.filter(l => l.f !== f)).slice(0, 5);
  sortChanged("chants");
}
function sortAdd(view) {
  const used = new Set(SORTS[view].levels.map(l => l.f));
  const f = ["mode", "key", "born", "composer", "rating"].find(k => !used.has(k)) || "composer";
  SORTS[view].levels.push({f, d: SORT_FIELDS[f].dir}); sortChanged(view);
}

// ---------- chants tab ----------
const CHANT_FILTER = {moods: new Set(), mode: "", sd: "", key: "", src: "", minRating: 0, q: "", pin: ""};
SORTS.chants = {levels: sortLevels("chants", [{f: "composer", d: 1}]), render: () => { $("#sortbox").innerHTML = sortControl("chants", false); renderChants(); }};
function renderChantsShell() {
  $("#tab-chants").innerHTML = `${layoutOpen("chants")}
    <input type="search" id="q" placeholder="Composer or chant" class="paneq">
    <h3>Mood</h3>${PAGE.vocabulary.map(g => `<div class="row" style="margin-bottom:5px">${g.tags.map(t =>
      `<button class="chip g-${esc(g.group)}" data-mood="${esc(t)}">${esc(t)}</button>`).join("")}</div>`).join("")}
    <h3>Pinned</h3><select id="pinf"><option value="">all chants</option><option value="favorite">favorites</option><option value="to try">to try</option><option value="to check">to check</option></select>
    <h3>Mode</h3><select id="mode"><option value="">any</option><option>Major</option><option>Minor</option><option value="other">modal / other</option></select>
    <h3>Key</h3><select id="keyf"><option value="">any</option>${KEYS_PRESENT.map(k => `<option>${esc(k)}</option>`).join("")}</select>
    <h3>Source</h3><select id="srcf"><option value="">any</option>${SOURCES_PRESENT.map(g => `<option value="${esc(g)}">${esc(g.replace(/^The /, "").replace(" Chants", "").replace(/^[OS]/, x => x.toLowerCase()))}</option>`).join("")}</select>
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
  document.querySelectorAll("[data-mood]").forEach(b => b.classList.toggle("on", CHANT_FILTER.moods.has(b.dataset.mood)));
  $("#q").oninput = e => { CHANT_FILTER.q = e.target.value.toLowerCase(); renderChants(); };
  document.querySelectorAll("[data-mood]").forEach(b => b.onclick = () => {
    const t = b.dataset.mood; CHANT_FILTER.moods.has(t) ? CHANT_FILTER.moods.delete(t) : CHANT_FILTER.moods.add(t); b.classList.toggle("on"); renderChants(); });
  $("#pinf").onchange = e => { CHANT_FILTER.pin = e.target.value; renderChants(); };
  $("#mode").onchange = e => { CHANT_FILTER.mode = e.target.value; renderChants(); };
  $("#sd").onchange = e => { CHANT_FILTER.sd = e.target.value; renderChants(); };
  $("#keyf").onchange = e => { CHANT_FILTER.key = e.target.value; renderChants(); };
  $("#srcf").onchange = e => { CHANT_FILTER.src = e.target.value; renderChants(); };
  $("#rating").onchange = e => { CHANT_FILTER.minRating = +e.target.value; renderChants(); };
}
const CHANT_VIEW = {tones: false, mode: 0};
function renderTones() {
  const groups = PAGE.toneGroups || [], ends = {}; (PAGE.tones || []).forEach(t => ends[t.name] = t);
  const shown = groups.filter(g => !CHANT_VIEW.mode || (CHANT_VIEW.mode === -1 ? g.mode === 0 : g.mode === CHANT_VIEW.mode));
  const modes = [...new Set(groups.map(g => g.mode))];
  $("#ccount").innerHTML = `${groups.filter(g => g.mode).length} tones with ${(PAGE.tones || []).length - 1} endings, and the tonus peregrinus, from the Liber usualis · mode: ` +
    [0].concat(modes.filter(m => m)).map(m => `<span class="link" style="${CHANT_VIEW.mode === m ? "font-weight:bold" : ""}" onclick="CHANT_VIEW.mode=${m}; renderChants()">${m ? ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII"][m] : "all"}</span>`).join(" · ") +
    (modes.includes(0) ? ` · <span class="link" style="${CHANT_VIEW.mode === -1 ? "font-weight:bold" : ""}" onclick="CHANT_VIEW.mode=-1; renderChants()">peregrinus</span>` : "");
  $("#clist").innerHTML = `<p class="hint" style="margin:0 0 10px">Each tone is printed as sung: the intonation (first verse only), the reciting note, and the mediant cadence; then the reciting note and an ending. A tone's endings all share its first half, so pick whichever ending you like: the Liber chooses one to lead back into an antiphon, and without an antiphon the choice is yours. Notes in brackets are added or left out as the words need; ´ marks the notes that take an accented syllable. In the psalm builder, type <i>tone 1g2</i> in a chant box, or choose a tone and then its ending.</p>` +
    shown.map(g => `<div class="card">
      <h3 style="font-weight:normal;margin:0">${esc(g.label)}</h3>
      <div class="hint" style="margin:2px 0 6px">${esc(g.character)}${g.mode ? " · the spirit of the mode" : ""}</div>
      ${g.img ? `<div class="hint">First half (intonation, reciting note, mediant):</div><img src="notation/${encodeURIComponent(g.img)}" alt="${esc(g.label)}" style="max-width:100%;max-height:80px">` : ""}
      ${g.mode ? `<div class="hint" style="margin-top:6px">${g.endings.length > 1 ? g.endings.length + " endings" : "Its ending"}:</div>` : ""}
      <div class="endings">${g.endings.map(n => ends[n]).map(t => `<div class="ending">
        <div><b style="font-weight:normal">${t.ending && g.mode ? "Ending " + esc(t.ending) : esc(g.label)}</b> <span class="hint">· tone ${esc(t.name)}</span></div>
        ${t.img ? `<img src="notation/${encodeURIComponent(t.img)}" alt="${esc(t.label)}">` : ""}
        <div><button class="small play" onclick="playTone('${esc(t.name)}', this)">▶ Play</button>
          <span class="link" onclick="useInBuilder('tone ${esc(t.name)}')">Use</span>${toneUses(t)}</div></div>`).join("")}</div></div>`).join("");
}
function toneUses(t) {
  const want = t.name.toLowerCase().replace(/\W/g, "");
  const roman = t.label.replace(/^Tone /, "").toLowerCase().replace(/\W/g, "");
  const uses = PAGE.history.filter(h => /^tone/i.test(h.chant || "") && [want, roman].includes(String(h.chant).replace(/^tone[:\s]*/i, "").toLowerCase().replace(/\W/g, "")));
  return uses.length ? ` <span class="hint">· used ${uses.length}×, last ${esc(uses.map(h => h.date).sort().pop())}</span>` : "";
}
function renderChants() {
  if (CHANT_VIEW.tones) { renderTones(); return; }
  let list = PAGE.chants.filter(c => {
    const mood = val(c, "mood"), r = val(c, "rating") || 0;
    if (CHANT_FILTER.q && !(c.id + " " + c.composer + " " + c.label + " " + (c.source || "")).toLowerCase().includes(CHANT_FILTER.q)) return false;
    if (CHANT_FILTER.moods.size && ![...F.moods].some(t => mood.includes(t))) return false;
    if (!pinFilter(c, CHANT_FILTER.pin)) return false;
    if (CHANT_FILTER.mode === "other" ? ["Major", "Minor"].includes(c.mode) : CHANT_FILTER.mode && c.mode !== CHANT_FILTER.mode) return false;
    if (CHANT_FILTER.sd && CHANT_FILTER.sd !== sdCode(c)) return false;
    if (CHANT_FILTER.key && keyName(c) !== CHANT_FILTER.key) return false;
    if (CHANT_FILTER.src && srcGroup(c) !== CHANT_FILTER.src) return false;
    if (r < CHANT_FILTER.minRating) return false;
    return true;
  });
  const levels = SORTS.chants.levels;
  list.sort(sortCompare(levels, c => c));
  const tagged = PAGE.chants.filter(c => val(c, "mood").length).length;
  $("#ccount").textContent = `${list.length} of ${PAGE.chants.length} chants · ${tagged} have mood tags`;
  let prevKey = null;
  const heading = SORT_FIELDS[levels[0].f].head;
  const first = SORTS.chants.levels[0];
  const col = (f, label, cls = "") => `<span class="meta sortable ${cls} ${first.f === f ? "on" : ""}" title="Sort by ${esc(SORT_FIELDS[f].label)} (click again to reverse)" onclick="colSort('${f}')">${label}${first.f === f ? (first.d > 0 ? " ▲" : " ▼") : ""}</span>`;
  $("#clist").innerHTML = `<div class="clist"><div class="crow head">${col("composer", "Chant")}${col("key", "Key")}${col("sd", "Type")}<span class="meta mo">Moods</span>${col("rating", "Rating")}${col("stale", "Last sung")}${col("source", "Source", "src")}</div>` + list.map(c => {
    let head = "";
    if (heading) {
      const k = heading(c);
      if (k !== prevKey) head = `<h3 class="grp">${esc(k)}</h3>`;
      prevKey = k;
    }
    const open = OPEN.has(c.id);
    return head + `<div class="crow ${open ? "open" : ""} ${JUST === "row:" + c.id ? "just" : ""}" data-id="${esc(c.id)}" onclick="toggleRow('${esc(c.id)}')" title="${open ? "Close" : "Open"} ${esc(CN(c.id))}"><span class="nm"><span class="caret">▸</span>${pinMarks(c) ? pinMarks(c) + " " : ""}${esc(CN(c.id))}</span>
      <span class="meta">${esc(keyName(c))}</span><span class="meta">${sdName(c)}</span><span class="mo">${val(c, "mood").map(t => chip(t)).join(" ")}</span><span>${stars(val(c, "rating"))}</span>
      <span class="meta">${esc(lastUsed(c.id) || "never")}</span><span class="meta src" title="${esc(c.source || "")}">${esc(srcShort(c))}</span></div>`
      + (open ? chantCard(c, {editing: openEdits.has(c.id)}) : "");
  }).join("") + `</div>`;
}

// ---------- matching ----------
function score(textTags, chantTags) {
  if (!textTags.length || !chantTags.length) return {s: 0, hits: []};
  let s = 0; const hits = [];
  textTags.forEach((t, i) => {
    const w = i === 0 ? 1.0 : 0.75;            // the first tag is the main character
    if (chantTags.includes(t)) { s += w; hits.push(t); }
    else if (chantTags.some(c => GROUP[c] && GROUP[c] === GROUP[t])) s += 0.4 * w;
  });
  return {s: s / textTags.length, hits};
}
function suggestions(sec) {
  return PAGE.chants.map(c => ({c, ...score(sec.mood, val(c, "mood"))}))
    .filter(x => x.s > 0)
    .sort((a, b) => b.s - a.s || (val(b.c, "rating") || 0) - (val(a.c, "rating") || 0) || lastUsed(a.c.id).localeCompare(lastUsed(b.c.id)))
    .slice(0, 10);
}
