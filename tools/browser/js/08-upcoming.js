// ---------- coming up ----------
const TEXTS = {}; PAGE.texts.forEach(text => TEXTS[text.id] = text);
function overlapMoods(textIds, verses) {
  const out = [];
  textIds.forEach(id => (TEXTS[id] ? TEXTS[id].sections : []).forEach(section => {
    if (section.verses !== "all" && verses) {
      const [low, high] = section.verses.split("-").map(Number);
      if (!verses.some(verse => verse >= low && verse <= (high || low))) return;
    }
    section.mood.forEach(tag => { if (!out.includes(tag)) out.push(tag); });
  }));
  return out;
}
function recentChants(date, weeks = 12) {
  if (!date) date = ymd();
  const since = new Date(new Date(date) - weeks * 7 * 864e5).toISOString().slice(0, 10);
  const set = new Set(PAGE.history.filter(use => use.date >= since && use.date < date).map(use => use.chant));
  PAGE.calendar.filter(day => day.date >= since && day.date < date).forEach(day => day.planned.forEach(plan => plan.chants.forEach(x => set.add(x))));
  return set;
}
function goText(id) {
  curText = id;
  document.querySelector('nav button[data-tab="texts"]').click();
}
// the copy on GitHub Pages: everything to look at, nothing to save
const demoNote = () => PAGE.demo ? `<div class="card" style="margin-bottom:12px"><b>This is a demo of Precentor</b> for St. Example's, a made-up parish. The chants, the psalms with their moods, and the lectionary are all here to try. Planning and saving a service, building its leaflet, and keeping your own notes need a copy on your own computer, which <a href="https://github.com/choyun1/precentor#getting-started" target="_blank" rel="noopener">Getting started</a> explains how to set up.</div>` : "";

// the launcher's first run: no parish folder yet
function setupCard() {
  if (!SETUP) return "";
  return `<div class="card" id="setup" style="margin-bottom:12px"><b>Welcome.</b> A few things about your parish, to make its own folder (<code>parish/</code>), where your services, notes, and pointing will be kept. All of it can be changed later in <code>parish/parish.txt</code>.
    <label class="hint" style="display:block;margin:8px 0 4px">The parish's name (as on a service leaflet)<br><input type="text" id="su-name" style="width:100%" placeholder="St. Mary's, Anytown"></label>
    <div style="display:flex;gap:12px;flex-wrap:wrap">
      <label class="hint">Season after Pentecost: lectionary track${info("Track 1 follows the Old Testament stories week by week (semicontinuous); Track 2 pairs the reading with the Gospel. The other is always offered too.")}<br><select id="su-track"><option value="2">Track 2</option><option value="1">Track 1</option></select></label>
      <label class="hint">Patronal feast<br><select id="su-feast"><option value="">none</option>${SETUP.map(feast => `<option value="${esc(feast.key)}">${esc(feast.name)} (${esc(feast.date)})</option>`).join("")}</select></label>
      <label class="hint">Verses the lectionary puts in brackets<br><select id="su-verses"><option value="sing">sing them</option><option value="leave out">leave them out</option></select></label></div>
    <p style="margin:10px 0 0"><button class="small primary" onclick="setupParish(this)">Make the parish folder</button> <span class="hint" id="su-msg"></span></p></div>`;
}
async function setupParish(btn) {
  const name = $("#su-name").value.trim(), msg = $("#su-msg");
  if (!name) { msg.textContent = "the parish's name, please"; return; }
  btn.disabled = true; msg.textContent = "Making it…";
  const j = await post("/api/setup", {name, track: $("#su-track").value, patronal: $("#su-feast").value, optionalVerses: $("#su-verses").value});
  if (!j.ok) { btn.disabled = false; msg.textContent = j.error || "Could not make it"; return; }
  msg.textContent = j.done.join(" ") + " Starting again in it (the chants' pictures are kept; this takes a moment)…";
  for (let i = 0; i < 300; i++) {                  // the launcher starts again, rebuilding the page for the parish
    await new Promise(resolve => setTimeout(resolve, 2000));
    try { const ping = await fetch("/api/ping").then(response => response.json()); if (ping.ok && !ping.setup) { location.href = j.url; return; } } catch (error) {}
  }
  msg.textContent = "The launcher hasn't come back: close it and open it again.";
}

function toggleDay(date) {             // open a day (sliding), or shut it
  if (UPCOMING.open.has(date)) {
    const row = document.querySelector(`.urow[data-date="${date}"]`);
    if (row) row.classList.remove("open");
    slideShut([document.querySelector(`#tab-upcoming .card[data-day="${date}"]`)], () => { UPCOMING.open.delete(date); renderUpcoming(); });
  } else {
    UPCOMING.open.add(date); JUST = "day:" + date; renderUpcoming(); slideOpen();
  }
}
function renderUpcoming() {
  const today = ymd();
  const all = PAGE.calendar.filter(day => day.date >= today), rows = all.slice(0, UPCOMING.n);
  const first = day => day.options.find(option => option.track === "Track " + PAGE.parish.track) || day.options[0];
  $("#tab-upcoming").innerHTML = demoNote() + setupCard() + `<p class="count">The psalms appointed for the coming weeks${info("The Revised Common Lectionary (Episcopal edition). In the season after Pentecost, Track 1 is the semicontinuous psalm and Track 2 the one related to the Old Testament reading. Click a day for its psalms, their moods, and chants to try.")}</p>
    <div class="clist">` + rows.map(day => {
    const open = UPCOMING.open.has(day.date), firstOption = first(day);
    const status = day.planned.map(plan => `<span class="chip ${plan.sung ? "g-calm on" : "g-calm"}">${plan.sung ? "sung" : "planned"}: ${plan.noMusic ? "no music (N/A)" : plan.choir === false ? "no choir" : esc(plan.chants.map(chantText).join(", ") || "chant not chosen")}</span>`).join(" ");
    const row = `<div class="crow urow ${open ? "open" : ""} ${JUST === "day:" + day.date ? "just" : ""}" data-date="${day.date}" onclick="toggleDay('${day.date}')">
      <span class="nm"><span class="caret">▸</span>${swatch(day.date)}${esc(new Date(day.date + "T12:00").toLocaleDateString(undefined, {weekday: "short", month: "short", day: "numeric"}))}</span>
      <span>${esc(day.label)} <span class="meta">· ${esc(day.year)}</span></span>
      <span class="meta">${firstOption ? (/^\d/.test(firstOption.spec) ? "Ps " : "") + esc(firstOption.spec) + (day.options.length > 1 ? ` <span title="${esc(day.options.slice(1).map(option => option.spec).join(", "))}">+${day.options.length - 1}</span>` : "") : "—"}</span>
      <span>${status}${day.remove && SERVER && !day.planned.length ? ` <button class="small" style="float:right;margin:-4px 0;padding:1px 8px" title="Take ${esc(day.label)} out of Coming up ${day.remove === day.date ? "(this day only)" : "every year"}; it can be added back below" onclick="event.stopPropagation(); setObserved('${esc(day.remove)}', false)">Remove</button>` : ""}</span></div>`;
    if (!open) return row;
    const recent = recentChants(day.date);
    return row + `<div class="card ${JUST === "day:" + day.date ? "opening" : ""}" data-day="${day.date}"><p style="margin:0 0 4px">${lectLink("The readings for " + day.label, day.link)} · <span class="link" onclick="planOn('${day.date}')">Plan this day</span></p>
      ${day.options.length ? day.options.map(option => {
        const mood = overlapMoods(option.texts, option.verses);
        const suggested = mood.length ? PAGE.chants.map(chant => ({ch: chant, ...score(mood, val(chant, "mood"))})).filter(x => x.s > 0 && !recent.has(x.ch.id))
          .sort((a, b) => b.s - a.s || (val(b.ch, "rating") || 0) - (val(a.ch, "rating") || 0)).slice(0, 4) : [];
        return `<div class="section"><div class="moodrow"><b style="font-weight:normal">${option.track ? esc(option.track) + ": " : ""}${/^\d/.test(option.spec) ? "Psalm " : ""}${esc(option.spec)}</b>
          ${option.texts.map(id => `<span class="link" onclick="goText('${esc(id)}')">${esc(TEXTS[id] ? TEXTS[id].title : id)}</span>`).join(", ")}
          ${mood.map(tag => chip(tag)).join(" ")}${option.error ? ` <span class="hint">${/^\d/.test(option.spec) ? esc(option.error) : "not in the library yet"}</span>` : ""}</div>
          ${suggested.length ? `<div class="used">Try: ${suggested.map(x => `<span class="link" onclick="showChant('${esc(x.ch.id)}')">${esc(CN(x.ch.id))}</span>`).join(" · ")}</div>` : ""}</div>`;
      }).join("") : '<p class="hint">No psalm in the table for this day.</p>'}</div>`;
  }).join("") + `</div>` + (all.length > rows.length ? `<span class="link more" onclick="UPCOMING.n += 12; renderUpcoming()">Show more weeks</span>` : "")
    + ((PAGE.parish.notObserved || []).length ? `<p class="hint" id="not-observed">Removed: ${PAGE.parish.notObserved.map(feast =>
      esc(feast.name) + (SERVER ? ` <button class="small" onclick="setObserved('${esc(feast.key)}', true)">Add back</button>` : "")).join(" · ")}</p>` : "");
}
// Remove a day from Coming up (a weekday feast every year, a Sunday just that day; parish.txt "not observed:"), or add it back
async function setObserved(key, observed) {
  const feast = PAGE.calendar.find(day => day.remove === key) || (PAGE.parish.notObserved || []).find(entry => entry.key === key);
  const j = await post("/api/observed", {key, name: feast ? (feast.label ? feast.label + (feast.remove === feast.date ? ` (${new Date(feast.date + "T12:00").toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"})})` : "") : feast.name) : key, observed});
  if (!j.ok) { window.alert("Could not save that: " + (j.error || "something went wrong")); return; }
  location.reload();                    // the page was rebuilt with the calendar changed
}
async function planOn(date) { B.started = true; await setDate(date); document.querySelector('nav button[data-tab="builder"]').click(); }
const UPCOMING = {n: 8, open: new Set()};
