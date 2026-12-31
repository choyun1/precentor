// ---------- the music library (parish/library/catalog.csv; tools/library.py) ----------
// Optional: with no library the planner works as before. Pieces are suggested for the day (its occasion, then its
// season, then any time): the choir's in the anthem boxes, organ music in the prelude and postlude, canticle settings
// in the Magnificat and Nunc dimittis, responses in the Preces (LIBRARY.slots; each row's _slots names it there). A piece is added
// or changed with one form (under those boxes, and Edit in the Music library tab); it can also be added from what's
// been done before, or from the score folders. links: what the record calls a piece -> its ID.
const LIBRARY = SV.library || {rows: [], folders: false, seasons: [], formats: [], uses: ["choir", "organ", "both"], links: {}, where: "library/catalog.csv"};
const SEASON_NAMES = {advent: "Advent", christmas: "Christmas", epiphany: "Epiphany", lent: "Lent", holy_week: "Holy Week",
  easter: "Easter", pentecost: "after Pentecost"};
const libPiece = entry => entry.Composer ? `${entry.Title} - ${entry.Composer}${entry.Years ? " (" + entry.Years + ")" : ""}` : entry.Title;
// a piece as it's written in a slot: a setting of both canticles is "Magnificat in D major - …" in the Magnificat
// (tools/library.py slot_titles), the rest as it is
const libSlotPiece = (entry, fam) => entry._slots && entry._slots[fam] ? libPiece(Object.assign({}, entry, {Title: entry._slots[fam]})) : libPiece(entry);
// the families of slots the library suggests for: anthems, organ music, and the Evensong slots it names
const libFamilies = () => ["anthem", "organ"].concat(LIBRARY.slots || []);
const libSurname = x => normT((String(x || "").replace(/\(.*?\)/g, "").trim().split(/\s+/).pop() || ""));
// an index of the library, so each lookup isn't a walk through every piece (and every anthem sung)
let LIBX = null;
function libIndex() {
  if (LIBX && LIBX.rows === LIBRARY.rows && LIBX.n === LIBRARY.rows.length) return LIBX;
  const byTitle = new Map();
  for (const entry of LIBRARY.rows) for (const title of new Set([entry.Title].concat(Object.values(entry._slots || {})))) {   // and as each slot calls it
    const titleKey = normT(title); if (!byTitle.has(titleKey)) byTitle.set(titleKey, []); byTitle.get(titleKey).push(entry);
  }
  const byId = new Map(LIBRARY.rows.filter(entry => entry.ID).map(entry => [entry.ID, entry]));
  LIBX = {rows: LIBRARY.rows, n: LIBRARY.rows.length, byTitle, byId, found: new Map(), sung: null, options: {}, fam: new Map()};
  return LIBX;
}
const libChanged = () => { LIBX = null; };
function libFind(value) {
  const index = libIndex(), key = String(value || "");
  if (!index.found.has(key)) {
    const [title, composer] = splitPiece(key), linked = index.byId.get((LIBRARY.links || {})[key.trim()]);   // links.csv first
    index.found.set(key, linked || (index.byTitle.get(normT(title)) || []).find(entry => !composer || libSurname(entry.Composer) === libSurname(composer)) || null);
  }
  return index.found.get(key);
}
const daySeason = () => (SV.seasons || {})[B.date] || "";
function libOccasion(entry) {
  const label = normT(((SV.lect || {})[B.date] || [])[2] || "");
  return !!label && String(entry.Occasion || "").split(/[;,]/).map(normT).some(occasion => occasion && label.includes(occasion));
}
// 0: for this day, 1: this season, 2: any time, 3: another season
const libRank = entry => libOccasion(entry) ? 0 : entry.Season && entry.Season === daySeason() ? 1 : !entry.Season ? 2 : 3;
// a piece's families in the record: organ music is done as a prelude or postlude, a canticle or responses in the
// slots its _slots names, the rest as an anthem; a piece "Used as" both, either
function libFams(entry) {
  const index = libIndex();
  if (!index.fam.has(entry)) { const familyName = libFor(entry); index.fam.set(entry, entry._slots ? Object.keys(entry._slots) : familyName === "both" ? ["anthem", "organ"] : [familyName === "organ" ? "organ" : "anthem"]); }
  return index.fam.get(entry);
}
function libSung(entry) {
  const index = libIndex();
  if (!index.sung) {
    index.sung = new Map();
    for (const familyName of libFamilies()) for (const x of REPERTOIRE[familyName] || []) {
      const hit = libFind(x[0]); if (!hit) continue;
      const had = index.sung.get(hit);                // the same piece under two names, or as an anthem and a voluntary
      index.sung.set(hit, had ? [...new Set(had.concat(x[1]))].sort() : x[1]);
    }
  }
  return (index.sung.get(entry) || []).filter(sungOn => sungOn < (B.date || "9999"));
}
function libWhere(entry) {
  const bits = [entry.Format, entry.Location, entry.Copies ? entry.Copies + " copies" : "", entry["Publisher no."] ? "order no. " + entry["Publisher no."] : "", entry.Voicing];
  return bits.filter(Boolean).map(esc).join(" · ");
}
// the suggestions for an anthem box (fam "anthem": the choir's pieces), a prelude or postlude ("organ"), or an
// Evensong slot ("magnificat", "nunc dimittis", "preces"): the library for this day first, then everything done
// before that isn't in it
function libOptions(fam) {
  const index = libIndex(), key = fam + " " + (B.date || "");
  if (index.options[key] !== undefined) return index.options[key];
  const rows = LIBRARY.rows.filter(entry => libReal(entry) && libFams(entry).includes(fam)).map(entry => [libRank(entry), entry])
    .sort((a, b) => a[0] - b[0] || normT(libSlotPiece(a[1], fam)).localeCompare(normT(libSlotPiece(b[1], fam))));
  const lib = rows.map(([rank, entry]) => {
    const sung = libSung(entry), when = rank === 0 ? "for this day" : entry.Season ? SEASON_NAMES[entry.Season] || entry.Season : "any time";
    return `<option value="${esc(libSlotPiece(entry, fam))}">${esc(when)}${entry.Format ? " · " + esc(entry.Format) : ""}${sung.length ? ` · ${sung.length}× · last ${esc(sung[sung.length - 1])}` : ` · not ${fam === "organ" ? "played" : "sung"} here yet`}</option>`;
  });
  const rest = (REPERTOIRE[fam] || []).filter(x => !libFind(x[0])).map(entry => `<option value="${esc(entry[0])}">${entry[1].length}× · last ${esc(entry[1][entry[1].length - 1])}</option>`);
  return (index.options[key] = lib.concat(rest).join(""));
}
// under an anthem: what the library knows of it, with its PDF
function libHint(value) {
  const entry = libFind(value); if (!entry) return "";
  const i = LIBRARY.rows.indexOf(entry);
  const attach = SERVER && LIBRARY.folders ? ` · <label class="link" title="add a PDF of it to your scores">Add its PDF<input type="file" accept="application/pdf,.pdf" hidden onchange="libAttach(${i}, this)"></label>` : "";
  return `<br><span class="hint">In the library${entry.Season ? " (" + esc(SEASON_NAMES[entry.Season] || entry.Season) + ")" : ""}${libWhere(entry) ? ": " + libWhere(entry) : ""}</span>${libPdf(entry) ? ` · <span class="link" onclick="libOpen(${i})">Open score</span>` : attach}`;
}
// a PDF read in the page, for /api/library/add (null: too big to send from here)
async function libReadPdf(file) {
  if (file.size > 14 * 1024 * 1024) { alert("That PDF is too big to send from here (over 14 MB): put it in the score folder and use Look for new PDFs."); return null; }
  return new Promise(ok => { const reader = new FileReader(); reader.onload = () => ok(String(reader.result).split(",")[1]); reader.readAsDataURL(file); });
}
// "Add its PDF", under a piece already in the library without one
async function libAttach(i, input) {
  const entry = LIBRARY.rows[i], upload = input.files && input.files[0]; if (!entry || !upload) return;
  const pdf = await libReadPdf(upload); if (!pdf) return;
  libSaved(await post("/api/library/save", {row: libRowOf(entry), pdf}));
}
const libRowOf = entry => Object.fromEntries(LIB_COLS.map(column => [column, entry[column] || ""]));
const LIB_COLS = ["ID", "Composer", "Title", "Catalog no.", "Years", "Format", "Season", "Occasion", "Voicing", "Used as", "File",
  "Location", "Copies", "Publisher no.", "Words", "Notes"];
// what /api/library/save answers: the library as the page shows it now, and what a plugin had to say
function libSaved(j) {
  if (!j.ok) { alert(j.error || "could not save it"); return false; }
  LIBRARY.rows = j.rows; LIBRARY.links = j.links || LIBRARY.links; libChanged();
  const entry = libIndex().byId.get(j.row.ID) || j.row;
  if (j.row.File) (LIBRARY.pdfs = LIBRARY.pdfs || {})[libPiece(entry)] = j.row.File;   // so Open score shows now, not after a reload
  if ((j.said || []).length) alert(j.said.join("\n"));
  B.libEdit = null;
  if (!$("#tab-builder").hidden) renderBuilder();
  renderLibrary();
  return true;
}
// a title typed or picked without its composer: the composer (and dates) from the library, when only one piece
// there has that title; else from what's been done before under it, when that's only one piece
function libComplete(value) {
  value = String(value || "").trim();
  if (!value || hymnsOf(value).length || splitPiece(value)[1]) return value;
  const rows = libTitled(value);
  if (rows.length === 1) return libTitledAs(rows[0], value);
  if (rows.length) return value;                                     // more than one: libChoices asks which
  const title = normT(value), done = new Set();
  for (const familyName of libFamilies()) for (const x of REPERTOIRE[familyName] || []) { const [otherTitle, otherComposer] = splitPiece(x[0]); if (otherComposer && normT(otherTitle) === title) done.add(x[0]); }
  return done.size === 1 ? [...done][0] : value;
}
// the piece as v's title names it: a canticle setting by the slot title typed ("Magnificat in D major"), if it's that
const libTitledAs = (entry, value) => { const title = normT(splitPiece(value)[0]), slotFamily = Object.keys(entry._slots || {}).find(familyName => normT(entry._slots[familyName]) === title); return libSlotPiece(entry, slotFamily); };
const libTitled = value => (libIndex().byTitle.get(normT(splitPiece(value)[0])) || []).filter(entry => entry.Composer && libReal(entry));
// a title with no composer that more than one piece in the library has: which one (where: "svc:<slot>" or "seq:<row>")
function libChoices(value, where) {
  value = String(value || "").trim();
  if (!value || hymnsOf(value).length || splitPiece(value)[1]) return "";
  const rows = libTitled(value); if (rows.length < 2) return "";
  return `<br><span class="hint">More than one piece in the library has this title. Choose its composer: ${rows.map(entry => `<span class="link" onclick="libPick('${esc(where)}', ${LIBRARY.rows.indexOf(entry)})">${esc(entry.Composer)}${entry.Years ? " (" + esc(entry.Years) + ")" : ""}</span>`).join(" · ")}</span>`;
}
function libPick(where, i) {
  const j = where.indexOf(":"), place = where.slice(0, j), slotKey = where.slice(j + 1);
  const piece = libSlotPiece(LIBRARY.rows[i], place === "seq" ? B.seq[+slotKey][0] : slotKey);
  if (place === "seq") B.seq[+slotKey][1] = piece; else B.svc[slotKey] = piece;
  renderBuilder();
}
// the PDF of a piece on this computer (the launcher matches the score folders' files to the library: /api/ping)
const libPdf = entry => SERVER && LIBRARY.folders ? (LIBRARY.pdfs || {})[libPiece(entry)] || "" : "";
// not "???" or "TBD", nor a parish's "not music:" (parish.txt), such as SNOW DAY
const NOT_MUSIC = new Set(["", "tbd", "tba", "n/a", "na"].concat((SV.notMusic || []).map(word => word.toLowerCase().replace(/[\s?.\-–—]/g, ""))));
const libReal = entry => !NOT_MUSIC.has(String(entry.Title || "").toLowerCase().replace(/[\s?.\-–—]/g, ""));
async function libOpen(i) {
  const j = await post("/api/score", {file: libPdf(LIBRARY.rows[i])});
  if (!j.ok) alert(j.error || "could not open it");
}
// the Add/Edit form: under a slot (id: the slot's), with what's in it (v); or in the Music library tab (id "tab").
// r: the piece in the library to change, or null for a new one
const LIBV = {};
function libForm(id, entry, value, organ) {
  const [title, comp] = splitPiece(value || ""), match = comp.match(/^(.*?)\s*\(([^)]*\d[^)]*)\)\s*$/);
  const x = entry || {Title: title, Composer: match ? match[1] : comp, Years: match ? match[2] : "", Season: daySeason(), Voicing: organ ? "organ" : ""};
  const opt = (list, cur, names) => list.map(y => `<option value="${esc(y)}" ${y === cur ? "selected" : ""}>${esc(names ? names[y] || y : y || "")}</option>`).join("");
  const box = (fieldId, label, attrs = "") => `<label>${label} <input type="text" id="l${fieldId}-${id}" value="${esc(x[LIBF[fieldId]] || "")}" ${attrs}></label>`;
  const pdf = LIBRARY.folders && !(entry && libPdf(entry));
  return `<div class="libform">
      ${box("t", "Title")}${box("c", "Composer")}${box("y", "Years", 'placeholder="1852-1924" style="width:7em"')}${box("k", "Catalog no.", 'placeholder="BWV 645" style="width:7em"')}
      <label>Season <select id="ls-${id}"><option value="">any time</option>${opt(LIBRARY.seasons, x.Season, SEASON_NAMES)}</select></label>
      <label>Used as <select id="lu-${id}" title="where the planner offers it: a choir piece you play on the organ is both"><option value="">${entry ? "from the voicing" : ""}</option>${opt(LIBRARY.uses || ["choir", "organ", "both"], x["Used as"], {choir: "choir", organ: "organ (prelude, postlude)", both: "both", canticle: "canticle (Magnificat, Nunc dimittis)", responses: "responses (Preces)"})}</select></label>
      ${box("o", "Occasion", 'placeholder="e.g. Ascension"')}
      <label>Format <select id="lf-${id}"><option value=""></option>${opt(LIBRARY.formats, x.Format)}</select></label>
      ${box("v", "Voicing", 'placeholder="SATB, organ"')}${box("l", "Where the copies are", 'placeholder="e.g. choir library, box 14"')}
      <label>Copies <input type="number" min="0" id="ln-${id}" value="${esc(x.Copies || "")}" style="width:5em"></label>
      ${box("p", "Publisher no.", 'placeholder="for reordering"')}
      ${pdf ? `<label>PDF <input type="file" accept="application/pdf,.pdf" id="lpdf-${id}"></label>` : ""}
    </div>
    <button class="small primary" onclick="libSave('${id}', ${entry ? LIBRARY.rows.indexOf(entry) : -1})">${entry ? "Save" : "Add to the library"}</button>
    ${id === "tab" ? `<button class="small" onclick="B.libEdit=null; renderLibrary()">Cancel</button>` : ""}
    <span class="hint">kept in ${esc(LIBRARY.where)}${pdf ? "; a PDF goes in with your scores" : ""}</span>`;
}
const LIBF = {t: "Title", c: "Composer", y: "Years", k: "Catalog no.", s: "Season", u: "Used as", o: "Occasion", f: "Format",
  v: "Voicing", l: "Location", n: "Copies", p: "Publisher no."};
// under a slot: "Not in the library: add it", or "Edit it in the library"
function libAddBox(id, value, organ) {
  value = String(value || "").trim();
  if (!SERVER || !value || hymnsOf(value).length || !libReal({Title: splitPiece(value)[0]})) return "";
  LIBV[id] = value;
  const entry = libFind(value);
  return `<details><summary class="hint">${entry ? "Edit it in the library" : "Not in the library: add it"}</summary>${libForm(id, entry, value, organ)}</details>`;
}
async function libSave(id, i) {
  const old = i >= 0 ? LIBRARY.rows[i] : null, row = old ? libRowOf(old) : {};
  for (const [fieldId, column] of Object.entries(LIBF)) { const element = $("#l" + fieldId + "-" + id); if (element) row[column] = String(element.value || "").trim(); }
  const files = ($("#lpdf-" + id) || {}).files, body = {row};
  if (files && files[0]) {
    body.pdf = await libReadPdf(files[0]); if (!body.pdf) return;
    if (!row.Format) row.Format = "PDF";
  }
  if (LIBV[id] && id !== "tab") body.record = LIBV[id];     // what the slot calls it, linked to the piece
  libSaved(await post("/api/library/save", body));
}
// ---------- the Music library tab ----------
// organ alone, or the choir (with or without organ): from the Voicing, else guessed from the title
// choir, organ or both: decided by tools/library.py (used_for) and sent with each row
const libFor = entry => entry._for || "choir";
const FOR_NAMES = {choir: "Choir", organ: "Organ", both: "Choir, organ", canticle: "Canticle", responses: "Responses"};
const libEvensong = entry => libFor(entry) === "canticle" || libFor(entry) === "responses";
const LIBRARY_VIEW = {q: "", only: "", shown: 100, key: ""};   // shown: how many rows the list shows (100 more at a time)
const libLast = entry => { const dates = libSung(entry); return dates.length ? dates[dates.length - 1] : ""; };
// each field: its label, its usual direction, the value to sort on (empty: last, whichever way)
const LIB_FIELDS = {
  title: {label: "Title", dir: 1, val: entry => normT(entry.Title)},
  composer: {label: "Composer", dir: 1, val: entry => normT(libSurname(entry.Composer) + " " + entry.Composer)},
  for: {label: "For", dir: 1, val: entry => libFor(entry)},
  season: {label: "Season", dir: 1, val: entry => String(entry.Season ? LIBRARY.seasons.indexOf(entry.Season) : LIBRARY.seasons.length).padStart(2, "0")},   // in the year's order (library.SEASONS), any time last
  where: {label: "Where", dir: 1, val: entry => normT(libWhere(entry))},
  sung: {label: "Last sung", dir: -1, val: entry => libLast(entry)},
  times: {label: "Times sung", dir: -1, val: entry => String(libSung(entry).length).padStart(4, "0")},
  pdf: {label: "Has a PDF", dir: -1, val: entry => libPdf(entry) ? "1" : "0"},
};
LIBRARY_VIEW.levels = (() => {
  try { const saved = JSON.parse(localStorage.getItem("precentor-sort-library")); if (Array.isArray(saved) && saved.length && saved.every(level => LIB_FIELDS[level.f])) return saved; } catch (error) {}
  return [{f: "title", d: 1}];
})();
function libCompare(a, b) {
  for (const level of LIBRARY_VIEW.levels) {
    const field = LIB_FIELDS[level.f], valueA = field.val(a), valueB = field.val(b);
    if (valueA === valueB) continue;
    if (valueA === "") return 1;
    if (valueB === "") return -1;
    return (valueA < valueB ? -1 : 1) * level.d;
  }
  return normT(a.Title).localeCompare(normT(b.Title));
}
function libSortChanged() { try { localStorage.setItem("precentor-sort-library", JSON.stringify(LIBRARY_VIEW.levels)); } catch (error) {} renderLibrary(); }
function libSortBy(field) {                       // a heading: sort by it first; again, the other way round
  if (LIBRARY_VIEW.levels[0].f === field) LIBRARY_VIEW.levels[0].d *= -1;
  else LIBRARY_VIEW.levels = [{f: field, d: LIB_FIELDS[field].dir}].concat(LIBRARY_VIEW.levels.filter(level => level.f !== field)).slice(0, 5);
  libSortChanged();
}
function libSortSet(i, field) { LIBRARY_VIEW.levels[i] = {f: field, d: LIB_FIELDS[field].dir}; libSortChanged(); }
function libSortDir(i) { LIBRARY_VIEW.levels[i].d *= -1; libSortChanged(); }
function libSortDel(i) { LIBRARY_VIEW.levels.splice(i, 1); libSortChanged(); }
function libSortAdd() {
  const used = new Set(LIBRARY_VIEW.levels.map(level => level.f));
  const field = ["composer", "season", "for", "title", "sung"].find(candidate => !used.has(candidate)) || "title";
  LIBRARY_VIEW.levels.push({f: field, d: LIB_FIELDS[field].dir}); libSortChanged();
}
function libSortControl() {
  const opts = sel => Object.entries(LIB_FIELDS).map(([fieldKey, field]) => `<option value="${fieldKey}" ${fieldKey === sel ? "selected" : ""}>${esc(field.label)}</option>`).join("");
  return `<div class="sortlevels" style="max-width:340px">${LIBRARY_VIEW.levels.map((level, i) => `<div class="row" style="gap:4px;margin-bottom:4px;flex-wrap:nowrap">
      <span class="hint" style="width:52px;flex:none">${i ? "then by" : "sort by"}</span>
      <select onchange="libSortSet(${i}, this.value)" style="min-width:0;flex:1">${opts(level.f)}</select>
      <button class="small" title="${level.d > 0 ? "ascending: click for descending" : "descending: click for ascending"}" onclick="libSortDir(${i})">${level.d > 0 ? "↑" : "↓"}</button>
      ${i ? `<span class="link" title="remove" onclick="libSortDel(${i})">✕</span>` : ""}</div>`).join("")}
    ${LIBRARY_VIEW.levels.length < 5 ? `<span class="link hint" onclick="libSortAdd()">+ then by</span>` : ""}</div>`;
}
function libTools() {
  if (!SERVER) return "";
  const not = familyName => (REPERTOIRE[familyName] || []).filter(x => libReal({Title: x[0]}) && !hymnsOf(x[0]).length && !libFind(x[0])).length;
  const anthems = not("anthem"), organPieces = not("organ"), n = anthems + organPieces;
  const what = [anthems ? `${anthems} ${anthems === 1 ? "anthem" : "anthems"}` : "", organPieces ? `${organPieces} organ ${organPieces === 1 ? "piece" : "pieces"}` : ""].filter(Boolean).join(" and ");
  return [n ? `<button class="small" onclick="libFromRecord()">Add the ${what} done here before</button>` : "",
    LIBRARY.folders ? `<button class="small" onclick="libScan()">Look for new PDFs</button>`
    : (LIBRARY.unfound || []).length ? `<p class="hint" style="margin:6px 0 0"><span class="warn">Score folder not found</span> on this computer: ${LIBRARY.unfound.map(esc).join("; ")}. Fix "score folders:" in parish/library/library.txt to look for new PDFs here.</p>` : ""].filter(Boolean).join(" ");
}
function renderLibrary() {
  const nav = $('nav button[data-tab="library"]'); if (nav) nav.hidden = !LIBRARY.rows.length && !SERVER;
  const element = $("#tab-library"); if (!element || element.hidden) return;
  if (!LIBRARY.rows.length) {
    element.innerHTML = `<div class="card"><h3 style="font-weight:normal;margin:0 0 4px">Music library <span class="hint">· none yet</span></h3>
      <p class="hint" style="margin:0 0 8px">A list of the music you have, so the anthem boxes (and the prelude and postlude, for organ music) can suggest pieces for the season and say where the copies are. Start it from what's been done here, add pieces one at a time from those boxes in the Service planner, or put a spreadsheet at ${esc(LIBRARY.where)}.</p>
      ${libTools()}${libScanCard()}</div>`;
    return;
  }
  const query = normT(LIBRARY_VIEW.q), real = LIBRARY.rows.filter(libReal);
  const only = entry => { const wanted = LIBRARY_VIEW.only; return !wanted || (wanted === "evensong" ? libEvensong(entry) : libFor(entry) === wanted || libFor(entry) === "both"); };
  const hits = real.filter(entry => only(entry) && (!query || normT(libPiece(entry) + " " + entry.Occasion + " " + entry.Voicing + " " + entry.Location + " " + (entry.Tags || "") + " " + (SEASON_NAMES[entry.Season] || "")).includes(query)))
    .sort(libCompare);
  const key = JSON.stringify([LIBRARY_VIEW.q, LIBRARY_VIEW.only, LIBRARY_VIEW.levels]);
  if (key !== LIBRARY_VIEW.key) { LIBRARY_VIEW.key = key; LIBRARY_VIEW.shown = 100; }   // a new search, filter or sort starts at the top again
  const more = hits.length - LIBRARY_VIEW.shown;
  const where = hits.some(entry => libWhere(entry)), date = B.date && SERVER ? B.date : "", first = LIBRARY_VIEW.levels[0];
  const cols = [["title", "Title"], ["composer", "Composer"], ["for", "For"], ["season", "Season"], ...(where ? [["where", "Where"]] : []), ["sung", "Sung"]];
  const heading = ([field, label]) => `<th class="sortable${field === "where" ? " libwhere" : ""}${first.f === field ? " on" : ""}" title="sort by this; again for the other way round" onclick="libSortBy('${field}')">${label}${first.f === field ? (first.d > 0 ? " ▲" : " ▼") : ""}</th>`;
  const rows = hits.slice(0, LIBRARY_VIEW.shown).map(entry => {
    const sung = libSung(entry), i = LIBRARY.rows.indexOf(entry), pdf = libPdf(entry), use = libFor(entry);
    return `<tr><td>${pdf ? `<span class="link" title="open the PDF" onclick="libOpen(${i})">${esc(entry.Title)}</span> <span class="hint">PDF</span>` : esc(entry.Title)}
        ${date ? ` <span class="link hint" title="put it in the first empty ${libSlotNames(entry)} of the service for ${esc(date)}" onclick="libUse(${i})">+ service</span>` : ""}${SERVER ? ` <span class="link hint" title="change it" onclick="libEditOpen(${i})">edit</span>` : ""}</td>
      <td>${esc(entry.Composer)}${entry.Years ? ` <span class="hint">(${esc(entry.Years)})</span>` : ""}</td>
      <td class="nowrap"><span class="forlabel ${use}" title="${esc(entry.Voicing || (use === "organ" ? "organ alone (guessed from the title: set the Voicing to be sure)" : "the choir"))}">${FOR_NAMES[use]}</span></td>
      <td class="hint nowrap">${entry.Season ? esc(SEASON_NAMES[entry.Season] || entry.Season) : "any time"}</td>${where ? `<td class="hint libwhere">${libWhere(entry)}</td>` : ""}
      <td class="hint nowrap">${sung.length ? `${sung.length}×, last ${esc(sung[sung.length - 1])}` : "not yet"}</td></tr>`;
  }).join("");
  const tools = libTools(), nOrgan = real.filter(entry => libFor(entry) !== "choir").length, nEvensong = real.filter(libEvensong).length;
  const seg = (value, label) => `<button class="${LIBRARY_VIEW.only === value ? "on" : ""}" onclick="LIBRARY_VIEW.only='${value}'; renderLibrary()">${label}</button>`;
  element.innerHTML = `<div class="card">
    <div style="display:flex;gap:10px 28px;align-items:flex-start;flex-wrap:wrap;margin-bottom:8px">
      <div style="width:min(340px,100%)"><input type="search" id="libq" value="${esc(LIBRARY_VIEW.q)}" placeholder="Find a title, composer, season, occasion…" oninput="LIBRARY_VIEW.q=this.value; libRefresh()" style="width:100%;box-sizing:border-box">
        ${nOrgan ? `<div class="seg" style="max-width:340px;margin-top:6px">${seg("", "All")}${seg("choir", "Choir")}${seg("organ", "Organ")}${nEvensong ? seg("evensong", "Evensong") : ""}</div>` : ""}
        <p class="hint" style="margin:6px 0 0">${hits.length === real.length ? real.length + " pieces" : hits.length + " of " + real.length + " pieces"}${Object.keys(LIBRARY.pdfs || {}).length ? ` · ${Object.keys(LIBRARY.pdfs).length} with a PDF on this computer` : ""}</p></div>
      ${libSortControl()}</div>
    ${tools ? `<p style="margin:0 0 8px">${tools}</p>` : ""}${libScanCard()}${libEditCard()}
    <div id="libtable">${rows ? `<table class="libtable"><tr>${cols.map(heading).join("")}</tr>${rows}</table>` : '<p class="hint">Nothing matches.</p>'}</div>
    ${more > 0 ? `<p style="margin:8px 0 0"><span class="hint">Showing ${LIBRARY_VIEW.shown} of ${hits.length}.</span> <button class="small" onclick="LIBRARY_VIEW.shown+=100; renderLibrary()">Show next ${Math.min(100, more)}</button> <button class="small" onclick="LIBRARY_VIEW.shown=Infinity; renderLibrary()">Show all</button></p>` : ""}
    <p class="hint" style="margin:8px 0 0">${date ? `“+ service” puts a piece in the first empty anthem slot (organ music: the prelude or postlude; a canticle setting: its Magnificat and Nunc dimittis) of the service for ${esc(date)} in the Service planner. ` : ""}Organ, choir, or Evensong comes from a piece's “Used as” (both: a choir piece you play on the organ), else its Voicing (“organ” alone is organ), else a guess from the title (Magnificat, Nunc dimittis, Responses). Kept in ${esc(LIBRARY.where)}${LIBRARY.rows.some(entry => entry.From) ? "; some pieces, seasons, and organ music come from a plugin (change them where it reads them)" : ""}.</p></div>`;
}
// Edit, in the Music library tab: the form, above the list
function libEditOpen(i) { B.libEdit = LIBRARY.rows[i]; renderLibrary(); const element = $("#libedit"); if (element) element.scrollIntoView({block: "nearest"}); }
function libEditCard() {
  const entry = B.libEdit; if (!entry || !SERVER || !LIBRARY.rows.includes(entry)) return "";
  return `<div id="libedit" class="card" style="margin:8px 0"><b style="font-weight:normal">Edit ${esc(libPiece(entry))}</b>${entry.ID ? ` <span class="hint">${esc(entry.ID)}</span>` : ""}${libForm("tab", entry, "", false)}</div>`;
}
function libRefresh() {
  const pos = $("#libq") ? $("#libq").selectionStart : null;
  renderLibrary();
  const query = $("#libq"); if (query) { query.focus(); if (pos !== null) query.setSelectionRange(pos, pos); }
}
// what "+ service" fills: "anthem slot", "prelude or postlude", "Magnificat or Nunc dimittis"…
function libSlotNames(entry) {
  const fams = libFams(entry);
  if (entry._slots) return fams.map(familyName => (anySlot(familyName) || {label: familyName}).label).join(" or ");
  return fams.includes("anthem") ? "anthem slot" : "prelude or postlude";
}
function libUse(i) {
  const entry = LIBRARY.rows[i], fams = libFams(entry), mine = x => fams.includes(family(x));
  if (isSeq()) {
    const slot = slotsOf(curOrder()).find(mine);
    B.seq.push([slot ? slot.key : "also", libSlotPiece(entry, slot ? family(slot) : "")]);
  } else if (entry._slots) {                          // a canticle setting: every slot of it that's empty (both canticles)
    const empty = slotsOf(curOrder()).filter(mine).filter(x => !(B.svc[x.key] || "").trim());
    if (!empty.length) { alert(`The ${libSlotNames(entry)} of that service ${fams.length > 1 ? "are" : "is"} filled, or it has none: empty one first.`); return; }
    empty.forEach(x => B.svc[x.key] = libSlotPiece(entry, family(x)));
  } else {
    const slot = slotsOf(curOrder()).filter(mine).find(x => !(B.svc[x.key] || "").trim());
    if (!slot) { alert(`Every ${libSlotNames(entry)} of that service is filled: empty one first.`); return; }
    B.svc[slot.key] = libPiece(entry);
  }
  $('nav button[data-tab="builder"]').click();
}
async function libFromRecord() {
  const j = await post("/api/library/from-record", {});
  if (!j.ok) { alert(j.error || "could not do it"); return; }
  LIBRARY.rows = j.rows; libChanged(); renderLibrary();
}
async function libScan() {
  const j = await post("/api/library/scan", {});
  if (!j.ok) { alert(j.error || "could not look"); return; }
  B.libScan = j; renderLibrary();
}
function libScanCard() {
  const scan = B.libScan; if (!scan) return "";
  if (!scan.new.length && !scan.moved.length && !scan.missing.length) return `<p class="hint">The score folders and the library agree, so there is nothing new.</p>`;
  const opt = cur => `<option value="">any time</option>` + LIBRARY.seasons.map(x => `<option value="${x}" ${x === cur ? "selected" : ""}>${esc(SEASON_NAMES[x] || x)}</option>`).join("");
  return `<div style="margin:10px 0"><b style="font-weight:normal">In the score folders:</b>
    ${scan.new.length ? `<p class="hint" style="margin:4px 0">${scan.new.length} new PDFs, with details read from their file names. Check them, then keep them.</p>
      <table class="libtable"><tr><th></th><th>Composer</th><th>Title</th><th>Season</th><th>File</th></tr>${scan.new.map((entry, i) => `<tr>
        <td><input type="checkbox" id="lk-${i}" checked></td><td><input type="text" id="lkc-${i}" value="${esc(entry.Composer)}"></td>
        <td><input type="text" id="lkt-${i}" value="${esc(entry.Title)}"></td><td><select id="lks-${i}">${opt(entry.Season)}</select></td><td class="hint">${esc(entry.File)}${entry.Matches ? `<br>the PDF of ${esc(entry.Matches)}, already in the library` : ""}</td></tr>`).join("")}</table>` : ""}
    ${scan.moved.length ? `<p class="hint" style="margin:4px 0">Moved (the library will follow): ${scan.moved.map(([a, b]) => esc(a) + " → " + esc(b)).join("; ")}</p>` : ""}
    ${scan.missing.length ? `<p class="hint" style="margin:4px 0"><span class="warn">Not found</span> (left in the library): ${scan.missing.map(esc).join("; ")}</p>` : ""}
    ${scan.new.length || scan.moved.length ? `<button class="small primary" onclick="libKeep()">Keep these</button>` : ""} <button class="small" onclick="B.libScan=null; renderLibrary()">Close</button></div>`;
}
async function libKeep() {
  const scan = B.libScan;
  const rows = scan.new.map((entry, i) => ($("#lk-" + i) || {}).checked ? Object.assign({}, entry, {Composer: $("#lkc-" + i).value.trim(), Title: $("#lkt-" + i).value.trim(), Season: $("#lks-" + i).value}) : null).filter(Boolean);
  const j = await post("/api/library/keep", {rows, moved: scan.moved});
  if (!j.ok) { alert(j.error || "could not keep them"); return; }
  LIBRARY.rows = j.rows; B.libScan = null; libChanged(); renderLibrary();
}

