// ---------- Service planner (psalm builder + the rest of the service) ----------
const SERVICES = [...new Set(Object.keys((PAGE.service || {}).orders || {}).concat(["Eucharist", "Evensong", "Office", "Morning Prayer", "Evening Prayer"]))];
// B: the planner's state. It and SV (10-service.js) keep their short names because parish plugins (plugin.js) use them.
const B = {music: {}, date: "", name: "", label: "", year: "", service: "Eucharist", gloria: "auto", reprint: true, sung: false, noMusic: false,
           psalms: [{spec: "", chants: [{name: "", from: ""}]}], status: "", log: "", files: [], existing: null,
           svc: {}, also: "", note: "", extra: {}, showOpt: new Set(), mode: (() => { try { return localStorage.getItem("precentor-mode") || "service"; } catch (error) { return "service"; } })()};
function setMode(mode) { B.mode = mode; try { localStorage.setItem("precentor-mode", mode); } catch (error) {} renderBuilder(); }
function nextSunday() { const day = new Date(); day.setDate(day.getDate() + ((7 - day.getDay()) % 7 || 7)); return ymd(day); }
function calEntry(date) { return PAGE.calendar.find(day => day.date === date); }
// a psalm tone's intonation: on verse 1 only, unless set to every verse
const intoneDefault = psalm => false;
const intoneEvery = psalm => psalm.intonation ? psalm.intonation === "every" : intoneDefault(psalm);
// verses the lectionary prints in brackets are optional: sung or not as parish.txt says, or as set per psalm
const optOf = psalm => psalm && psalm.optional != null ? psalm.optional : !!PAGE.parish.optional;
// "7-9" or "(10a)" from a citation -> [7, 8, 9] or [10]: the verses one part of it names (a part verse counts whole);
// build.py's parse_verses reads citations the same way for the PDF
function versesIn(part) {
  const [first, last] = part.replace(/[()\sa-d]/g, "").split("-").map(Number), out = [];
  for (let number = first; number <= (last || first); number++) out.push(number);
  return out;
}
function optionalVerses(spec) {
  const match = String(spec || "").match(/:\s*([\d,\-()a-d\s]+)$/); if (!match) return [];
  return match[1].split(",").map(part => part.trim()).filter(part => /^\(.*\)$/.test(part)).flatMap(versesIn);
}
function resolveSpec(spec, optional = true) {
  spec = (spec || "").trim();
  let match = spec.match(/^canticle\s+(\d+)$/i);
  if (match) return TEXTS["Canticle_" + match[1]] ? [{id: "Canticle_" + match[1], verses: null}] : [];
  match = spec.match(/^(?:psalm\s+)?(\d+)(?:\s*:?\s*part\s+(\w+)|\s+([A-Za-z]+))?(?:\s*:\s*([\d,\-()a-d\s]+))?$/i);
  if (!match) return [];
  const base = "Psalm_" + String(+match[1]).padStart(3, "0");
  let verses = null;
  if (match[4]) verses = match[4].split(",").filter(part => optional || !/^\s*\(.*\)\s*$/.test(part)).flatMap(versesIn);
  let ids = match[2] ? [base + "_Part_" + match[2]] : match[3] ? [base + "_V_" + match[3][0].toUpperCase() + match[3].slice(1).toLowerCase()]
          : TEXTS[base] ? [base] : PAGE.texts.filter(entry => entry.id.startsWith(base + "_")).map(entry => entry.id);
  ids = ids.filter(id => TEXTS[id]);
  if (verses) ids = ids.filter(id => TEXTS[id].verses && verses.some(number => number >= TEXTS[id].verses[0] && number <= TEXTS[id].verses[1]));
  return ids.map(id => ({id, verses}));
}
function sundayText() {
  const record = [];
  if (B.label) record.push(`# ${B.label}${B.year ? ", Year " + B.year : ""}`);
  if (B.date) record.push(`date:    ${B.date}`);
  if (B.service !== "Eucharist") record.push(`service: ${B.service}`);
  const musicDone = new Set();            // a chant's music for this service, written once, under its first use
  B.psalms.forEach(psalm => {
    if (!psalm.spec.trim()) return;
    record.push(`psalm:   ${psalm.spec.trim()}`);
    psalm.chants.forEach((chant, i) => {
      const chantName = chant.name.trim(); if (!chantName) return;
      const toneMatch = chantName.match(/^tone[:\s]+(.+)$/i);
      record.push(`${toneMatch ? "tone:    " + toneMatch[1].replace(/\s+/g, "") : "chant:   " + chantName + (chant.shift ? " " + shiftWords(chant.shift) : "")}${i > 0 && chant.from ? " from " + chant.from : ""}`);
      const mine = !toneMatch && (B.music || {})[chantName];
      if (mine && !musicDone.has(chantName)) {
        musicDone.add(chantName);
        Object.entries(mine).forEach(([voice, x]) => record.push(`music:   ${voice} ${x ? x.start + " " + x.body.replace(/\s+/g, " ").trim() : "silent"}`));
      }
    });
    if (psalm.intonation && (psalm.intonation === "every") !== intoneDefault(psalm) && psalm.chants.some(chant => /^tone[:\s]/i.test(chant.name))) record.push(`intonation: ${psalm.intonation === "every" ? "every verse" : "first verse"}`);
    if (optionalVerses(psalm.spec).length && psalm.optional != null && psalm.optional !== !!PAGE.parish.optional) record.push(`optional: ${psalm.optional ? "yes" : "no"}           # ${psalm.optional ? "sing" : "leave out"} the verses in brackets`);
    if (psalm.daggers) record.push(`daggers: ${psalm.daggers.length ? psalm.daggers.join(", ") : "none"}            # this Sunday's †, in place of the text's`);
    Object.keys(psalm.pointing || {}).sort((a, b) => a - b).forEach(n => {      // this Sunday's pointing of a verse
      psalm.pointing[n].split("\n").forEach((lineText, i) => record.push(i ? "         " + lineText.trim() : "verse:   " + lineText));
    });
  });
  if (B.gloria !== "auto") record.push(`gloria:  ${B.gloria}`);
  if (!B.reprint) record.push("reprint: no");
  if (B.sung) record.push("sung:    yes");
  if (B.noMusic) record.push("no music: yes                     # N/A: no music this Sunday");
  else if (B.choir === false) record.push("choir:   no                       # no choir this week: the psalm is said");
  const svc = B.noMusic ? [] : svcLines();   // "Psalm only" hides the rest of the service; it still keeps it
  if (svc.length) record.push("", "# The rest of the service", ...svc);
  return record.join("\n") + "\n";
}
function parseSunday(text) {
  B.psalms = []; B.music = {}; B.service = "Eucharist"; B.gloria = "auto"; B.reprint = true; B.sung = false; B.choir = true; B.noMusic = false; B.svc = {}; B.also = ""; B.note = ""; B.extra = {};
  const alsoL = [], noteL = [], seqL = [];
  let verse = null;                              // a verse: line, collecting its indented lines
  const endVerse = () => { if (verse && B.psalms.length) { const parsed = parseVerseBlock(verse.join("\n")); const psalm = B.psalms[B.psalms.length - 1]; if (parsed) psalm.pointing = Object.assign({}, psalm.pointing, {[parsed[0]]: verse.join("\n")}); } verse = null; };
  text.split("\n").forEach(raw => {
    const line = raw.split("#")[0].trim(); if (!line) return;
    if (verse && /^[ \t]/.test(raw)) { verse.push("    " + line); return; }
    endVerse();
    const i = line.indexOf(":"); if (i < 0) return;
    const key = line.slice(0, i).trim().toLowerCase(), value = line.slice(i + 1).trim();
    if (key === "service") B.service = value;
    else if (key === "gloria") B.gloria = /^(y|yes|true|on)$/i.test(value) ? "yes" : "no";
    else if (key === "reprint") B.reprint = !/^(n|no|false|off)$/i.test(value);
    else if (key === "sung") B.sung = /^(y|yes|true|on)$/i.test(value);
    else if (key === "choir") B.choir = !/^(n|no|false|off|none)$/i.test(value);
    else if (key === "no music") B.noMusic = /^(y|yes|true|on)$/i.test(value);
    else if (key === "psalm") B.psalms.push({spec: value, chants: [], daggers: null});
    else if (key === "verse" && B.psalms.length) verse = [value];
    else if (key === "intonation" && B.psalms.length) B.psalms[B.psalms.length - 1].intonation = /^(every|all|yes)/i.test(value) ? "every" : "first";
    else if (key === "optional" && B.psalms.length) B.psalms[B.psalms.length - 1].optional = /^(y|yes|true|on|sing|include)$/i.test(value);
    else if ((key === "daggers" || key === "dagger") && B.psalms.length) B.psalms[B.psalms.length - 1].daggers = /^(none|no|-)?$/i.test(value) ? [] : value.split(/[\s,]+/).map(x => parseInt(x.replace(/[^0-9]/g, ""))).filter(x => x);
    else if (SVC_ALIAS[key] || SVC_KEYS.has(key)) { B.svc[SVC_ALIAS[key] || key] = value; if (key !== "organist") seqL.push([SVC_ALIAS[key] || key, value]); }
    else if (key === "also") { alsoL.push(value); seqL.push(["also", value]); }
    else if (key === "note") noteL.push(raw.slice(raw.indexOf(":") + 1).trim());
    else if (PLUGIN_KEYS.has(key)) B.extra[key] = (B.extra[key] ? B.extra[key] + "\n" : "") + raw.slice(raw.indexOf(":") + 1).trim();
    else if (key === "music" && B.psalms.length) {        // a voice of the chant above, as this service has it
      const slots = B.psalms[B.psalms.length - 1].chants, lastChant = slots[slots.length - 1], match = value.match(/^(\w+_notes)\s+(silent|(\S+)\s+(.+))$/);
      if (lastChant && lastChant.name && match) (B.music[lastChant.name] = B.music[lastChant.name] || {})[match[1]] = match[2] === "silent" ? null : {start: match[3], body: match[4].replace(/\\bar "\|\|"\s*/g, '\\bar "||"\n').trim()};
    }
    else if ((key === "chant" || key === "tone") && B.psalms.length) { const match = value.match(/^(.+?)(?:\s+from\s+(\d+))?$/); if (match) { const ref = key === "tone" ? {name: "tone " + match[1], shift: 0} : chantRef(match[1]); B.psalms[B.psalms.length - 1].chants.push({name: ref.name === "???" ? "" : ref.name, from: match[2] || "", shift: ref.shift}); } }
  });
  endVerse();
  B.also = alsoL.join("\n"); B.note = noteL.join("\n"); B.seq = seqL;
  B.psalms.forEach(psalm => { if (!psalm.chants.length) psalm.chants.push({name: "", from: ""}); });
  if (!B.psalms.length) B.psalms = [{spec: "", chants: [{name: "", from: ""}]}];
}
function specOf(id) {
  let match = id.match(/^Psalm_(\d+)_Part_(\w+)$/); if (match) return `${+match[1]} Part ${match[2]}`;
  match = id.match(/^Psalm_(\d+)_V_(\w+)$/); if (match) return `${+match[1]} ${match[2]}`;
  match = id.match(/^Psalm_(\d+)$/); if (match) return String(+match[1]);
  match = id.match(/^Canticle_(\d+)$/); return match ? "Canticle " + match[1] : id;
}
function buildThisPsalm(id) {
  // the Psalm builder on its own: no date, no service, just this text and a chant
  B.mode = "psalm"; try { localStorage.setItem("precentor-mode", "psalm"); } catch (error) {}
  B.started = true; B.date = ""; B.label = ""; B.year = ""; B.service = "Eucharist"; B.existing = null; B.files = []; B.status = ""; B.log = ""; B.pdf = "";
  B.name = id.toLowerCase().replace(/_/g, "-"); B.svc = {}; B.also = ""; B.note = ""; B.extra = {}; PLUGINS.reset.forEach(reset => reset()); B.sung = false; B.choir = true; B.noMusic = false;
  B.psalms = [{spec: specOf(id), chants: [{name: "", from: ""}], daggers: null, open: true}]; B.music = {};
  document.querySelector('nav button[data-tab="builder"]').click();
}
async function setDate(date) {
  if (!date) {                                    // no date: keep the psalm, drop the day
    B.date = ""; B.label = ""; B.year = ""; B.existing = null; PLUGINS.reset.forEach(reset => reset());
    if (!B.name || /^\d{4}-/.test(B.name)) B.name = "psalm";
    renderBuilder(); return;
  }
  B.date = date; PLUGINS.reset.forEach(reset => reset()); B.name = date || (B.name && !/^\d{4}-/.test(B.name) ? B.name : "psalm"); B.status = ""; B.log = ""; B.files = []; B.existing = null; B.sung = false; B.choir = true; B.noMusic = false; B.pdf = "";
  const day = calEntry(date);
  B.label = day ? day.label : ""; B.year = day ? day.year : "";
  const opts = day ? day.options.filter(option => option.texts.length) : [];
  const pick = opts.find(option => option.track === "Track " + PAGE.parish.track) || opts[0];
  B.psalms = [{spec: pick ? pick.spec : "", chants: [{name: "", from: ""}], daggers: null}]; B.music = {};
  B.service = day && /Ash Wednesday|Good Friday|Maundy|Vigil/.test(day.label) ? day.label : "Eucharist";
  prefillService(date);
  PLUGINS.reset.forEach(reset => reset());
  if (SERVER) {
    try { const j = await (await fetch("/api/sunday?name=" + encodeURIComponent(date))).json(); if (j.exists && B.date === date) B.existing = j.text; } catch (error) {}   // not if another day was chosen meanwhile
  }
  renderBuilder();
}
const TONE_NAMES = (PAGE.tones || []).map(tone => tone.name);
const TONE_OF = {}; (PAGE.toneGroups || []).forEach(group => group.endings.forEach(n => TONE_OF[n.toLowerCase()] = group));
// a tone and then one of its endings, for a chant box (onpick gets e.g. "tone 1g2")
function toneMenus(current, onpick) {
  const cur = (current || "").replace(/^tone[:\s]*/i, "").toLowerCase(), group = TONE_OF[cur];
  const ends = {}; (PAGE.tones || []).forEach(tone => ends[tone.name] = tone);
  return `<select onchange="const g = (PAGE.toneGroups || [])[this.value]; if (g) (${onpick})('tone ' + g.endings[0])">
      <option value="">${group ? "" : "tone…"}</option>${(PAGE.toneGroups || []).map((x, i) => `<option value="${i}" ${x === group ? "selected" : ""}>${esc(x.label)}</option>`).join("")}</select>
    ${group && group.endings.length > 1 ? `<select onchange="(${onpick})('tone ' + this.value)">${group.endings.map(n => `<option value="${esc(n)}" ${n.toLowerCase() === cur ? "selected" : ""}>ending ${esc(ends[n].ending)}</option>`).join("")}</select>` : ""}`;
}
function chantOptions() { return TONE_NAMES.map(tone => `<option value="tone ${tone}">plainchant psalm tone</option>`).join("") + PAGE.chants.map(chant => `<option value="${esc(chant.id)}">${esc(CN(chant.id))}${val(chant, "mood").length ? " · " + esc(val(chant, "mood").join(", ")) : ""}</option>`).join(""); }
function renderBuilder() {
  if (!B.date && !B.started) { B.started = true; setDate(nextSunday()); return; }
  B.started = true;
  const day = calEntry(B.date);
  const recent = recentChants(B.date);
  const text = sundayText();
  if (B.pdf && B.pdfText !== text) B.pdf = "";        // the PDF no longer matches: fall back to the quick preview
  $("#tab-builder").innerHTML = `${layoutOpen("builder")}
      <h3>Planning</h3><div class="seg"><button class="${B.mode !== "psalm" ? "on" : ""}" onclick="setMode('service')">Whole service</button><button class="${B.mode === "psalm" ? "on" : ""}" onclick="setMode('psalm')">Psalm only</button></div>
      <h3>Day</h3><input type="date" id="bdate" value="${esc(B.date)}" style="width:100%">
      <p class="hint" style="margin:6px 0">${swatch(B.date)}${day ? lectLink(day.label + " · Year " + day.year, ((SV.lect || {})[B.date] || [])[3]) : B.date ? "This date is not in the calendar, so type the psalm yourself." : "With no date, this is a psalm on its own (for a rehearsal or a one-off). Name the file below."}${B.mode === "psalm" && B.date ? ` <span class="link" onclick="setDate('')">no date</span>` : ""}</p>
      <h3>File name ${info("Use e.g. " + (B.date || "2026-12-24") + "-midnight for a second service that day.")}</h3><input type="text" id="bname" value="${esc(B.name)}" style="width:100%">

      <h3>Service</h3><select id="bservice">${[...new Set(SERVICES.concat([B.service]))].map(service => `<option ${service === B.service ? "selected" : ""}>${esc(service)}</option>`).join("")}</select>
      <h3>Gloria Patri</h3><select id="bgloria">${[["auto", "by service"], ["yes", "yes"], ["no", "no"]].map(([value, label]) => `<option value="${value}" ${B.gloria === value ? "selected" : ""}>${label}</option>`).join("")}</select>
      <h3>Options</h3><label class="hint"><input type="checkbox" id="breprint" ${B.reprint ? "checked" : ""}> reprint chant at top of page</label><br>
      <label class="hint"><input type="checkbox" id="bsung" ${B.sung ? "checked" : ""}> sung (confirmed): counts in the history</label><br>
      <label class="hint"><input type="checkbox" id="bnochoir" ${B.choir === false || B.noMusic ? "checked" : ""} ${B.noMusic ? "disabled" : ""}> no choir this week (the psalm is said)</label><br>
      <label class="hint"><input type="checkbox" id="bnomusic" ${B.noMusic ? "checked" : ""}> no music this Sunday (N/A)</label>
    </aside><div class="planner">
    <p id="todo" class="todo"></p>
    <div class="pgroup">
    ${B.existing !== null ? `<div class="card"><b style="font-weight:normal">${esc(B.name)}.txt already exists.</b> <span class="link" onclick="loadExisting()">Load it</span> or carry on to replace it.</div>` : ""}
    ${day && day.options.length ? `<p class="count" style="margin:2px 0 12px">Appointed: ${day.options.map(option =>
      `<span class="link" onclick="usePsalm('${esc(option.spec)}')">${option.track ? esc(option.track) + ": " : ""}${/^\d/.test(option.spec) ? "Psalm " : ""}${esc(option.spec)}</span>${option.texts.length ? "" : ` <span class="hint">(${/^\d/.test(option.spec) ? esc(option.error || "no text yet") : "not in the library yet"})</span>`}`).join(" · ")}${info("Click one to use it." + (PAGE.parish.name ? " " + PAGE.parish.name + " uses" : " Default:") + " Track " + PAGE.parish.track + " after Pentecost (parish.txt).")}</p>` : ""}
    ${B.psalms.map((psalm, psalmIndex) => psalmBlock(psalm, psalmIndex, recent)).join("")}
    <p class="addmore"><span class="link" onclick="addPsalm()">+ another psalm</span></p>
    </div>
    <div class="pgroup tight">
    <div class="card"><details ${B.previewOpen ? "open" : ""} ontoggle="B.previewOpen=this.open"><summary>Preview</summary>
      ${SERVER ? `<p style="margin:8px 0"><button class="small" ${B.busy ? "disabled" : ""} onclick="pdfPreview()">${B.busy && /PDF preview/.test(B.status) ? "Making the PDF…" : "Exact PDF preview"}</button> <span class="hint">LilyPond takes a few seconds</span></p>` : ""}
      ${B.pdf ? `<p style="margin:4px 0"><a href="/${encodeURI(B.pdf)}" target="_blank">Open the PDF in its own tab</a> · <span class="link" onclick="B.pdf=''; renderBuilder()">back to the quick preview</span></p>
        <iframe src="/${encodeURI(B.pdf)}?t=${Date.now()}" style="width:100%;height:80vh;border:1px solid var(--line);border-radius:6px;background:#fff"></iframe>` : quickPreview()}
    </details></div>
    ${B.mode === "psalm" ? "" : beforeCard()}
    </div>
    ${B.mode === "psalm" ? "" : `<div class="pgroup">${serviceCard()}</div>`}
    <div class="pgroup">
    <div class="card"><h3 class="ctitle">Save and build</h3>
      <p style="margin:0">
        <button class="small primary" onclick="saveSunday()">${SERVER ? "Save" : "Save file…"}</button>
        ${SERVER ? `<button class="small" ${B.busy ? "disabled" : ""} onclick="checkSunday()">Save &amp; check</button>
        <button class="small primary" ${B.busy ? "disabled" : ""} onclick="buildSunday(false)">Save &amp; build PDF + images</button>
        <button class="small" ${B.busy ? "disabled" : ""} onclick="buildSunday(true)">PDF only</button>
        <button class="small" onclick="downloadSummary()" title="A short text file of every service planned from today on: the day, the psalm and chant, the hymns, anthems, and organ music">Summary (.txt)</button>` : ""}
      </p>
      ${SERVER ? "" : `<p class="hint">Saving writes parish/sundays/${esc(B.name)}.txt (Chrome/Edge) or downloads it. To check and build from here, open the browser with the Precentor launcher (or <code>python tools/serve.py</code>).</p>`}
      ${B.status ? `<p><b style="font-weight:normal">${esc(B.status)}</b></p>` : ""}
      ${B.log ? `<pre style="font: 13px/1.45 ui-monospace, Menlo, Consolas, monospace; white-space: pre-wrap; background: var(--bg); padding: 8px; border-radius: 6px">${esc(B.log)}</pre>` : ""}
      ${B.files.length ? `<p>${B.files.map(file => `<a href="/${encodeURI(file)}" target="_blank">${esc(file.split("/").pop())}</a>`).join(" · ")}</p>` : ""}
      <details class="filebox" ${B.fileOpen ? "open" : ""} ontoggle="B.fileOpen=this.open"><summary>The file: ${esc(B.name)}.txt</summary>
        <pre id="bfile">${esc(text)}</pre></details>
    </div>
    ${B.mode === "psalm" ? "" : PLUGINS.cards.map(card => card()).join("")}
    </div></div></div>
    <datalist id="chantlist">${chantOptions()}</datalist>
    ${repLists()}`;
  $("#bdate").onchange = event => setDate(event.target.value);
  $("#bname").onchange = event => { B.name = event.target.value.trim() || B.date || "psalm"; renderBuilder(); };
  $("#bservice").onchange = event => {
    B.service = event.target.value;
    const keep = new Set(slotsOf(curOrder()).map(x => x.key));          // drop service music the new order doesn't have
    Object.keys(B.svc).forEach(key => { const slotInfo = anySlot(key); if (slotInfo && slotInfo.kind === "service" && !keep.has(key)) delete B.svc[key]; });
    carryService(); renderBuilder();
  };
  $("#bgloria").onchange = event => { B.gloria = event.target.value; renderBuilder(); };
  $("#breprint").onchange = event => { B.reprint = event.target.checked; renderBuilder(); };
  $("#bsung").onchange = event => { B.sung = event.target.checked; renderBuilder(); };
  $("#bnochoir").onchange = event => { B.choir = !event.target.checked; renderBuilder(); };
  $("#bnomusic").onchange = event => { B.noMusic = event.target.checked; renderBuilder(); };
  $("#tab-builder").oninput = event => { if (event.target.matches("input.fill")) updateTodo(); };
  updateTodo();
}
// the fields still empty, at the top of the planner: each one a link that goes to it
// no choir, or no music at all: the psalm is said, with no chant to choose
const saidOnly = () => B.choir === false || !!B.noMusic;
const todoFields = () => [...document.querySelectorAll("#tab-builder input.fill")].filter(x => !x.value.trim());
function updateTodo() {
  const element = $("#todo"); if (!element) return;
  const empty = todoFields();
  element.classList.toggle("done", !empty.length);
  if (B.noMusic && B.mode !== "psalm") { element.innerHTML = "✓ No music this Sunday (N/A)."; return; }
  element.innerHTML = empty.length ? `<b>${empty.length} still empty:</b> ${empty.map((x, i) => `<span class="link" onclick="todoGo(${i})">${esc(x.dataset.todo)}</span>`).join(" · ")}`
    : "✓ Everything is filled in.";
}
function todoGo(i) { const x = todoFields()[i]; if (x) { x.scrollIntoView({block: "center", behavior: "smooth"}); x.focus({preventScroll: true}); } }

// pointed text as HTML
function pointedLine(source) {
  // mark the pointing with placeholders first, then escape, then turn placeholders into markup
  source = source.replace(/(\S+)- \| -(\S+)/g, "$1\u0001$2").replace(/(\S+)- \| (\S+)/g, "$1-\u0001$2")
       .replace(/(\S+)- \. -(\S+)/g, "$1\u0004$2")
       .replace(/(^|\s)\|\s/g, "$1\u0001").replace(/\s\.\s/g, " \u0004 ")
       .replace(/=([^\s\u0001]+)/g, "\u0002$1\u0003");
  let html = esc(source).replace(/&quot;/g, '"');
  html = html.replace(/(^|[\s\u0001\u0002])"(?=\S)/g, "$1“").replace(/"/g, "”").replace(/(^|[\s\u0001\u0002])'(?=\w)/g, "$1‘").replace(/'/g, "’");
  html = html.replace(/\bLORD/g, 'L<span class="sc">ord</span>').replace(/\bGOD\b/g, 'G<span class="sc">od</span>');
  return html.replace(/\u0001/g, '<span class="pbar"></span>').replace(/\u0004/g, "·")
          .replace(/\u0002/g, '<span class="held">').replace(/\u0003/g, "</span>");
}
function pointedHTML(body, verses, psalmIndex, textId) {
  // pi given: the verse numbers can be clicked to put a † on the verse or take it off (this Sunday only);
  // textId given too (with the launcher): ✎ beside a verse edits its pointing there and then
  const verseNumber = (n, dag) => psalmIndex === undefined || n === "" ? `<span class="vn">${dag ? "† " : ""}${esc(n)}</span>`
    : `<span class="vn vclick" title="click: † on this verse or off (this file only)" onclick="toggleDagger(${psalmIndex}, ${n})">${dag ? "† " : ""}${esc(n)}</span>`;
  const textEntry = textId && PAGE.texts.find(x => x.id === textId);
  const own = n => psalmIndex !== undefined && (B.psalms[psalmIndex].pointing || {})[n];
  const pen = n => textEntry && SERVER && n !== "" ? (own(n) ? ' <span class="changed" title="Pointed differently for this service">✱</span>' : "") +
    ` <span class="link pen" title="Change this verse's pointing for this service" onclick="startEdit(${JSON.stringify(n)}, '${esc(textId)}', renderBuilder, {pi: ${psalmIndex}})">✎</span>` : "";
  return '<div class="ptext">' + body.filter(verseRow => !verses || verses.includes(verseRow[0]) || verseRow[0] === "").map(([n, dag, lines]) =>
    textEntry && editing(textId, n) ? verseEditor(textEntry, textEntry.body.find(x => x[0] === n)) :
    `<div class="v">${lines.map((lineText, i) => `<div class="${i === 0 ? "" : lineText[2] ? "wrap" : lineText[1] === 2 ? "l2" : "l1"}">${i === 0 ? verseNumber(n, dag) : ""}${pointedLine(lineText[0])}${i === lines.length - 1 ? pen(n) : ""}</div>`).join("")}</div>`).join("") + "</div>";
}
// second-half repeats (†): the text's own, or this Sunday's
function textDaggers(res) { return textBody(res).flatMap(seg => seg.body.filter(verseRow => verseRow[1]).map(verseRow => verseRow[0])); }
function withDaggers(body, daggers) { return daggers ? body.map(verseRow => [verseRow[0], daggers.includes(verseRow[0]) ? 1 : 0, verseRow[2]]) : body; }
function toggleDagger(psalmIndex, n) {
  const psalm = B.psalms[psalmIndex], res = resolveSpec(psalm.spec, optOf(psalm));
  const orig = textDaggers(res), cur = new Set(psalm.daggers || orig);
  cur.has(n) ? cur.delete(n) : cur.add(n);
  const list = [...cur].sort((a, b) => a - b);
  psalm.daggers = list.join() === orig.slice().sort((a, b) => a - b).join() ? null : list;
  psalm.open = true; renderBuilder();
}
function fitReport(psalm, psalmIndex) {
  // the same check as the build: does each double-chant section come out even?
  const res = resolveSpec(psalm.spec, optOf(psalm)); if (!res.length) return "";
  const verses = textBody(res, psalm).flatMap(seg => withDaggers(seg.body, psalm.daggers)).filter(verseRow => verseRow[0] !== "");
  let chants = psalm.chants.filter(chant => chant.name).map((chant, i) => ({name: chant.name, from: i === 0 ? verses[0][0] : +chant.from}));
  if (!chants.length) { const prev = B.psalms.slice(0, psalmIndex).reverse().map(earlier => earlier.chants.filter(chant => chant.name).pop()).find(Boolean); if (prev) chants = [{name: prev.name, from: verses[0][0]}]; }
  const out = [];
  chants.forEach((chant, i) => {
    if (i > 0 && !chant.from) { out.push(`<span class="warn">⚠ say from which verse ${esc(CN(chant.name))} starts</span>`); return; }
    const to = i + 1 < chants.length ? (chants[i + 1].from || 1e9) : 1e9, details = CHANTS[chant.name];
    const inRange = verses.filter(verseRow => verseRow[0] >= chant.from && verseRow[0] < to);
    if (!details || !inRange.length) return;
    if (details.quad) {                                 // four verses to the chant; a psalm may end partway (the book says where)
      const left = inRange.length % 4;
      out.push(left ? `<span class="warn">⚠ ${esc(chant.name)}: ends after verse ${left} of the quadruple chant</span>` : `<span class="hint">✓ the verses fit ${esc(chant.name)} (quadruple)</span>`);
      return;
    }
    if (!details.double) { if (inRange.some(verseRow => verseRow[1])) out.push(`<span class="warn">⚠ † in a single chant (${esc(chant.name)}): sung as ordinary verses</span>`); return; }
    let half = 1; const probs = [];
    inRange.forEach(verseRow => { if (verseRow[1]) { if (half !== 1) probs.push(`† at v. ${verseRow[0]} falls on the second half`); return; } half = half === 1 ? 2 : 1; });
    if (half !== 1) probs.push("ends in the middle of the chant: put a † on one verse (click its number in the text)");
    out.push(probs.length ? `<span class="warn">⚠ ${esc(chant.name)}: ${probs.join("; ")}</span>` : `<span class="hint">✓ the verses fit ${esc(chant.name)} (double)</span>`);
  });
  return out.join("<br>");
}
function textBody(res, psalm) {
  // p given: with that psalm's pointing for this service in place of the text's (B.psalms[pi].pointing)
  const own = n => psalm && psalm.pointing && psalm.pointing[n] && parseVerseBlock(psalm.pointing[n]);
  return res.map(piece => ({id: piece.id, title: TEXTS[piece.id].title,
    body: TEXTS[piece.id].body.filter(verseRow => !piece.verses || piece.verses.includes(verseRow[0])).map(verseRow => own(verseRow[0]) || verseRow)}));
}

// quick preview of the whole page, without LilyPond
function quickPreview() {
  const out = [];
  let lastMusic = null;
  const gloria = B.gloria === "yes" || (B.gloria === "auto" && /office|evensong|morning prayer|evening prayer/i.test(B.service));
  B.psalms.forEach((psalm, psalmIndex) => {
    const res = resolveSpec(psalm.spec, optOf(psalm)); if (!res.length) return;
    const chants = psalm.chants.filter(chant => chant.name).map((chant, i) => ({name: chant.name, shift: chant.shift || 0, from: i === 0 ? null : +chant.from || null}));
    if (!chants.length && lastMusic) chants.push({...lastMusic, from: null});
    textBody(res, psalm).map(seg => ({...seg, body: withDaggers(seg.body, psalm.daggers)})).forEach((seg, segmentIndex) => {
      seg.body.forEach((verseRow, verseIndex) => {
        const starts = chants.filter((chant, i) => (i === 0 && psalmIndex >= 0 && segmentIndex === 0 && verseIndex === 0) || (chant.from === verseRow[0]));
        starts.forEach(chant => { out.push(musicHTML(chant.name, chant.shift)); lastMusic = chant; });
        if (verseIndex === 0) out.push(`<h2 style="font-weight:normal;margin:10px 0 0">${esc(seg.title)} <span class="latin">${esc(TEXTS[seg.id].latin)}</span></h2>`);
        out.push(pointedHTML([verseRow]));
      });
    });
  });
  const lastText = (() => { const psalm = [...B.psalms].reverse().find(candidate => resolveSpec(candidate.spec, optOf(candidate)).length); const pieces = psalm ? resolveSpec(psalm.spec, optOf(psalm)) : []; return pieces.length ? TEXTS[pieces[pieces.length - 1].id] : null; })();
  if (gloria && PAGE.gloria.length && !(lastText && lastText.noGloria)) out.push(pointedHTML(PAGE.gloria));     // the Te Deum and others take none
  return out.join("") || '<p class="hint">Choose a psalm to see it here.</p>';
}
function musicHTML(name, shift = 0) {
  const toneMatch = name.match(/^tone[:\s]+(.+)$/i);
  if (toneMatch) return `<div class="pv-music"><div class="pv-credit">Tone ${esc(toneMatch[1])}</div><p class="hint">(The tone and the first verse set to it appear in the PDF.)</p></div>`;
  const chant = CHANTS[name];
  if (!chant) return `<p class="hint">${esc(name)}: not in the catalog</p>`;
  const mine = (B.music || {})[chant.id];
  return `<div class="pv-music"><div class="pv-credit">${esc(chant.composer)}${chant.years ? " (" + esc(chant.years) + ")" : ""}</div>
    ${mine && SERVER ? serviceImg(chant.id, shift, mine) : shift && SERVER ? transposedImg(chant.id, shift) : chant.img ? `<img src="${esc(chantImg(chant))}" alt="${esc(chant.id)}">` : esc(chant.id)}
    ${shift ? `<p class="hint">${SERVER ? `In ${esc(keyAt(chant, shift))} (${shiftWords(shift)}), as the PDF prints it.` : `Shown as written; the PDF prints it in ${esc(keyAt(chant, shift))} (${shiftWords(shift)}).`}</p>` : ""}
    ${mine ? `<p class="hint" style="margin:2px 0"><span class="changed">✱</span> changed for this service: ${esc(musicChanges(mine))}. The chant itself is unchanged.</p>` : ""}
    ${SERVER ? `<p class="hint" style="margin:2px 0"><span class="link" onclick="editMusic('${esc(chant.id)}', renderBuilder, {service: true})">${mine ? "change it further" : "change the music for this service"}</span>${mine
      ? ` · <span class="link" onclick="delete B.music['${esc(chant.id)}']; renderBuilder()">put the chant's own music back</span>` : ""}</p>` : ""}</div>`;
}
const VOICE_NAMES = {S_notes: "soprano", A_notes: "alto", T_notes: "tenor", B_notes: "bass", Unison_notes: "unison", Descant_notes: "descant"};
const musicChanges = music => Object.entries(music).map(([voice, x]) => (VOICE_NAMES[voice] || voice) + (x ? " changed" : " silent")).join(", ");
// a chant as this service has it (its music: lines), drawn by the launcher: like transposedImg
function serviceImg(id, shift, mine) {
  const cacheKey = id + "@" + shift + "@" + JSON.stringify(mine);
  if (TRANS[cacheKey]) return `<img src="${esc(TRANS[cacheKey])}" alt="${esc(id)} as changed for this service">`;
  post("/api/chant/open", {name: id}).then(j => {
    if (!j.ok) return;
    j.parts.voices.forEach(voice => { if (voice.var in mine) Object.assign(voice, mine[voice.var] ? {start: mine[voice.var].start, body: mine[voice.var].body} : {body: ""}); });
    return post("/api/chant/preview", {name: id, shift, parts: j.parts});
  }).then(j => {
    if (!j || !j.ok) return;
    TRANS[cacheKey] = j.img;
    document.querySelectorAll(`img[data-trans="${CSS.escape(cacheKey)}"]`).forEach(element => { element.src = j.img; element.style.opacity = 1; });
  });
  return `<img data-trans="${esc(cacheKey)}" src="${esc(chantImg(CHANTS[id]))}" alt="${esc(id)}" style="opacity:.35">`;
}
// a chant transposed, drawn by the launcher once and kept: an <img> filled in when the picture comes
const TRANS = {};
function transposedImg(id, shift) {
  const cacheKey = id + "@" + shift;
  if (TRANS[cacheKey]) return `<img src="${esc(TRANS[cacheKey])}" alt="${esc(id)} ${shiftWords(shift)}">`;
  post("/api/chant/preview", {name: id, shift}).then(j => {
    if (!j.ok) return;
    TRANS[cacheKey] = j.img;
    document.querySelectorAll(`img[data-trans="${CSS.escape(cacheKey)}"]`).forEach(element => { element.src = j.img; element.style.opacity = 1; });
  });
  return `<img data-trans="${esc(cacheKey)}" src="${esc(chantImg(CHANTS[id]))}" alt="${esc(id)}" style="opacity:.35">`;
}
// one job at a time: while the launcher checks or builds, the buttons wait (a second click does nothing)
async function busy(task) {
  if (B.busy) return;
  B.busy = true; renderBuilder();
  try { await task(); } catch (error) { B.status = "Something went wrong:"; B.log = String(error); }
  finally { B.busy = false; renderBuilder(); }
}
function pdfPreview() { return busy(pdfPreviewNow); }
async function pdfPreviewNow() {
  if (!(await saveSunday())) return;
  B.status = "Making the PDF preview…"; B.log = ""; B.pdf = ""; renderBuilder();
  const j = await post("/api/build", {name: B.name, pdfOnly: true});
  B.status = j.ok ? "" : "The build stopped:"; B.log = j.ok ? "" : (j.log || j.error);
  B.pdf = j.ok ? (j.files || []).find(file => file.endsWith(".pdf")) || "" : "";
  B.pdfText = sundayText();
  B.files = j.files || [];
  B.previewOpen = true; renderBuilder();
}

// chant picker
const PICKER = {pi: 0, ci: 0, q: "", moods: new Set(), mode: "", key: "", sd: "", minRating: 0, pin: "", tone: ""};
SORTS.picker = {levels: sortLevels("picker", [{f: "match", d: -1}, {f: "rating", d: -1}, {f: "stale", d: 1}]), render: () => renderPicker()};
function openPicker(psalmIndex, chantIndex) {
  PICKER.pi = psalmIndex; PICKER.ci = chantIndex;
  dlg.classList.add("wide");
  renderPicker(); dlg.showModal();
}
function renderPicker() {
  const psalm = B.psalms[PICKER.pi];
  const res = resolveSpec(psalm.spec, optOf(psalm));
  const mood = overlapMoods(res.map(piece => piece.id), res.length && res[0].verses);
  const recent = recentChants(B.date);
  let list = PAGE.chants.map(chant => ({c: chant, ...score(mood, val(chant, "mood"))})).filter(({c: chant}) => {
    const moods = val(chant, "mood"), rating = val(chant, "rating") || 0;
    if (PICKER.q && !(chant.id + " " + chant.composer + " " + chant.label).toLowerCase().includes(PICKER.q)) return false;
    if (PICKER.moods.size && ![...PICKER.moods].some(tag => moods.includes(tag))) return false;
    if (PICKER.mode === "other" ? ["Major", "Minor"].includes(chant.mode) : PICKER.mode && chant.mode !== PICKER.mode) return false;
    if (PICKER.key && keyName(chant) !== PICKER.key) return false;
    if (PICKER.sd && PICKER.sd !== sdCode(chant)) return false;
    return rating >= PICKER.minRating && pinFilter(chant, PICKER.pin);
  });
  list.sort(sortCompare(SORTS.picker.levels, x => x.c));
  $("#dlgbody").innerHTML = `<h2 style="font-weight:normal;margin:6px 0">Choose a chant for ${esc(psalm.spec ? "Psalm " + psalm.spec : "this psalm")}
      ${mood.length ? '<span style="font-size:15px">' + mood.map(tag => chip(tag)).join(" ") + "</span>" : ""}</h2>
    <div class="pick"><div>
      <input type="search" id="pq" placeholder="Composer or chant" value="${esc(PICKER.q)}" style="width:100%">
      <h3 class="hint" style="margin:10px 0 4px">Mood</h3>${PAGE.vocabulary.map(group => `<div class="row" style="margin-bottom:5px">${group.tags.map(tag =>
        `<button class="chip g-${esc(group.group)} ${PICKER.moods.has(tag) ? "on" : ""}" data-pm="${esc(tag)}">${esc(tag)}</button>`).join("")}</div>`).join("")}
      <h3 class="hint" style="margin:10px 0 4px">Key</h3><select id="pkey"><option value="">any</option>${KEYS_PRESENT.map(key => `<option ${PICKER.key === key ? "selected" : ""}>${esc(key)}</option>`).join("")}</select>
      <h3 class="hint" style="margin:10px 0 4px">Mode</h3><select id="pmode"><option value="">any</option>${["Major", "Minor"].map(mode => `<option ${PICKER.mode === mode ? "selected" : ""}>${mode}</option>`).join("")}<option value="other" ${PICKER.mode === "other" ? "selected" : ""}>modal / other</option></select>
      <h3 class="hint" style="margin:10px 0 4px">Single, double, or quadruple</h3><select id="psd"><option value="">any</option><option value="s" ${PICKER.sd === "s" ? "selected" : ""}>single</option><option value="d" ${PICKER.sd === "d" ? "selected" : ""}>double</option><option value="q" ${PICKER.sd === "q" ? "selected" : ""}>quadruple</option></select>
      <h3 class="hint" style="margin:10px 0 4px">Pinned</h3><select id="ppin">${[["", "all chants"], ["favorite", "favorites"], ["to try", "to try"], ["to check", "to check"]].map(([value, label]) => `<option value="${value}" ${PICKER.pin === value ? "selected" : ""}>${label}</option>`).join("")}</select>
      <h3 class="hint" style="margin:10px 0 4px">Rating at least</h3><select id="prt"><option value="0">any</option>${[1, 2, 3, 4, 5].map(n => `<option ${PICKER.minRating === n ? "selected" : ""}>${n}</option>`).join("")}</select>
      <h3 class="hint" style="margin:10px 0 4px">Sort</h3>${sortControl("picker", true)}
      <h3 class="hint" style="margin:14px 0 4px">Or a plainchant tone</h3><div id="ptone">${toneMenus(PICKER.tone, "t => { PICKER.tone = t; renderPicker(); }")}</div>
      ${PICKER.tone ? `<p style="margin:6px 0 0"><button class="small primary" onclick="pickChant(PICKER.tone)">Use ${esc(PICKER.tone)}</button> <button class="small play" onclick="playTone(PICKER.tone.replace(/^tone /, ''), this)">▶ Play</button></p>` : ""}
    </div><div>
      <p class="count">${list.length} chants</p>
      ${list.slice(0, 80).map(({c: chant, hits}) => `<div class="item">
        <button class="small primary" style="float:right;margin-left:6px" onclick="pickChant('${esc(chant.id)}')">Use</button>
        <button class="small play" onclick="play('${esc(chant.id)}', this)">▶ Play</button>${pinButtons(chant)}
        <b style="font-weight:normal;font-size:19px">${esc(CN(chant.id))}</b> <span class="who">${esc(chant.composer)} · ${esc(chant.id)}</span>
        <div class="facts"><b>${esc(keyName(chant))}</b> · ${sdName(chant)} ${stars(val(chant, "rating"))} · last used ${esc(lastUsed(chant.id) || "never")}${recent.has(chant.id) ? " <b>(recent)</b>" : ""}</div>
        <div class="moodrow">${val(chant, "mood").map(tag => chip(tag, hits.includes(tag) ? "on" : "")).join("")}</div>
        ${chant.img ? `<img loading="lazy" src="${esc(chantImg(chant))}" alt="">` : ""}
        ${notesBox(val(chant, "notes"), false)}
      </div>`).join("")}
      ${list.length > 80 ? '<p class="hint">Only the first 80 are shown. Narrow the filters to see the others.</p>' : ""}
    </div></div>`;
  $("#pq").oninput = event => { PICKER.q = event.target.value.toLowerCase(); renderPicker(); setTimeout(() => { const box = $("#pq"); box.focus(); box.setSelectionRange(box.value.length, box.value.length); }, 0); };
  document.querySelectorAll("[data-pm]").forEach(button => button.onclick = () => { const tag = button.dataset.pm; PICKER.moods.has(tag) ? PICKER.moods.delete(tag) : PICKER.moods.add(tag); renderPicker(); });
  $("#pkey").onchange = event => { PICKER.key = event.target.value; renderPicker(); };
  $("#pmode").onchange = event => { PICKER.mode = event.target.value; renderPicker(); };
  $("#psd").onchange = event => { PICKER.sd = event.target.value; renderPicker(); };
  $("#prt").onchange = event => { PICKER.minRating = +event.target.value; renderPicker(); };
  $("#ppin").onchange = event => { PICKER.pin = event.target.value; renderPicker(); };
}
function pickChant(id) {
  stopPlay();
  B.psalms[PICKER.pi].chants[PICKER.ci].name = id; B.psalms[PICKER.pi].chants[PICKER.ci].shift = 0;
  dlg.close(); dlg.classList.remove("wide");
  renderBuilder();
}
async function useInBuilder(id) {
  if (!B.started) { B.started = true; await setDate(nextSunday()); }      // the builder not opened yet: start it first
  const slots = B.psalms[0].chants; const slot = slots.find(chant => !chant.name) || slots[0]; slot.name = id; slot.shift = 0;
  document.querySelector('nav button[data-tab="builder"]').click();
}

function psalmBlock(psalm, psalmIndex, recent) {
  const res = resolveSpec(psalm.spec, optOf(psalm)), opt = optionalVerses(psalm.spec);
  const mood = overlapMoods(res.map(piece => piece.id), res.length && res[0].verses);
  const suggested = mood.length ? PAGE.chants.map(chant => ({ch: chant, ...score(mood, val(chant, "mood"))})).filter(x => x.s > 0 && !recent.has(x.ch.id))
    .sort((a, b) => b.s - a.s || (val(b.ch, "rating") || 0) - (val(a.ch, "rating") || 0) || lastUsed(a.ch.id).localeCompare(lastUsed(b.ch.id))).slice(0, 8) : [];
  return `<div class="card">
    <div class="moodrow"><span class="plabel">Psalm</span> <input type="text" class="fill" data-todo="${B.psalms.length > 1 ? "Psalm " + (psalmIndex + 1) : "Psalm"}" value="${esc(psalm.spec)}" placeholder="e.g. 70, 72:1-7,18-19, 119 Aleph" style="width:260px"
      onchange="Object.assign(B.psalms[${psalmIndex}], {spec: this.value, daggers: null, optional: null, pointing: null}); renderBuilder()">
      ${res.length ? res.map(piece => `<span class="link" onclick="goText('${esc(piece.id)}')">${esc(TEXTS[piece.id].title)}</span>`).join(", ") : (psalm.spec ? '<span class="hint">no matching text</span>' : "")}
      ${mood.map(tag => chip(tag)).join(" ")}
      ${B.psalms.length > 1 ? `<span class="link" style="margin-left:auto" onclick="B.psalms.splice(${psalmIndex},1); renderBuilder()">remove</span>` : ""}</div>
    ${psalm.chants.some(chant => /^tone[:\s]/i.test(chant.name)) ? `<div class="moodrow"><label class="hint"><input type="checkbox" ${intoneEvery(psalm) ? "checked" : ""} onchange="B.psalms[${psalmIndex}].intonation=this.checked ? 'every' : 'first'; renderBuilder()"> sing the tone's intonation on every verse (otherwise on verse 1 only)</label></div>` : ""}
    ${opt.length ? `<div class="moodrow"><label class="hint"><input type="checkbox" ${optOf(psalm) ? "checked" : ""} onchange="B.psalms[${psalmIndex}].optional=this.checked; renderBuilder()"> sing the optional verses (${esc(opt.length > 1 ? "vv. " + opt[0] + "–" + opt[opt.length - 1] : "v. " + opt[0])}, in brackets in the lectionary)</label></div>` : ""}
    ${res.length ? `<details ${psalm.open ? "open" : ""} ontoggle="B.psalms[${psalmIndex}].open=this.open"><summary>The text</summary>
      <p class="hint" style="margin:6px 0 0">Click a verse number to put a † (second half again) on it or take it off, for this file only (the psalm text keeps its own).${SERVER ? " ✎ beside a verse changes its pointing for this service (✱ marks one changed); the text's own pointing is changed on the Psalms tab." : ""}${psalm.daggers ? ` <span class="link" onclick="B.psalms[${psalmIndex}].daggers=null; renderBuilder()">back to the text's own †</span>` : ""}</p>
      ${textBody(res, psalm).map(seg => `<div class="hint" style="margin-top:6px">${esc(seg.title)}</div>` + pointedHTML(withDaggers(seg.body, psalm.daggers), null, psalmIndex, seg.id)).join("")}</details>` : ""}
    ${saidOnly() ? `<p class="hint" style="margin:6px 0">${B.noMusic ? "There is no music this Sunday, so the psalm is said and has no chant. To choose one, untick <i>no music</i> under Options." : "There is no choir this week, so the psalm is said and has no chant. To choose one, untick <i>no choir</i> under Options."}</p>` : psalm.chants.map((chant, chantIndex) => {
      const details = CHANTS[chant.name];
      return `<div class="moodrow"><span class="plabel">${chantIndex === 0 ? "Chant" : "then"}</span> <input type="text" class="fill" data-todo="${esc((chantIndex ? "Chant from v. " + (chant.from || "?") : "Chant") + (psalm.spec ? " (Psalm " + psalm.spec + ")" : ""))}" list="chantlist" value="${esc(chant.name)}" placeholder="chant, or e.g. tone 7a" style="width:170px"
        onchange="{ const r = /^tone[:\\s]/i.test(this.value.trim()) ? {name: this.value.trim(), shift: 0} : chantRef(this.value); B.psalms[${psalmIndex}].chants[${chantIndex}].name=r.name; B.psalms[${psalmIndex}].chants[${chantIndex}].shift=r.shift; renderBuilder(); }">
        <button class="small" onclick="openPicker(${psalmIndex}, ${chantIndex})">Choose…</button>
        ${details ? `<select title="Transpose: the PDF prints the chant in this key" onchange="B.psalms[${psalmIndex}].chants[${chantIndex}].shift=+this.value; renderBuilder()">${
          [...new Set([-4, -3, -2, -1, 0, 1, 2, 3, 4, chant.shift || 0])].sort((a, b) => a - b).map(step => `<option value="${step}" ${step === (chant.shift || 0) ? "selected" : ""}>${esc(keyAt(details, step))}${step ? " (" + shiftWords(step) + ")" : " (as written)"}</option>`).join("")}</select>` : ""}
        ${chantIndex > 0 ? `from verse <input type="text" value="${esc(chant.from)}" style="width:50px" onchange="B.psalms[${psalmIndex}].chants[${chantIndex}].from=this.value.trim(); renderBuilder()">` : ""}
        ${/^tone[:\s]/i.test(chant.name) ? toneMenus(chant.name, `t => { B.psalms[${psalmIndex}].chants[${chantIndex}].name = t; renderBuilder(); }`) : ""}
        ${details ? `<button class="small play" onclick="play('${esc(details.id)}', this, ${chant.shift || 0})">▶ Play</button>` : (chant.name && !/^tone[:\s]/i.test(chant.name)) ? '<span class="hint">not in the catalog</span>' : ""}
        ${chantIndex > 0 ? `<span class="link" onclick="B.psalms[${psalmIndex}].chants.splice(${chantIndex},1); renderBuilder()">remove</span>` : ""}</div>
        ${details ? `<div class="moodrow chantfacts"><span class="hint"><span class="link" onclick="showChant('${esc(details.id)}')">${esc(CN(details.id))}</span>, ${sdName(details)} · last used ${esc(lastUsed(details.id) || "never")}</span>
          ${val(details, "mood").map(tag => chip(tag, mood.includes(tag) ? "on" : "")).join("") || '<span class="hint">no moods yet</span>'}</div>` : ""}`;
    }).join("")}
    ${saidOnly() ? "" : `<p class="small-act"><span class="link" onclick="B.psalms[${psalmIndex}].chants.push({name:'',from:''}); renderBuilder()">+ change chant partway</span></p>`}
    ${res.length && !saidOnly() ? `<div class="psmeta">${fitReport(psalm, psalmIndex)}${(() => { const marks = psalm.daggers || textDaggers(res); return `<div class="hint">† ${marks.length ? "on v. " + marks.join(", ") : "on no verse"}${psalm.daggers ? " (moved for this Sunday)" : " (as marked in the text)"} · <span class="link" onclick="B.psalms[${psalmIndex}].open=true; renderBuilder()">change</span></div>`; })()}</div>` : ""}
    ${suggested.length && !saidOnly() ? `<div class="used sugline">Suggestions (moods match, not used in the last 12 weeks): ${suggested.map(x =>
      `<span class="link" onclick="useChant(${psalmIndex}, '${esc(x.ch.id)}')">${esc(CN(x.ch.id))}</span>`).join(" · ")}</div>`
      : ""}
  </div>`;
}
function usePsalm(spec) { Object.assign(B.psalms[0], {spec, daggers: null, optional: null, pointing: null}); renderBuilder(); }   // the †s were the old psalm's
function addPsalm() { B.psalms.push({spec: "", chants: [{name: "", from: ""}]}); renderBuilder(); }
function useChant(psalmIndex, id) { const slots = B.psalms[psalmIndex].chants; const slot = slots.find(chant => !chant.name) || slots[0]; slot.name = id; slot.shift = 0; renderBuilder(); }
function loadExisting() { parseSunday(B.existing); B.existing = null; renderBuilder(); }
async function saveSunday() {
  const text = sundayText();
  if (SERVER) {
    const j = await post("/api/sunday", {name: B.name, text});
    B.status = j.ok ? "Saved " + j.path : "Could not save: " + j.error; B.existing = null; renderBuilder(); return j.ok;
  }
  try {
    if ("showSaveFilePicker" in window) {
      const handle = await window.showSaveFilePicker({suggestedName: B.name + ".txt", types: [{description: "Sunday file", accept: {"text/plain": [".txt"]}}]});
      const writable = await handle.createWritable(); await writable.write(text); await writable.close();
      B.status = "Saved " + handle.name + " (it belongs in the sundays folder).";
    } else {
      const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([text], {type: "text/plain"})); link.download = B.name + ".txt"; link.click();
      B.status = "Downloaded " + B.name + ".txt: move it into the sundays folder.";
    }
  } catch (error) { if (error.name !== "AbortError") B.status = "Could not save: " + error.message; }
  renderBuilder();
}
function checkSunday() { return busy(checkSundayNow); }
async function checkSundayNow() {
  if (!(await saveSunday())) return;
  B.status = "Checking…"; renderBuilder();
  const j = await post("/api/check", {name: B.name});
  B.status = j.ok ? "Checks done." : "Problem:"; B.log = j.log || j.error; renderBuilder();
}
function buildSunday(pdfOnly) { return busy(() => buildSundayNow(pdfOnly)); }
async function buildSundayNow(pdfOnly) {
  if (!(await saveSunday())) return;
  B.status = "Building… (LilyPond takes a little while)"; B.log = ""; B.files = []; renderBuilder();
  const j = await post("/api/build", {name: B.name, pdfOnly});
  B.status = !j.ok ? "The build stopped:" : B.noMusic ? "No music this Sunday: nothing to build." : B.choir === false ? "No choir this week: nothing to build." : "Built.";
  B.log = saidOnly() && j.ok ? "" : j.log || j.error; B.files = j.files || [];
  if (j.ok && !pdfOnly) B.builtText = sundayText();
  renderBuilder();
}

// a short text file of the services planned from today on (tools/summary.py)
async function downloadSummary() {
  const j = await fetch("/api/summary?from=" + ymd()).then(response => response.json()).catch(error => ({error: String(error)}));
  if (!j.text) { window.alert("Could not make the summary: " + (j.error || "")); return; }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([j.text], {type: "text/plain"}));
  link.download = "planner-summary-" + ymd() + ".txt"; link.click();
}
