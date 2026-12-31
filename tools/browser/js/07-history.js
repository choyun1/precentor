// ---------- history tab ----------
async function markSung(name, btn) {
  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Marking and rebuilding the history…'; }
  const j = await post("/api/sung", {name, sung: true});
  if (j.ok) location.reload();
  else { window.alert("Could not mark it: " + (j.error || "")); if (btn) { btn.disabled = false; btn.textContent = "Mark as sung"; } }
}
const HISTORY_VIEW = {mode: "psalms"};
// every service on record (an imported record, then the Sunday files): what was sung, by date
function servicesRecord() {
  const orders = [...new Set(Object.values(SV.byDate).map(entry => entry.order))];
  return `<input type="search" id="sq" placeholder="Filter: a date, hymn number, anthem, composer…" style="width:min(420px,100%)">
    <select id="so"><option value="">every kind of service</option>${orders.map(orderName => `<option>${esc(orderName)}</option>`).join("")}</select>
    <button class="small" onclick="downloadRecord()">Download the whole record (CSV)</button>
    <p class="count" id="scount"></p><div id="slist"></div>`;
}
function itemText(order, key, value) {
  const slot = (SV.orders[order] || []).find(x => x.key === key) || anySlot(key) || {label: key === "also" ? "" : key, kind: "music"};
  const label = slot.label.replace(/\s*\{hymn\|anthem\}/, "");
  const hymns = slot.kind !== "music" && slot.kind !== "lesson" ? hymnsOf(value) : [];
  const body = hymns.length ? hymns.map(hymn => hymn.number + (hymn.title && !hymn.service ? ". " + hymn.title : "") + (hymn.book !== "EH1982" ? " (" + hymn.book + ")" : "")).join("; ") : value.split("|").map(x => x.trim()).join(" — ");
  return label ? `<span class="hint">${esc(label)}:</span> ${esc(body)}` : esc(body);
}
function csvCell(value) { value = String(value ?? ""); return /[",\n]/.test(value) ? '"' + value.replace(/"/g, '""') + '"' : value; }
// a day's name, linked to its readings on the Episcopal Church's lectionary site (tools/lectionary_links.py)
// the liturgical color of a date (lectionary.py, with the parish's choices in parish.txt)
function litColor(date) { return ((SV.colors || {})[String(date || "").slice(0, 10)]) || ""; }
function litShade(name) { return (SV.shades || {})[name] || name; }
function swatch(date) {
  const color = litColor(date);
  return color ? `<span class="swatch" style="background:${esc(litShade(color))}" title="${esc(color[0].toUpperCase() + color.slice(1))}"></span>` : "";
}
function lectLink(text, url) { return url ? `<a href="${esc(url)}" target="_blank" title="The readings, on lectionary.episcopalchurch.org">${esc(text)}</a>` : esc(text); }
function downloadRecord() {
  // every service on record, one row per piece, with hymn titles spelled out
  const rows = [["date", "service", "lectionary day", "slot", "item", "title", "readings"]];
  Object.keys(SV.byDate).sort().forEach(key => {
    const entry = SV.byDate[key], serviceDate = entry.date, day = (SV.lect || {})[serviceDate], lect = day ? `${day[2]}, Year ${day[1]}` : "", url = day ? day[3] || "" : "";
    (entry.psalms || []).forEach(psalm => rows.push([serviceDate, entry.order, lect, "Psalm", psalm.replace(/\s*\(\)$/, ""), "", url]));
    entry.items.filter(([slotKey]) => !["organist", "note"].includes(slotKey) && !PLUGIN_KEYS.has(slotKey)).forEach(([slotKey, value]) => {
      const slot = (SV.orders[entry.order] || []).find(x => x.key === slotKey) || anySlot(slotKey) || {label: slotKey === "also" ? "Other" : slotKey, kind: "music"};
      const hymns = slot.kind !== "music" && slot.kind !== "lesson" ? hymnsOf(value) : [];
      rows.push([serviceDate, entry.order, lect, slot.label.replace(/\s*\{hymn\|anthem\}/, ""), hymns.length ? hymns.map(hymn => (hymn.book === "EH1982" ? "" : hymn.book + " ") + hymn.number).join("; ") : value, hymns.map(hymn => hymn.title).join("; "), url]);
    });
  });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff" + rows.map(row => row.map(csvCell).join(",")).join("\r\n")], {type: "text/csv"}));
  link.download = "music-record-" + ymd() + ".csv"; link.click();
}
function drawServices() {
  const query = $("#sq").value.toLowerCase(), orderWanted = $("#so").value;
  const dates = Object.keys(SV.byDate).sort().reverse().filter(key => {
    const entry = SV.byDate[key];
    if (orderWanted && entry.order !== orderWanted) return false;
    if (!query) return true;
    const words = [key, entry.order].concat(entry.items.map(([slotKey, value]) => value + " " + hymnsOf(value).map(hymn => hymn.title).join(" "))).join(" ").toLowerCase();
    return words.includes(query);
  });
  $("#scount").textContent = dates.length + " services";
  $("#slist").innerHTML = dates.slice(0, 200).map(key => {
    const entry = SV.byDate[key], serviceDate = entry.date;
    const items = entry.items.filter(([slotKey]) => !["organist", "note"].includes(slotKey) && !PLUGIN_KEYS.has(slotKey));
    return `<details class="card" style="padding:8px 14px;margin-bottom:6px"><summary>${swatch(serviceDate)}${esc(key)} · ${(SV.lect || {})[serviceDate] ? lectLink(SV.lect[serviceDate][2] + ", Year " + SV.lect[serviceDate][1], SV.lect[serviceDate][3]) + " · " : ""}${esc(entry.order)} <span class="hint">· ${entry.noMusic ? "no music (N/A)" : items.length + " items"}${entry.source === "file" ? " · from its file here" : " · from the imported record"}</span></summary>
      <ul style="margin:6px 0 2px 1.1em;padding:0">${items.map(([slotKey, value]) => `<li>${itemText(entry.order, slotKey, value)}</li>`).join("")}</ul></details>`;
  }).join("") + (dates.length > 200 ? '<p class="hint">Only the 200 most recent are shown. Filter the list to find older ones.</p>' : "");
}
function renderHistory() {
  const unc = PAGE.unconfirmed || [];
  $("#tab-history").innerHTML = (unc.length ? `<div class="card"><h3 style="font-weight:normal;margin:0 0 6px">Past Sundays not yet confirmed</h3>
    <p class="hint" style="margin:0 0 6px">A Sunday counts in the history once it's marked as sung${SERVER ? "" : " (add the line <code>sung: yes</code> to its file, or open the browser with the launcher for a button)"}.</p>
    <table class="hist">${unc.map(entry => `<tr><td>${esc(entry.date)}</td><td>${esc(entry.psalms.join(", "))}</td><td>${esc(entry.chants.map(chantText).join(", "))}</td>
      <td>${SERVER ? `<button class="small primary" onclick="markSung('${esc(entry.name)}', this)">Mark as sung</button>` : `<span class="hint">${esc(entry.name)}.txt</span>`}</td></tr>`).join("")}</table></div>` : "") +
    `<div class="seg" style="max-width:420px;margin-bottom:10px"><button class="${HISTORY_VIEW.mode !== "services" ? "on" : ""}" onclick="HISTORY_VIEW.mode='psalms'; renderHistory()">Psalms and chants</button><button class="${HISTORY_VIEW.mode === "services" ? "on" : ""}" onclick="HISTORY_VIEW.mode='services'; renderHistory()">Whole services</button></div>` +
    (HISTORY_VIEW.mode === "services" ? servicesRecord() :
    `<input type="search" id="hq" placeholder="Filter by date, psalm, or chant" style="width:min(420px,100%)">
    <p class="count" id="hcount"></p><table class="hist" id="htab"></table>`);
  if (HISTORY_VIEW.mode === "services") { $("#sq").oninput = drawServices; $("#so").onchange = drawServices; drawServices(); return; }
  const draw = () => {
    const query = $("#hq").value.toLowerCase();
    const rows = PAGE.history.slice().reverse().filter(use => !query || [use.date, use.text, textTitle[use.text], use.chant, use.note].join(" ").toLowerCase().includes(query));
    $("#hcount").textContent = rows.length + " entries";
    $("#htab").innerHTML = `<tr><th>Date</th><th>Text</th><th>Verses</th><th>Chant</th><th></th></tr>` + rows.map(use =>
      `<tr><td>${swatch(use.date)}${lectLink(use.date, ((SV.lect || {})[use.date] || [])[3])}</td><td>${esc(textTitle[use.text] || use.text)}</td><td>${esc(use.verses)}</td>
       <td>${CHANTS[use.chant] ? `<span class="link" onclick="showChant('${esc(use.chant)}')">${esc(CN(use.chant))}</span>${use.shift ? ` <span class="hint">${shiftWords(use.shift)}</span>` : ""}` : use.chant && use.chant !== "?" ? esc(use.chant) : '<span class="hint">no chant</span>'}</td><td class="hint">${esc(use.note)}</td></tr>`).join("");
  };
  $("#hq").oninput = draw; draw();
}
