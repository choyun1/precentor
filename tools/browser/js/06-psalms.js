// ---------- pointing editor ----------
// one verse at a time, in the Psalms tab or in the Service planner's text; TEXT_EDITOR.redraw draws whichever it is
// TEXT_EDITOR.service: editing for one service (the planner), {pi}: kept in that psalm's B.psalms[pi].pointing, not the text
const TEXT_EDITOR = {text: null, n: null, lines: [], msg: "", busy: false, redraw: () => renderText(), service: null};
function verseBlock(verse) {
  const [n, dag, lines] = verse;
  const num = (dag ? "†" : "") + n;
  return lines.map((entry, i) => {
    const shown = (entry[2] ? "+ " : "") + entry[0];
    if (i === 0) return (num.length < 4 ? num.padEnd(4) : num + " ") + shown;
    return (entry[1] === 1 ? "    " : "      ") + shown;
  }).join("\n");
}
// a parsed verse block (as verseBlock writes it) -> [n, dagger, lines]; the JavaScript twin of pointed.parse
function parseVerseBlock(block) {
  let verse = null, star = false;
  for (const raw of String(block).split("\n")) {
    const line = raw.replace(/\s+$/, ""); if (!line.trim()) continue;
    const match = line.match(/^\s*(†)?\s*(\d+)\s+(.*)$/);
    let body;
    if (match && (!verse || !line.startsWith(" "))) { if (verse) break; verse = [+match[2], match[1] ? 1 : 0, []]; body = match[3]; }
    else { if (!verse) return null; body = line.trim(); }
    const wrap = body.startsWith("+ "); if (wrap) body = body.slice(2);
    verse[2].push([body.trim(), star ? 2 : 1, wrap ? 1 : 0]);
    if (/(^|\s)\*(\s|$)/.test(body)) star = true;
  }
  return verse;
}
const changedMark = (text, n) => text.orig && text.orig[n] ? ' <span class="changed" title="Changed from the original pointing: click the verse to see it, or put it back">✱</span>' : "";
function editableText(text) {
  const n = Object.keys(text.orig || {}).length;
  return (n ? `<p class="hint">✱ ${n} verse${n > 1 ? "s" : ""} changed from the original pointing; the original is always kept, to put back.</p>` : "") +
    '<div class="ptext">' + text.body.map(verse => editing(text.id, verse[0]) ? verseEditor(text, verse) :
    `<div class="v" style="cursor:pointer" title="Click to edit this verse" onclick="startEdit(${JSON.stringify(verse[0])})">${pointedHTML([verse]).replace(/^<div class="ptext">|<\/div>$/g, "").replace(/<\/div>$/, changedMark(text, verse[0]) + "</div>")}</div>`).join("") +
    '</div><p class="hint">Click a verse to edit it. In the editor, click a word to put a bar before it (or take it away); Shift+click to mark it held; or type in the box. Saving checks that the words still match the 1979 BCP.</p>';
}
function startEdit(n, textId = curText, redraw = () => renderText(), service = null) {
  const text = PAGE.texts.find(x => x.id === textId);
  const own = service && (B.psalms[service.pi].pointing || {})[n];       // this service's pointing, if it has one
  const verse = text.body.find(x => x[0] === n);
  Object.assign(TEXT_EDITOR, {text: textId, n, lines: (own || verseBlock(verse)).split("\n"), msg: "", redraw, service}); TEXT_EDITOR.redraw();
}
const editing = (textId, n) => TEXT_EDITOR.text === textId && TEXT_EDITOR.n === n;
function editorPreview() {
  return TEXT_EDITOR.lines.map((line, lineIndex) => {
    const match = line.match(/^(\s*(?:†?\d+\s+)?(?:\+ )?)(.*)$/);
    const toks = match[2].split(" ").filter(x => x !== "");
    return `<div>${esc(match[1].replace(/ /g, "\u00a0"))}${toks.map((token, tokenIndex) =>
      token === "|" ? '<span class="pbar"></span>' :
      token === "." ? " · " :
      token === "*" ? " * " :
      `<span class="tok" data-li="${lineIndex}" data-ti="${tokenIndex}" style="cursor:pointer;padding:0 2px;border-radius:3px" onmouseover="this.style.background='var(--line)'" onmouseout="this.style.background=''" onclick="clickTok(event, ${lineIndex}, ${tokenIndex})">${token.startsWith("=") ? '<span class="held">' + esc(token.slice(1)) + "</span>" : esc(token)}</span> `).join("")}</div>`;
  }).join("");
}
function verseEditor(text, verse) {
  const preview = editorPreview(), orig = !TEXT_EDITOR.service && text.orig && text.orig[verse[0]];
  const own = TEXT_EDITOR.service && (B.psalms[TEXT_EDITOR.service.pi].pointing || {})[verse[0]];
  return `<div class="v" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:6px 0">
    <div id="eprev" style="font: 16px/1.7 EBG, Georgia, serif">${preview}</div>
    <textarea id="eta" spellcheck="false" oninput="TEXT_EDITOR.lines=this.value.split('\\n'); $('#eprev').innerHTML=editorPreview()" style="width:100%;height:${TEXT_EDITOR.lines.length * 1.6 + 1.2}em;font: 14px/1.6 ui-monospace, Menlo, Consolas, monospace;margin-top:6px">${esc(TEXT_EDITOR.lines.join("\n"))}</textarea>
    <p style="margin:6px 0 0"><button class="small primary" ${TEXT_EDITOR.busy ? "disabled" : ""} onclick="saveVerse()">${TEXT_EDITOR.service ? "Use for this service" : "Save verse"}</button>
      <button class="small" onclick="TEXT_EDITOR.n=null; TEXT_EDITOR.msg=''; TEXT_EDITOR.redraw()">Cancel</button>
      ${own ? `<button class="small" onclick="dropServicePointing()">Back to the text's pointing</button>` : ""}
      ${TEXT_EDITOR.msg ? `<span class="hint" style="margin-left:8px">${esc(TEXT_EDITOR.msg)}</span>` : ""}</p>
    ${pointingHelp()}
    ${TEXT_EDITOR.service ? `<p class="hint" style="margin:4px 0 0">For this service only: the text keeps its pointing (change that on the Psalms tab).</p>` : ""}
    ${orig ? `<div class="notes" style="margin-top:8px"><span class="nlabel">Original</span>${pointedHTML([orig]).replace(/^<div class="ptext">|<\/div>$/g, "")}
      <span class="link" onclick="TEXT_EDITOR.lines = verseBlock(PAGE.texts.find(x => x.id === TEXT_EDITOR.text).orig[TEXT_EDITOR.n]).split('\\n'); TEXT_EDITOR.redraw()">put the original back</span> <span class="hint">(then Save verse)</span></div>` : ""}
  </div>`;
}
// what the marks mean, with examples, under the verse editor; open until closed once (kept in localStorage)
function pointingHelp() {
  const example = (code, says) => `<tr><td style="padding:2px 12px 2px 0;white-space:nowrap"><code>${esc(code)}</code></td><td style="padding:2px 0">${says}</td></tr>`;
  return `<details class="hint" style="margin:6px 0 0" ${localStorage.getItem("pointingHelpShut") ? "" : "open"}
      ontoggle="this.open ? localStorage.removeItem('pointingHelpShut') : localStorage.setItem('pointingHelpShut', 1)">
    <summary style="cursor:pointer">How to point</summary>
    <p style="margin:4px 0">Keep the words and punctuation as they are and add marks between them, with a space on each side of every mark.</p>
    <table style="border-collapse:collapse">
      ${example("My soul doth | magnify the | Lord, *", "<b>|</b> a bar line: everything after it, up to the next bar, goes to that bar")}
      ${example("| glory . of | God", "<b>.</b> the next note in the same bar: <i>glory</i> on the first note, <i>of</i> on the second")}
      ${example("| magni- . -fy the | Lord", "a word divided between the two notes of a bar: a hyphen on both halves, the mark between them (prints magni·fy)")}
      ${example("re- | -joiced", "a word divided across a bar line, the same way (prints re'joiced)")}
      ${example("| =Lord", "<b>=</b> a held syllable, sung to both notes of the bar")}
      ${example("Lord, *", "<b>*</b> the mediant: the end of the first half (each verse has one)")}
      ${example("+ heart be ac- | -ceptable", "<b>+</b> at the start of a line: the line above runs over onto it")}
      ${example("†5", "<b>†</b> before the verse number: sing this verse to the second half of the chant again")}
    </table>
    <p style="margin:4px 0 0">Or click a word above to put a bar before it (click again to take it away), and Shift+click to hold it.</p>
  </details>`;
}
function clickTok(event, lineIndex, tokenIndex) {
  const box = $("#eta"); if (box) TEXT_EDITOR.lines = box.value.split("\n");
  const line = TEXT_EDITOR.lines[lineIndex];
  const match = line.match(/^(\s*(?:†?\d+\s+)?(?:\+ )?)(.*)$/);
  const toks = match[2].split(" ").filter(x => x !== "");
  if (event.shiftKey) {
    toks[tokenIndex] = toks[tokenIndex].startsWith("=") ? toks[tokenIndex].slice(1) : "=" + toks[tokenIndex];
  } else if (tokenIndex > 0 && toks[tokenIndex - 1] === "|") {
    toks.splice(tokenIndex - 1, 1);
  } else {
    toks.splice(tokenIndex, 0, "|");
  }
  TEXT_EDITOR.lines[lineIndex] = match[1] + toks.join(" ");
  TEXT_EDITOR.redraw();
}
async function saveVerse() {
  const box = $("#eta"); if (box) TEXT_EDITOR.lines = box.value.split("\n");
  TEXT_EDITOR.busy = true; TEXT_EDITOR.msg = TEXT_EDITOR.service ? "Checking…" : "Saving…"; TEXT_EDITOR.redraw();
  const block = TEXT_EDITOR.lines.join("\n");
  const j = await post("/api/text", {id: TEXT_EDITOR.text, n: TEXT_EDITOR.n, block, check: !!TEXT_EDITOR.service});
  TEXT_EDITOR.busy = false;
  if (!j.ok) { TEXT_EDITOR.msg = j.error || "Could not save"; TEXT_EDITOR.redraw(); return; }
  const text = PAGE.texts.find(x => x.id === TEXT_EDITOR.text);
  const i = text.body.findIndex(x => x[0] === TEXT_EDITOR.n);
  if (TEXT_EDITOR.service) {                                  // this service only: into the Sunday file, the text untouched
    const psalm = B.psalms[TEXT_EDITOR.service.pi];
    psalm.pointing = Object.assign({}, psalm.pointing);
    if (verseBlock(j.verse) === verseBlock(text.body[i])) delete psalm.pointing[TEXT_EDITOR.n]; else psalm.pointing[TEXT_EDITOR.n] = verseBlock(j.verse);
  } else {                                          // the text itself; the original stays known
    text.orig = text.orig || {};
    const was = text.orig[TEXT_EDITOR.n] || text.body[i];
    if (JSON.stringify(was) === JSON.stringify(j.verse)) delete text.orig[TEXT_EDITOR.n]; else text.orig[TEXT_EDITOR.n] = was;
    text.body[i] = j.verse;
  }
  TEXT_EDITOR.n = null; TEXT_EDITOR.msg = ""; TEXT_EDITOR.redraw();
}

// ---------- psalms tab ----------
let curText = null, textOpen = true;
function renderTextsShell() {
  $("#tab-texts").innerHTML = `${layoutOpen("texts")}
    <input type="search" id="tq" placeholder="Number, title, or words" class="paneq">
    <h3>Mood</h3>${PAGE.vocabulary.map(group => `<div class="row" style="margin-bottom:5px">${group.tags.map(tag =>
      `<button class="chip g-${esc(group.group)}" data-tmood="${esc(tag)}">${esc(tag)}</button>`).join("")}</div>`).join("")}
    <h3>Psalms</h3><ul class="list" id="tlist"></ul></aside><div id="tdetail"></div></div>`;
  const moodFilter = new Set();
  const draw = () => {
    const query = $("#tq").value.toLowerCase().trim();
    const items = PAGE.texts.filter(text => {
      if (query && !(text.title.toLowerCase().includes(query) || text.latin.toLowerCase().includes(query) || text.first.toLowerCase().includes(query) || text.id.replace(/_0*/g, " ").toLowerCase().includes(query))) return false;
      if (moodFilter.size && !text.sections.some(section => section.mood.some(mood => moodFilter.has(mood)))) return false;
      return true;
    });
    $("#tlist").innerHTML = items.map(text => `<li data-id="${esc(text.id)}" class="${text.id === curText ? "on" : ""}"><span class="tname">${esc(text.title)}${text.latin ? `<span class="lat">${esc(text.latin)}</span>` : ""}</span>
      <span class="dots">${[...new Set(text.sections.flatMap(section => section.mood.slice(0, 1)))].map(mood => `<span class="dot ${gclass(mood)}" title="${esc(mood)}"></span>`).join("")}</span></li>`).join("");
    document.querySelectorAll("#tlist li").forEach(item => item.onclick = () => { curText = item.dataset.id; draw(); renderText(); });
  };
  $("#tq").oninput = draw;
  document.querySelectorAll("[data-tmood]").forEach(button => button.onclick = () => {
    const tag = button.dataset.tmood; moodFilter.has(tag) ? moodFilter.delete(tag) : moodFilter.add(tag); button.classList.toggle("on"); draw(); });
  curText = curText || PAGE.texts[0].id;
  draw(); renderText();
}
function renderText() {
  const text = PAGE.texts.find(x => x.id === curText); if (!text) return;
  const hist = (textHist[text.id] || []).slice().sort((a, b) => a.date < b.date ? 1 : -1);
  const tagged = PAGE.chants.filter(chant => val(chant, "mood").length).length;
  $("#tdetail").innerHTML = `<div class="card">
    <h2>${esc(text.title)}</h2><span class="latin">${esc(text.latin)}</span>
    <div class="facts">verses ${text.verses ? text.verses.join("–") : ""}${text.draft ? " · <b>not yet pointed</b>" : ""} · <span class="link" onclick="buildThisPsalm('${esc(text.id)}')">set this psalm to a chant</span></div>
    <details ${textOpen ? "open" : ""} ontoggle="textOpen=this.open"><summary>The text</summary>
      ${SERVER ? `<p style="margin:6px 0"><label class="hint"><input type="checkbox" ${TEXT_EDITOR.on ? "checked" : ""} onchange="TEXT_EDITOR.on=this.checked; TEXT_EDITOR.n=null; renderText()"> edit the pointing</label></p>`
               : `<p class="hint" style="margin:6px 0">To edit the pointing, open the browser with the launcher.</p>`}
      ${TEXT_EDITOR.on ? editableText(text) : pointedHTML(text.body)}</details>
    ${text.sections.map(section => {
      const ranked = suggestions(section);
      return `<div class="section"><div class="moodrow"><b style="font-weight:normal">${section.verses === "all" ? "Whole text" : "Verses " + esc(section.verses)}</b>
        ${section.mood.map(mood => chip(mood)).join("")} <span class="hint">${esc(section.type)}${section.note ? " · " + esc(section.note) : ""}</span></div>
        ${ranked.length ? `<table class="sugg"><tr><th>Chant</th><th>Key</th><th>Shares</th><th>Rating</th><th>Last used</th></tr>${ranked.map(x =>
          `<tr><td><span class="link" onclick="showChant('${esc(x.c.id)}')">${esc(CN(x.c.id))}</span></td><td>${esc(keyName(x.c))}, ${sdName(x.c)}</td>
          <td>${x.hits.map(hit => chip(hit)).join(" ") || '<span class="hint">same family</span>'}</td><td>${stars(val(x.c, "rating"))}</td><td>${esc(lastUsed(x.c.id))}</td></tr>`).join("")}</table>`
          : `<p class="hint">No matching chants yet${tagged ? "" : ": none of the chants has mood tags so far. Tag them on the Chants tab"}.</p>`}
      </div>`;
    }).join("") || '<p class="hint">No mood tags for this text (texts/moods.csv).</p>'}
    <h3 style="font-weight:normal;margin-bottom:4px">${PAGE.parish.name ? "Sung at " + esc(PAGE.parish.name) : "Past use"}</h3>
    ${hist.length ? `<table class="hist">${hist.map(use => `<tr><td>${esc(use.date)}</td><td>${esc(use.verses)}</td><td>${CHANTS[use.chant] ? `<span class="link" onclick="showChant('${esc(use.chant)}')">${esc(CN(use.chant))}</span>${use.shift ? ` <span class="hint">${shiftWords(use.shift)}</span>` : ""}` : use.chant && use.chant !== "?" ? esc(use.chant.replace(/^tone:/, "Tone ")) : '<span class="hint">no chant</span>'}</td><td class="hint">${esc(use.note)}</td></tr>`).join("")}</table>` : '<p class="hint">Not yet.</p>'}
  </div>`;
}
function dropServicePointing() {
  const psalm = B.psalms[TEXT_EDITOR.service.pi];
  if (psalm.pointing) { psalm.pointing = Object.assign({}, psalm.pointing); delete psalm.pointing[TEXT_EDITOR.n]; }
  TEXT_EDITOR.n = null; TEXT_EDITOR.msg = ""; TEXT_EDITOR.redraw();
}
