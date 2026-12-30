// ---------- the rest of the service ----------
const SV = PAGE.service || {orders: {}, hymnals: {}, repertoire: {}, hymnHistory: {}, anthems: [], byDate: {}, plugins: {}, pluginKeys: []};
// what a parish's plugins (parish/plugins/, see tools/plugins.py) add to the Service planner
const PLUGINS = {cards: [], rows: [], changed: [], reset: []};
const PLUGIN_KEYS = new Set(SV.pluginKeys || []);
const REPERTOIRE = SV.repertoire || {};
const ORDER_NAMES = Object.keys(SV.orders);
const SVC_KEYS = new Set(["organist"].concat(...Object.values(SV.orders).map(orderName => orderName.map(slot => slot.key))));
const SVC_ALIAS = {"gloria-in-excelsis": "gloria in excelsis", "lamb of god": "agnus dei", "agnus": "agnus dei", "sanctus & benedictus": "sanctus",
  "opening hymn": "opening", "closing hymn": "closing", "gradual hymn": "gradual", "offertory hymn": "offertory", "offertory anthem": "offertory",
  "communion anthem": "communion", "communion hymn": "communion"};
const BOOKS = {EH1982: "EH1982", H82: "EH1982", EH: "EH1982", HYMNAL1982: "EH1982", LEVAS: "LEVAS", LEVAS2: "LEVAS", LEVASII: "LEVAS", WLP: "WLP", EH1940: "EH1940", EH1928: "EH1928"};
function orderFor(service, label) {
  const first = ORDER_NAMES[0];
  for (const want of [service && service !== "Eucharist" ? service : "", label || ""]) {
    if (!want) continue;
    const exact = ORDER_NAMES.find(n => n.toLowerCase() === want.toLowerCase()); if (exact) return exact;
    const part = ORDER_NAMES.find(n => n !== first && want.toLowerCase().includes(n.toLowerCase())); if (part) return part;
    const words = new Set(want.toLowerCase().match(/[a-z]+/g) || []);      // "Easter Vigil" for "The Great Vigil of Easter"
    const all = ORDER_NAMES.find(n => n !== first && (n.toLowerCase().match(/[a-z]+/g) || []).every(word => words.has(word))); if (all) return all;
  }
  return first;
}
const curOrder = () => orderFor(B.service, B.label);
const slotsOf = orderName => SV.orders[orderName] || SV.orders[ORDER_NAMES[0]] || [];
const anySlot = key => slotsOf(curOrder()).find(slot => slot.key === key) || Object.values(SV.orders).flat().find(slot => slot.key === key);
function hymnOf(slotValue) {
  const match = String(slotValue || "").trim().match(/^(?:((?!S\s?\d)[A-Za-z][A-Za-z0-9]*)\s+)?(S\s?\d{1,3}|\d{1,3}[a-z]?)\.?(?:\s*\(([A-Za-z][A-Za-z0-9]*)\))?(?:\s+(.+))?$/);
  if (!match || (match[4] && match[4].includes(" - "))) return null;
  const bookName = (match[1] || match[3] || "EH1982").toUpperCase(); if (!BOOKS[bookName]) return null;
  const book = BOOKS[bookName], number = match[2].replace(" ", "");
  return {book, number, title: (match[4] || "").trim() || (SV.hymnals[book] || {})[number] || "", service: number.startsWith("S")};
}
function hymnsOf(slotValue) {
  slotValue = String(slotValue || "").trim(); if (!slotValue) return [];
  const parts = slotValue.split(/\s*[;,]\s*/).filter(Boolean);
  if (parts.length > 1) { const hymns = parts.map(hymnOf); if (hymns.every(Boolean)) return hymns; }
  const hymn = hymnOf(slotValue); return hymn ? [hymn] : [];
}
// N/A in a field: nothing goes in that place this Sunday (the music schedule writes it so)
const isNA = value => /^n\s*\/?\s*a\.?$/i.test(String(value || "").trim());
const normT = raw => String(raw || "").toLowerCase().replace(/[^a-z0-9]/g, "");
function splitPiece(slotValue) {
  slotValue = String(slotValue); const match = slotValue.match(/\s*\([^)]*\d[^)]*\)\s*$/), rest = match ? slotValue.slice(0, match.index) : slotValue;   // '(1944 - 2013)' has a ' - '
  const i = rest.lastIndexOf(" - "); return i < 0 ? [slotValue.trim(), ""] : [rest.slice(0, i).trim(), slotValue.slice(i + 3).trim()];
}
function findAnthem(slotValue) {
  const [pieceTitle, comp] = splitPiece(slotValue);
  const hits = SV.anthems.filter(anthem => normT(anthem.title) === normT(pieceTitle));
  const sur = x => (x.replace(/\(.*?\)/g, "").trim().split(/\s+/).pop() || "").toLowerCase();
  return (hits.length > 1 && comp ? hits.find(anthem => sur(anthem.composer) === sur(comp)) : null) || hits[0] || null;
}
const family = slot => slot.kind === "anthem" ? "anthem" : (slot.key === "prelude" || slot.key === "postlude") ? "organ" : slot.key;
const sid = key => key.replace(/[^a-z0-9]/gi, "_");
const isSeq = () => slotsOf(curOrder()).some(slot => slot.repeat);
function svcLines() {
  const record = [], done = new Set(["organist"]);
  const pad = key => (key + ":").padEnd(Math.max(11, key.length + 2));
  if ((B.svc.organist || "").trim()) record.push(pad("organist") + B.svc.organist.trim());
  if (isSeq()) {                              // a service in a free order (Lessons and Carols): the list as it stands
    (B.seq || []).forEach(([key, slotValue]) => { if ((slotValue || "").trim()) record.push(pad(key) + slotValue.trim()); });
    Object.entries(B.extra || {}).forEach(([key, slotValue]) => (slotValue || "").split("\n").map(x => x.trim()).filter(Boolean).forEach(x => record.push(pad(key) + x)));
    B.note.split("\n").map(x => x.trim()).filter(Boolean).forEach(x => record.push(pad("note") + x));
    return record;
  }
  slotsOf(curOrder()).forEach(slot => { done.add(slot.key); const slotValue = (B.svc[slot.key] || "").trim(); if (slotValue) record.push(pad(slot.key) + slotValue); });
  Object.keys(B.svc).forEach(key => { const slotValue = (B.svc[key] || "").trim(); if (!done.has(key) && slotValue) record.push(pad(key) + slotValue); });
  B.also.split("\n").map(x => x.trim()).filter(Boolean).forEach(x => record.push(pad("also") + x));
  Object.entries(B.extra || {}).forEach(([key, slotValue]) => (slotValue || "").split("\n").map(x => x.trim()).filter(Boolean).forEach(x => record.push(pad(key) + x)));
  B.note.split("\n").map(x => x.trim()).filter(Boolean).forEach(x => record.push(pad("note") + x));
  return record;
}
// the service on record for this file (its name), or the first on this date
function serviceOn(date) {
  const entry = SV.byDate[B.name];
  return entry && entry.date === date ? entry : SV.byDate[date] || Object.values(SV.byDate).find(x => x.date === date) || null;
}
function prefillService(date) {
  B.svc = {}; B.also = ""; B.note = ""; B.extra = {}; B.showOpt = new Set(); B.seq = [];
  const entry = serviceOn(date);
  if (entry && entry.order !== ORDER_NAMES[0]) B.service = entry.order;
  if (entry && entry.noMusic) B.noMusic = true;          // the record has N/A in every row: a Sunday without music
  if (entry) entry.items.forEach(([key, slotValue]) => {
    if (PLUGIN_KEYS.has(key)) B.extra[key] = (B.extra[key] ? B.extra[key] + "\n" : "") + slotValue; else if (key === "note") B.note += (B.note ? "\n" : "") + slotValue;
    else { if (key === "also") B.also += (B.also ? "\n" : "") + slotValue; else B.svc[key] = slotValue; if (key !== "organist") B.seq.push([key, slotValue]); }
  });
  carryService();
}
function carryService() {
  const prev = previousService(B.date, curOrder());
  slotsOf(curOrder()).forEach(slot => { if (slot.kind === "service" && !B.svc[slot.key] && prev.svc[slot.key]) B.svc[slot.key] = prev.svc[slot.key]; });
  if (!B.svc.organist && prev.svc.organist) B.svc.organist = prev.svc.organist;
}
function previousService(date, order) {
  const keys = slotsOf(order).filter(slot => slot.kind === "service").map(slot => slot.key);
  const serviceKey = Object.keys(SV.byDate).filter(x => x < date && SV.byDate[x].order === order && SV.byDate[x].items.some(([key]) => keys.includes(key))).sort().pop();
  const svc = {}; if (serviceKey) SV.byDate[serviceKey].items.forEach(([key, slotValue]) => svc[key] = slotValue);
  return {date: serviceKey || "", svc};
}
function slotHint(slot, value, where) {
  const slotValue = (value !== undefined ? value : (B.svc[slot.key] || "")).trim(); if (!slotValue) return "";
  if (isNA(slotValue)) return '<span class="hint">N/A: nothing in this place this Sunday</span>';
  const hymns = slot.kind === "music" ? [] : hymnsOf(slotValue);
  if (hymns.length && !hymns.every(hymn => hymn.service)) {
    return hymns.map(hymn => {
      const sung = (SV.hymnHistory[hymn.book + " " + hymn.number] || []).filter(sungOn => sungOn < B.date).sort().reverse();
      return `${hymns.length > 1 ? esc(hymn.number) + ". " : ""}${hymn.title ? esc(hymn.title) : '<span class="warn">not in the ' + esc(hymn.book) + ' index: add the title after the number</span>'} <span class="hint">(${esc(hymn.book)})${sung.length ? " · sung " + sung.length + "×, last " + esc(sung[0]) : " · not sung here before"}</span>`;
    }).join("<br>");
  }
  if (hymns.length) {
    const prev = previousService(B.date, curOrder());
    const previous = prev.svc[slot.key];
    return `<span class="hint">${hymns.length === 1 && hymns[0].title ? esc(hymns[0].title) + " · " : ""}${previous && previous !== slotValue ? "a change from " + esc(previous) + " (" + esc(prev.date) + ")" : previous ? "same as last time" : "carries on to the next " + esc(curOrder())}</span>`;
  }
  const played = (REPERTOIRE[family(slot)] || []).find(x => x[0] === slotValue);
  // done before under this name; else the library's piece, under any name the record has for it (links.csv)
  const known = !played && libFamilies().includes(family(slot)) ? libFind(slotValue) : null;
  const before = played ? played[1].filter(sungOn => sungOn < B.date) : known ? libSung(known) : [];
  return `<span class="hint">${before.length ? `done ${before.length}× before · last ${esc(before[before.length - 1])}` : "not done here before"}</span>${slot.kind === "anthem" || libFamilies().includes(family(slot)) ? libHint(slotValue) + libChoices(slotValue, where || "svc:" + slot.key) : ""}`;
}
function anthemBox(key) {
  const slotValue = (B.svc[key] || "").trim();
  if (!slotValue || isNA(slotValue) || hymnsOf(slotValue).length) return "";
  const anthem = findAnthem(slotValue), pieceTitle = splitPiece(slotValue)[0], id = sid(key);
  return `<details ${anthem ? "" : "open"}><summary class="hint">${anthem ? "Words" + (anthem.source ? " (" + esc(anthem.source) + ")" : "") + ": on file" : "No words on file for this piece yet: paste them here (or leave empty)"}</summary>
    <input type="text" id="asrc-${id}" value="${esc(anthem ? anthem.source : "")}" placeholder="Who wrote the words, or where they come from (optional), e.g. Kolbeinn Tumason (1173–1208) or John 3:16" style="width:100%;margin:6px 0">
    <textarea id="atxt-${id}" style="width:100%;height:${anthem ? Math.min(24, anthem.text.split("\n").length + 1) * 1.45 : 8}em;font-family:inherit;font-size:15px;line-height:1.45">${esc(anthem ? anthem.text : "")}</textarea>
    ${SERVER ? `<button class="small" onclick="saveAnthem('${key}')">Save the words</button> <span class="hint">kept in parish/anthems/, used whenever ${esc(pieceTitle)} comes round again</span>` : ""}</details>${libAddBox(id, slotValue)}`;
}
async function saveAnthem(key) {
  const id = sid(key), [title, composer] = splitPiece(B.svc[key]);
  const source = $("#asrc-" + id).value.trim(), text = $("#atxt-" + id).value;
  const j = await post("/api/anthem", {title, composer, source, text});
  if (!j.ok) { alert(j.error || "could not save"); return; }
  const anthem = findAnthem(B.svc[key]);
  if (anthem) Object.assign(anthem, {source, text}); else SV.anthems.push({title, composer, source, text});
  refreshSlot(key);
}
function wordsHint(slot) {
  const anthem = SV.anthems.find(x => x.file === slot.words) || SV.anthems.find(x => normT(x.title) === normT(slot.words));
  return `<div class="hint">${anthem ? "Words: " + esc(anthem.title) + (anthem.source ? " (" + esc(anthem.source) + ")" : "") : '<span class="warn">no words on file: add parish/anthems/' + esc(slot.words) + '.txt</span>'}</div>`;
}
// what was sung on this day of the lectionary before: the same readings (three years ago, six…) first
function beforeCard() {
  const today = (SV.lect || {})[B.date]; if (!today) return "";
  const readingsOf = key => SV.lect[SV.byDate[key].date] || [];       // services are named by file or date: the day is by date
  const prior = Object.keys(SV.byDate).filter(key => SV.byDate[key].date < B.date && readingsOf(key)[0] === today[0]).sort().reverse();
  if (!prior.length) return "";
  const same = prior.filter(key => readingsOf(key)[1] === today[1]), other = prior.filter(key => readingsOf(key)[1] !== today[1]);
  const one = (serviceKey, open) => {
    const entry = SV.byDate[serviceKey], items = entry.items.filter(([key]) => !["organist", "note"].includes(key) && !PLUGIN_KEYS.has(key));
    return `<details ${open ? "open" : ""} style="margin:4px 0"><summary>${esc(serviceKey)} <span class="hint">· ${esc(readingsOf(serviceKey)[2])}, Year ${esc(readingsOf(serviceKey)[1])}${entry.order !== ORDER_NAMES[0] ? " · " + esc(entry.order) : ""}${entry.noMusic ? " · no music (N/A)" : ""}</span></summary>
      <ul style="margin:4px 0 2px 1.1em;padding:0">${(entry.psalms || []).map(psalm => `<li><span class="hint">Psalm:</span> ${esc(psalm.replace(/\s*\(\)$/, ""))}</li>`).join("")}${items.map(([key, slotValue]) => `<li>${itemText(entry.order, key, slotValue)}</li>`).join("")}</ul></details>`;
  };
  const lastSame = same[0] ? SV.byDate[same[0]] : null;
  return `<details class="card" ${B.beforeOpen ? "open" : ""} ontoggle="B.beforeOpen=this.open"><summary style="color:var(--ink)">Before on ${lectLink(today[2], today[3])} <span class="hint">· ${same.length ? "last with these readings " + esc(same[0]) + ((lastSame.psalms || [])[0] ? ": " + esc(lastSame.psalms[0]) : "") : "not with these readings yet"}${prior.length > 1 ? ` · ${prior.length} times in all` : ""}</span></summary>
    ${same.length ? `<div class="hint">With these readings (Year ${esc(today[1])}):</div>${same.map((serviceKey, i) => one(serviceKey, i === 0)).join("")}` : `<p class="hint" style="margin:0">Not with these readings (Year ${esc(today[1])}) since the record began.</p>`}
    ${other.length ? `<div class="hint" style="margin-top:6px">The same day in other years:</div>${other.map(serviceKey => one(serviceKey, false)).join("")}` : ""}</details>`;
}
// a service in a free order: rows to add, change, move and remove
function seqCard() {
  const order = curOrder(), slots = slotsOf(order);
  const prev = Object.keys(SV.byDate).filter(serviceKey => serviceKey < (B.date || "9999") && SV.byDate[serviceKey].order === order).sort().pop();
  let n = 0;
  const rows = (B.seq || []).map(([key, slotValue], i) => {
    const slot = slots.find(x => x.key === key) || (key === "also" ? {key: "also", label: "Other", kind: "music"} : anySlot(key) || {key: key, label: key, kind: "music"});
    if (slot.kind === "lesson") n++;
    const opts = slots.map(x => `<option value="${esc(x.key)}" ${x.key === key ? "selected" : ""}>${esc(x.label.replace(/\s*\{hymn\|anthem\}/, ""))}</option>`).join("") + `<option value="also" ${key === "also" ? "selected" : ""}>Other (as written)</option>`;
    const list = slot.kind === "lesson" ? "rep-lesson" : slot.kind === "hymn" ? "" : "rep-" + sid(family(slot));
    const placeholders = {lesson: "e.g. Isaiah 40:1-11 (the summary comes from earlier years) or Isaiah 40:1-11 | summary", hymn: "hymn number, e.g. 102", anthem: "Title - Composer (dates), or a hymn number", music: "Title - Composer (dates)"}[slot.kind] || "";
    const hint = slot.kind === "lesson" ? lessonHint(slotValue, n) : slotHint(slot, slotValue, "seq:" + i);
    return `<div class="seqrow"><select onchange="B.seq[${i}][0]=this.value; renderBuilder()">${opts}</select>
      <div><input type="text" class="fill" data-todo="${esc(slot.label.replace(/\s*\{hymn\|anthem\}/, ""))}" value="${esc(slotValue)}" ${list ? `list="${list}"` : ""} placeholder="${esc(placeholders)}" onchange="B.seq[${i}][1]=isNA(this.value) ? 'N/A' : libComplete(this.value); renderBuilder()" style="width:100%">
        <div class="svhint">${hint}</div><div class="svextra">${slot.kind === "anthem" ? seqAnthemBox(i) : libFamilies().includes(family(slot)) ? libAddBox("seq" + i, slotValue, family(slot) === "organ") : ""}</div></div>
      <div class="seqbtn"><span class="link" title="move up" onclick="seqMove(${i},-1)">↑</span> <span class="link" title="move down" onclick="seqMove(${i},1)">↓</span> <span class="link" title="remove" onclick="B.seq.splice(${i},1); renderBuilder()">✕</span></div></div>`;
  }).join("");
  const adds = slots.filter(x => x.repeat || !(B.seq || []).some(([key]) => key === x.key));
  return `<div class="card"><h3 class="ctitle">The service <span class="hint">· ${esc(order)}, in the order it happens</span></h3>
    <p class="hint" style="margin:0 0 12px">Add lessons, hymns, and pieces in any order; ↑ ↓ move them. Lessons are numbered for you (The First Lesson…).${prev ? ` <span class="link" onclick="copySeq('${prev}')">Start from ${esc(prev)}'s order</span>` : ""}</p>
    <div class="svrow organist"><label>Organist</label><div><input type="text" class="fill" data-todo="Organist" placeholder="initials" value="${esc(B.svc.organist || "")}" onchange="setSvc('organist', this.value)" style="width:120px"></div></div>
    ${rows || '<p class="hint">Nothing yet.</p>'}
    <p style="margin:8px 0" class="hint">add: ${adds.map(x => `<span class="link" onclick="B.seq.push(['${x.key}','']); renderBuilder()">${esc(x.label.replace(/\s*\{hymn\|anthem\}/, ""))}</span>`).join(" · ")} · <span class="link" onclick="B.seq.push(['also','']); renderBuilder()">other</span></p>
    ${PLUGINS.rows.map(pluginRow => pluginRow()).join("")}
    <datalist id="rep-lesson">${(SV.lessons || []).map(lesson => `<option value="${esc(lesson.reading)}">${esc(lesson.summary)}</option>`).join("")}</datalist>
  </div>`;
}
function seqMove(i, step) { const j = i + step; if (j < 0 || j >= B.seq.length) return; [B.seq[i], B.seq[j]] = [B.seq[j], B.seq[i]]; renderBuilder(); }
function copySeq(serviceKey) {
  if (B.seq.length && !confirm("Replace this list with " + serviceKey + "'s?")) return;
  B.seq = SV.byDate[serviceKey].items.filter(([key]) => !["organist", "note"].includes(key) && !PLUGIN_KEYS.has(key)).map(([key, slotValue]) => [key, slotValue]); renderBuilder();
}
const ORDINALS = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth", "Eleventh", "Twelfth"];
function lessonKey(ref) { const match = String(ref).replace(/–/g, "-").match(/^\s*((?:\d\s*)?[A-Za-z]+)\s*(\d+)\s*:\s*(\d+)/); return match ? `${match[1].toLowerCase().replace(/ /g, "")} ${match[2]}:${match[3]}` : String(ref).trim().toLowerCase(); }
function lessonHint(slotValue, n) {
  if (!(slotValue || "").trim()) return "";
  let [ref, summary] = slotValue.split("|").map(x => x.trim());
  if (!summary) { const hit = (SV.lessons || []).find(lesson => lessonKey(lesson.reading) === lessonKey(ref)); summary = hit ? hit.summary : ""; }
  return `<span class="hint">The ${ORDINALS[n - 1] || n + "th"} Lesson: ${esc(ref)}${summary ? " (" + esc(summary) + ")" : ' · <span class="warn">no summary yet: add one after a |</span>'}</span>`;
}
function seqAnthemBox(i) {
  const slotValue = (B.seq[i][1] || "").trim(); if (!slotValue || isNA(slotValue) || hymnsOf(slotValue).length) return "";
  const anthem = findAnthem(slotValue);
  const [pieceTitle] = splitPiece(slotValue), id = "seq" + i;
  return `<details><summary class="hint">${anthem ? "Words" + (anthem.source ? " (" + esc(anthem.source) + ")" : "") + ": on file" : "No words on file yet: paste them here"}</summary>
    <input type="text" id="asrc-${id}" value="${esc(anthem ? anthem.source : "")}" placeholder="Who wrote the words, or where they come from (optional), e.g. Kolbeinn Tumason (1173–1208) or John 3:16" style="width:100%;margin:6px 0">
    <textarea id="atxt-${id}" style="width:100%;height:${anthem ? Math.min(24, anthem.text.split("\n").length + 1) * 1.45 : 8}em;font-family:inherit;font-size:15px;line-height:1.45">${esc(anthem ? anthem.text : "")}</textarea>
    ${SERVER ? `<button class="small" onclick="saveSeqAnthem(${i})">Save the words</button>` : ""}</details>${libAddBox(id, slotValue)}`;
}
async function saveSeqAnthem(i) {
  const [title, composer] = splitPiece(B.seq[i][1]), id = "seq" + i;
  const source = $("#asrc-" + id).value.trim(), text = $("#atxt-" + id).value;
  const j = await post("/api/anthem", {title, composer, source, text});
  if (!j.ok) { alert(j.error || "could not save"); return; }
  const anthem = findAnthem(B.seq[i][1]);
  if (anthem) Object.assign(anthem, {source, text}); else SV.anthems.push({title, composer, source, text});
  renderBuilder();
}
function serviceCard() {
  if (!ORDER_NAMES.length) return "";
  if (B.noMusic) return `<div class="card"><h3 class="ctitle">The rest of the service <span class="hint">· ${esc(curOrder())}</span></h3>
    <p class="hint" style="margin:0">There is no music this Sunday (N/A), so the service has no organist, hymns, or pieces to plan. To plan them, untick <i>no music</i> under Options.</p>
    ${PLUGINS.rows.map(pluginRow => pluginRow()).join("")}</div>`;
  if (isSeq()) return seqCard();
  const order = curOrder(), slots = slotsOf(order), prev = previousService(B.date, order);
  const shown = slots.filter(slot => !slot.optional || B.svc[slot.key] || B.showOpt.has(slot.key));
  const hidden = slots.filter(slot => !shown.includes(slot));
  const others = Object.keys(B.svc).filter(key => key !== "organist" && !slots.some(slot => slot.key === key) && (B.svc[key] || "").trim());
  const row = slot => {
    const list = slot.kind === "hymn" || slot.kind === "service" ? "" : "rep-" + sid(family(slot));
    const placeholders = {hymn: "hymn number(s), e.g. 390 or LEVAS 114", anthem: "hymn number, or Title - Composer (dates)", music: "Title - Composer (dates)", service: "e.g. S278"}[slot.kind];
    return `<div class="svrow"><label>${esc(slot.label.replace("{hymn|anthem}", "hymn or anthem"))}</label>
      <div><input type="text" class="fill" data-todo="${esc(slot.label.replace(/\s*\{hymn\|anthem\}/, ""))}" value="${esc(B.svc[slot.key] || "")}" ${list ? `list="${list}"` : ""} placeholder="${placeholders}" onchange="setSvc('${slot.key}', this.value)" style="width:100%">
      <div id="sh-${sid(slot.key)}" class="svhint">${slotHint(slot)}</div>
      <div id="ab-${sid(slot.key)}" class="svextra">${slot.kind === "anthem" ? anthemBox(slot.key) : libFamilies().includes(family(slot)) ? libAddBox(sid(slot.key), B.svc[slot.key], family(slot) === "organ") : ""}${slot.words ? wordsHint(slot) : ""}</div></div></div>`;
  };
  return `<div class="card"><h3 class="ctitle">The rest of the service <span class="hint">· ${esc(order)}</span>${info((serviceOn(B.date) ? "Already planned for this date (the imported record or this Sunday's file). " : "") + "Service music carries on from the last service of this kind unless you change it. The order of service comes from the Service box (or the day), and is set out in services.txt.")}</h3>
    
    <div class="svrow organist"><label>Organist</label><div><input type="text" class="fill" data-todo="Organist" placeholder="initials" value="${esc(B.svc.organist || "")}" onchange="setSvc('organist', this.value)" style="width:120px"></div></div>
    ${shown.map(row).join("")}
    ${others.map(key => row({key: key, label: key + " (not in this order)", kind: (anySlot(key) || {}).kind || "music"})).join("")}
    ${hidden.length ? `<div class="svrow more"><label></label><div class="hint">add: ${hidden.map(slot => `<span class="link" onclick="B.showOpt.add('${slot.key}'); renderBuilder()">${esc(slot.label.replace(/\s*\{hymn\|anthem\}/, ""))}</span>`).join(" · ")}</div></div>` : ""}
    ${PLUGINS.rows.map(pluginRow => pluginRow()).join("")}
  </div>`;
}
function repLists() {
  const fams = [...new Set(Object.keys(REPERTOIRE).concat(libFamilies()))];   // the library's families: the library first (10a-library.js)
  return fams.map(familyName => `<datalist id="rep-${sid(familyName)}">${libFamilies().includes(familyName) ? libOptions(familyName) : REPERTOIRE[familyName].map(entry => `<option value="${esc(entry[0])}">${entry[1].length}× · last ${esc(entry[1][entry[1].length - 1])}</option>`).join("")}</datalist>`).join("");
}
function setSvc(key, slotValue) {
  B.svc[key] = isNA(slotValue) ? "N/A" : libComplete(slotValue);
  if (B.svc[key] !== slotValue.trim()) { renderBuilder(); return; }     // the composer from the library: shown in the box
  refreshSlot(key);
  // the Nunc dimittis usually follows the Magnificat's setting (and the other way round, for a setting of both in the
  // library): the library's name for it there, else the same name with the canticle changed
  const other = {magnificat: "nunc dimittis", "nunc dimittis": "magnificat"}[key];
  if (!other || (B.svc[other] || "").trim() || !slotsOf(curOrder()).some(x => x.key === other)) return;
  const piece = libFind(B.svc[key]), match = B.svc[key].match(/^Magnificat\b(.*)$/i);
  const partner = piece && piece._slots && piece._slots[key] && piece._slots[other] ? libSlotPiece(piece, other) : key === "magnificat" && match ? "Nunc dimittis" + match[1] : "";
  if (partner) { B.svc[other] = partner; renderBuilder(); }
}
function refreshSlot(key) {
  const slot = anySlot(key);
  if (slot) { const hintBox = $("#sh-" + sid(key)); if (hintBox) hintBox.innerHTML = slotHint(slot); const box = $("#ab-" + sid(key)); if (box && slot.kind === "anthem") box.innerHTML = anthemBox(key); else if (box && libFamilies().includes(family(slot))) box.innerHTML = libAddBox(sid(key), B.svc[key], family(slot) === "organ") + (slot.words ? wordsHint(slot) : ""); }
  refreshFile();
}
function refreshFile() { const pre = $("#bfile"); if (pre) pre.textContent = sundayText(); PLUGINS.changed.forEach(notify => notify()); updateTodo(); }
