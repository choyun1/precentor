"use strict";
const PAGE = window.PRECENTOR || window.PSALTER;     // (a page built before the rename)
// what this browser remembers (sort order, folded panes…) was kept as psalter-… before the rename: carry it over
try { Object.keys(localStorage).filter(key => key.startsWith("psalter-")).forEach(key => {
  const n = "precentor-" + key.slice(8); if (localStorage.getItem(n) === null) localStorage.setItem(n, localStorage.getItem(key)); localStorage.removeItem(key);
}); } catch (error) {}
const $ = (selector, element = document) => element.querySelector(selector);
const ymd = (date = new Date()) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;   // today here, not in London
// a click that lands while a field's change redraws the page (the button under the pointer is replaced) still counts
let pressed = null;
document.addEventListener("pointerdown", event => { const element = event.target.closest("[onclick]"); pressed = element ? {el: element, code: element.getAttribute("onclick")} : null; }, true);
document.addEventListener("pointerup", () => {
  const press = pressed; pressed = null;
  if (!press || press.el.isConnected) return;
  const again = [...document.querySelectorAll("[onclick]")].find(x => x.getAttribute("onclick") === press.code);
  if (again) setTimeout(() => again.click(), 0);
}, true);
const esc = value => String(value ?? "").replace(/[&<>"]/g, char => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[char]));

// ---------- vocabulary ----------
const GROUP = {}; const ORDER = [];
PAGE.vocabulary.forEach(group => group.tags.forEach(tag => { GROUP[tag] = group.group; ORDER.push(tag); }));
const gclass = tag => GROUP[tag] ? "g-" + GROUP[tag] : "";
const info = text => `<span class="info" title="${esc(text)}">i</span>`;  // an explanation, on hover
// a side pane that folds away to a narrow strip (‹ / ›), remembered for each tab in this browser
const folded = name => { try { return localStorage.getItem("precentor-fold-" + name) === "1"; } catch (error) { return false; } };
const layoutOpen = name => `<div class="layout ${folded(name) ? "folded" : ""}"><aside><button class="small fold" onclick="foldPane(this, '${name}')" ${foldTitle(folded(name))}>${folded(name) ? "›" : "‹"}</button>`;
const foldTitle = on => `title="${on ? "Show" : "Hide"} this pane" aria-expanded="${!on}"`;
// it slides: the pane's contents fade out, then the column narrows (or widens, then they fade back in)
function foldPane(btn, name) {
  const lay = btn.closest(".layout"), on = !lay.classList.contains("folded");
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) lay.classList.toggle("folded", on);
  else if (on) { lay.classList.add("folding"); setTimeout(() => { lay.classList.add("folded"); lay.classList.remove("folding"); }, 120); }
  else { lay.classList.add("folding"); lay.classList.remove("folded"); setTimeout(() => lay.classList.remove("folding"), 260); }
  btn.textContent = on ? "›" : "‹"; btn.title = (on ? "Show" : "Hide") + " this pane"; btn.setAttribute("aria-expanded", String(!on));
  try { localStorage.setItem("precentor-fold-" + name, on ? "1" : "0"); } catch (error) {}
}
const chip = (tag, extra = "") => `<span class="chip ${gclass(tag)} ${extra}">${esc(tag)}</span>`;


// ---------- history ----------
const usedBy = {}, textHist = {};
PAGE.history.forEach(entry => {
  if (entry.chant && entry.chant !== "?") (usedBy[entry.chant] = usedBy[entry.chant] || []).push(entry);
  (textHist[entry.text] = textHist[entry.text] || []).push(entry);
});
const textTitle = {}; PAGE.texts.forEach(text => textTitle[text.id] = text.title);
const lastUsed = id => (usedBy[id] || []).map(entry => entry.date).sort().pop() || "";
