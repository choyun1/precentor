// A walk through Precentor in a real (headless) browser, looking for anything that breaks:
//
//     python tools/browser.py && node tests/ui_check.mjs        (needs: npm install playwright; npx playwright install chromium)
//
// It starts the launcher on a spare port in a throwaway copy of this folder (and of parish/, if there is one, without
// its history), so the Sunday file it saves, and what Precentor records of it, never reach your own folders or their
// git history; then opens every tab and tries the main things on each. Any error in the page fails the check.
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, cpSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname, basename } from "node:path";
import { fileURLToPath } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");     // installed here (npm) or globally

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const PORT = 8700 + Math.floor(Math.random() * 90);
const home = mkdtempSync(join(tmpdir(), "precentor-ui-"));
// the copy it runs in: no git histories (Precentor starts a throwaway one), no built PDFs, no installed packages
const WORK = join(home, "precentor");
const SKIP = new Set([".git", "node_modules", ".venv", "__pycache__"]);
cpSync(ROOT, WORK, {recursive: true, dereference: true,
  filter: src => !SKIP.has(basename(src)) && src !== join(ROOT, "parish", "output")});
const py = process.env.PYTHON || "python";
const server = spawn(py, ["tools/serve.py"], {cwd: WORK, env: {...process.env, PRECENTOR_PORT: String(PORT), BROWSER: "true", HOME: home}});
let serverLog = ""; server.stdout.on("data", d => serverLog += d); server.stderr.on("data", d => serverLog += d);

const errors = [], steps = [];
const step = async (name, fn) => { try { await fn(); steps.push("ok   " + name); } catch (e) { errors.push(`${name}: ${e.message.split("\n")[0]}`); steps.push("FAIL " + name); } };
const wait = ms => new Promise(r => setTimeout(r, ms));

async function up() {
  for (let i = 0; i < 60; i++) { try { if ((await fetch(`http://localhost:${PORT}/api/ping`)).ok) return; } catch (e) {} await wait(1000); }
  throw new Error("the launcher did not start:\n" + serverLog);
}

const browser = await chromium.launch();
try {
  await up();
  const page = await browser.newPage({viewport: {width: 1280, height: 900}});
  page.on("pageerror", e => errors.push("page error: " + e.message));
  page.on("console", m => { if (m.type() === "error" && !/favicon/.test(m.text())) errors.push("console: " + m.text()); });
  page.on("dialog", d => d.dismiss());
  await page.goto(`http://localhost:${PORT}/`); await wait(1500);

  await step("First run: the setup card, when there's no parish folder", async () => {
    const ping = await (await fetch(`http://localhost:${PORT}/api/ping`)).json();
    if (ping.setup && !await page.locator("#setup #su-feast option").count()) throw new Error("no setup card");
    if (!ping.setup && await page.locator("#setup").count()) throw new Error("a setup card, with a parish folder");
  });
  await step("Coming up: open a day", async () => {
    await page.click(".urow >> nth=0"); await wait(200);
    if (!await page.locator("#tab-upcoming .card").count()) throw new Error("the day did not open");
  });
  await step("Chants: sort by a column, open a chant, filter", async () => {
    await page.click("nav button[data-tab=chants]"); await wait(300);
    await page.click(".crow.head .sortable >> nth=1"); await wait(100);
    await page.click("#clist .crow:not(.head) >> nth=0"); await wait(200);
    if (!await page.locator("#clist .card").count()) throw new Error("the chant did not open");
    await page.fill("#q", "goss"); await wait(200);
    await page.fill("#q", "");
  });
  await step("Chants and the planner's chant picker: filter by a mood", async () => {
    // a mood tag that some chant has, so the filtered list is shorter than the whole and not empty
    const tag = await page.evaluate(() => PAGE.chants.map(chant => val(chant, "mood")).find(moods => moods.length)?.[0]);
    if (!tag) return;
    const all = await page.textContent("#ccount");
    await page.click(`[data-mood="${tag}"]`); await wait(200);
    if (await page.textContent("#ccount") === all) throw new Error("the mood filter changed nothing");
    await page.click(`[data-mood="${tag}"]`); await wait(200);
    await page.evaluate(() => { B.psalms = B.psalms.length ? B.psalms : [{spec: "", chants: [{name: ""}]}]; openPicker(0, 0); }); await wait(300);
    await page.click(`[data-pm="${tag}"]`); await wait(300);
    await page.click(`[data-pm="${tag}"]`); await wait(300);
    await page.evaluate(() => dlg.close());
  });
  await step("Chants: filter by source; the side pane folds away and back", async () => {
    const all = await page.textContent("#ccount");
    await page.selectOption("#srcf", {index: 1}); await wait(200);
    if (await page.textContent("#ccount") === all) throw new Error("the source filter changed nothing");
    await page.selectOption("#srcf", ""); await wait(200);
    await page.click("#tab-chants .fold"); await wait(400);
    if (await page.isVisible("#q")) throw new Error("the pane didn't fold");
    await page.click("nav button[data-tab=texts]"); await wait(200); await page.click("nav button[data-tab=chants]"); await wait(200);
    if (await page.isVisible("#q")) throw new Error("the fold wasn't kept");
    await page.click("#tab-chants .fold"); await wait(400);
    if (!await page.isVisible("#q")) throw new Error("the pane didn't come back");
  });
  await step("Chants: a panel opens and shuts in the card; the row shuts", async () => {
    await page.click("#clist .card .act:has-text('Edit mood')"); await wait(400);
    if (!await page.locator("#clist .card .edit").count()) throw new Error("the panel didn't open");
    if (await page.getAttribute("#clist .card .act:has-text('Edit mood')", "aria-expanded") !== "true") throw new Error("not marked open");
    const was = await page.locator("#clist .card .starpick .star.on").count();
    await page.click("#clist .card .starpick .star[data-n='4']"); await wait(200);
    if (await page.locator("#clist .card .starpick .star.on").count() !== 4) throw new Error("four stars didn't light");
    if (await page.locator("#clist .card .facts .stars").textContent() !== "★★★★☆") throw new Error("the card doesn't show the rating");
    await page.click("#clist .card .starpick .star[data-n='4']"); await wait(200);
    if (await page.locator("#clist .card .starpick .star.on").count()) throw new Error("clicking the lit star didn't clear it");
    if (was) { await page.click(`#clist .card .starpick .star[data-n='${was}']`); await wait(200); }     // as it was
    await page.click("#clist .card .act:has-text('Edit mood')"); await wait(500);
    if (await page.locator("#clist .card .edit").count()) throw new Error("the panel didn't shut");
    await page.click("#clist .crow.open"); await wait(500);
    if (await page.locator("#clist .card").count()) throw new Error("the row didn't shut");
    await page.click("#clist .crow:not(.head) >> nth=0"); await wait(400);
  });
  await step("Psalms: the Latin under each name", async () => {
    await page.click("nav button[data-tab=texts]"); await wait(300);
    if (!/Dominus regit me/.test(await page.textContent("#tlist"))) throw new Error("no Latin in the list");
    await page.click("nav button[data-tab=chants]"); await wait(300);
    if (!await page.locator("#clist .card").count()) await page.click("#clist .crow:not(.head) >> nth=0");
    await wait(300);
  });
  await step("Chants: the music editor opens and draws", async () => {
    await page.click("#clist .card .act:has-text('Edit music')"); await wait(6000);
    if (!await page.locator("#me-pic img").count()) throw new Error("no picture");
    await page.evaluate(() => dlg.close());
  });
  await step("Chants: a new chant from a MusicXML score (not saved)", async () => {
    await page.evaluate(() => newChant());
    await page.setInputFiles("#nc-file", join(ROOT, "tests", "sample_chant.musicxml")); await wait(1500);
    if (await page.inputValue("#nc-composer") !== "Other, A. N.") throw new Error("the composer wasn't read: " + await page.textContent("#nc-imp"));
    await page.click("button:has-text('Next: the music')"); await wait(6000);
    if (!/b2 \| c4 b/.test(await page.inputValue(".me-voice >> nth=0"))) throw new Error("the soprano wasn't imported");
    if (!await page.locator("#me-pic img").count()) throw new Error("no picture");
    await page.evaluate(() => dlg.close());
  });
  await step("Chants: a score it can't use says why; warnings show; a canceled choice clears", async () => {
    await page.evaluate(() => newChant());
    await page.setInputFiles("#nc-file", {name: "notes.musicxml", mimeType: "application/xml", buffer: Buffer.from("<html>not a score</html>")});
    await wait(1200);
    if (!/notes\.musicxml: not a MusicXML score/.test(await page.textContent("#nc-imp"))) throw new Error("no message: " + await page.textContent("#nc-imp"));
    if (await page.evaluate(() => MUSIC_EDITOR.imported)) throw new Error("a bad file was kept");
    const organ = readFileSync(join(ROOT, "tests", "sample_chant.musicxml"), "utf8").replace("</part-list>",
      '<score-part id="P9"><part-name>Organ</part-name></score-part></part-list>').replace("</score-partwise>",
      '<part id="P9"><measure number="1"><note><pitch><step>G</step><octave>3</octave></pitch><duration>4</duration><voice>1</voice></note></measure></part></score-partwise>');
    await page.setInputFiles("#nc-file", {name: "with-organ.musicxml", mimeType: "application/xml", buffer: Buffer.from(organ)});
    await wait(1200);
    if (!/leaving out Organ/.test(await page.textContent("#nc-imp"))) throw new Error("no warning: " + await page.textContent("#nc-imp"));
    await page.setInputFiles("#nc-file", []); await wait(300);
    if (await page.evaluate(() => MUSIC_EDITOR.imported) || (await page.textContent("#nc-imp")).trim()) throw new Error("a canceled choice wasn't cleared");
    await page.evaluate(() => dlg.close());
  });
  await step("Psalms: a psalm and its text", async () => {
    await page.click("nav button[data-tab=texts]"); await wait(300);
    await page.evaluate(() => goText("Psalm_023")); await wait(300);
  });
  await step("Tabs: each tab keeps its own scroll position", async () => {
    await page.click("nav button[data-tab=chants]"); await wait(300);
    const y = await page.evaluate(() => { window.scrollTo(0, 400); return window.scrollY; });
    if (y < 100) throw new Error("the Chants tab is too short to scroll");
    await page.click("nav button[data-tab=upcoming]"); await wait(300);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.click("nav button[data-tab=chants]"); await wait(300);
    const back = await page.evaluate(() => window.scrollY);
    if (Math.abs(back - y) > 2) throw new Error(`Chants came back at ${back}, not ${y}`);
    await page.click("nav button[data-tab=upcoming]"); await wait(300);
    const up = await page.evaluate(() => window.scrollY);
    if (up !== 0) throw new Error(`Coming up came back at ${up}, not 0`);
  });
  await step("History: the record", async () => { await page.click("nav button[data-tab=history]"); await wait(300); });
  await step("Planner: a Sunday, a chant, transposed, the text, the preview", async () => {
    await page.click("nav button[data-tab=builder]"); await wait(500);
    // the calendar runs from two weeks ago, so take a day in it rather than a fixed date
    await page.evaluate(() => setDate(PAGE.calendar.find(c => c.options.some(o => o.texts.length)).date)); await wait(800);
    await page.evaluate(() => { B.psalms[0].chants[0] = {name: "Turle-2", from: "", shift: -2}; B.psalms[0].open = true; B.previewOpen = true; renderBuilder(); });
    await wait(5000);
    const text = await page.evaluate(() => sundayText());
    if (!/chant:\s+Turle-2 down 2/.test(text)) throw new Error("the Sunday file lacks the chant:\n" + text);
  });
  await step("Planner: a verse pointed for this service", async () => {
    await page.hover("#tab-builder .ptext .v >> nth=0"); await page.click("#tab-builder .ptext .pen >> nth=0"); await wait(300);
    const ta = page.locator("#eta"); await ta.fill((await ta.inputValue()).replace(/ \| /, "  "));
    await page.click("button:has-text('Use for this service')"); await wait(1500);
  });
  await step("Planner: the music changed for this service only", async () => {
    await page.click("text=change the music for this service"); await wait(4000);
    await page.fill(".me-voice >> nth=1", ""); await page.click("button:has-text('Use for this service')"); await wait(500);
    const text = await page.evaluate(() => sundayText());
    if (!/chant:\s+Turle-2 down 2\nmusic:\s+A_notes silent/.test(text)) throw new Error("no music: line:\n" + text);
    if (!/changed for this service: alto silent/.test(await page.textContent("#tab-builder"))) throw new Error("the preview doesn't say so");
    await wait(4000);
    const drawn = await page.evaluate(() => [...document.querySelectorAll('#tab-builder img[data-trans*="A_notes"]')].map(i => i.src.includes("/api/chant/img") && i.style.opacity === "1"));
    if (!drawn.length || !drawn.every(Boolean)) throw new Error("the changed chant wasn't drawn: " + JSON.stringify(drawn));
  });
  await step("Planner: save and check (one at a time)", async () => {
    await page.fill("#bname", "zz-ui-check"); await page.press("#bname", "Tab"); await wait(200);
    await page.evaluate(() => { checkSunday(); checkSunday(); }); await wait(4000);
    const st = await page.evaluate(() => B.status);
    if (!/Checks done|Problem/.test(st)) throw new Error("status: " + st);
    const log = await page.evaluate(() => B.log);
    if (!/Turle-2: music changed for this service \(alto silent\)/.test(log)) throw new Error("the check didn't read the music: line:\n" + log);
    await page.click("text=put the chant's own music back"); await wait(300);
    if (/music:/.test(await page.evaluate(() => sundayText()))) throw new Error("not put back");
  });
  await step("Planner: organ music in the prelude and postlude, from the library", async () => {
    await page.click("nav button[data-tab=builder]"); await wait(300);
    const got = await page.evaluate(() => {
      setDate(PAGE.calendar.filter(c => c.options.some(o => o.texts.length))[1].date);
      // _for as tools/library.py's rows_for_page sends it with each row
      LIBRARY.rows.push({Title: "Toccata for the test", Composer: "Nobody", Voicing: "organ", Season: "", _for: "organ"},
                    {Title: "Anthem for the test", Composer: "Nobody", Voicing: "SATB", Season: "", _for: "choir"});
      libChanged(); B.svc.prelude = ""; B.svc.postlude = ""; renderBuilder();
      const organ = [...document.querySelectorAll("#rep-organ option")].map(o => o.value);
      const anthem = [...document.querySelectorAll("#rep-anthem option")].map(o => o.value);
      libUse(LIBRARY.rows.length - 2);                         // + service: the organ piece goes to the prelude
      const prelude = B.svc.prelude;
      B.svc.postlude = "Sortie for the test - Nobody"; renderBuilder();
      const add = (document.querySelector("#ab-postlude") || {}).textContent || "", voicing = (document.querySelector("#lv-postlude") || {}).value;
      LIBRARY.rows.splice(-2); libChanged(); B.svc.prelude = ""; B.svc.postlude = ""; renderBuilder();
      return {organ: organ.includes("Toccata for the test - Nobody"), notAnthem: !anthem.includes("Toccata for the test - Nobody"),
              anthem: anthem.includes("Anthem for the test - Nobody"), prelude, add: /Not in the library/.test(add) || !SERVER, voicing: SERVER ? voicing : "organ"};
    });
    if (!got.organ || !got.notAnthem || !got.anthem) throw new Error("the suggestions are mixed up: " + JSON.stringify(got));
    if (got.prelude !== "Toccata for the test - Nobody") throw new Error("+ service didn't fill the prelude: " + got.prelude);
    if (!got.add || got.voicing !== "organ") throw new Error("no 'add it to the library' under the postlude: " + JSON.stringify(got));
  });
  await step("Planner: Evensong's canticles and responses, from the library", async () => {
    const got = await page.evaluate(() => {
      const keep = B.service; B.service = "Evensong";
      // _for and _slots as tools/library.py's rows_for_page sends them: a setting of both canticles, and responses
      LIBRARY.rows.push({Title: "Magnificat and Nunc dimittis in Q", Composer: "Nobody", Season: "", _for: "canticle",
                         _slots: {magnificat: "Magnificat in Q", "nunc dimittis": "Nunc dimittis in Q"}},
                        {Title: "Preces Responses for the test", Composer: "Nobody", Season: "", _for: "responses",
                         _slots: {preces: "Preces Responses for the test"}});
      libChanged(); B.svc.magnificat = ""; B.svc["nunc dimittis"] = ""; renderBuilder();
      const list = id => [...document.querySelectorAll("#rep-" + id + " option")].map(o => o.value);
      const mag = list("magnificat"), nunc = list("nunc_dimittis"), preces = list("preces"), anthem = list("anthem");
      setSvc("magnificat", "Magnificat in Q - Nobody");        // picked in the Magnificat: the Nunc dimittis follows
      const typed = B.svc["nunc dimittis"], hint = ($("#sh-magnificat") || {}).textContent || "";
      B.svc.magnificat = ""; B.svc["nunc dimittis"] = "";
      libUse(LIBRARY.rows.length - 2);                         // + service: both canticles
      const used = [B.svc.magnificat, B.svc["nunc dimittis"]];
      LIBRARY.rows.splice(-2); libChanged(); B.svc.magnificat = ""; B.svc["nunc dimittis"] = ""; B.service = keep; renderBuilder();
      return {mag: mag.includes("Magnificat in Q - Nobody"), nunc: nunc.includes("Nunc dimittis in Q - Nobody"),
              preces: preces.includes("Preces Responses for the test - Nobody"),
              notAnthem: !anthem.some(v => /in Q|Responses for the test/.test(v)), typed, used, hint: /In the library/.test(hint)};
    });
    if (!got.mag || !got.nunc || !got.preces || !got.notAnthem) throw new Error("the suggestions are mixed up: " + JSON.stringify(got));
    if (got.typed !== "Nunc dimittis in Q - Nobody" || !got.hint) throw new Error("the Nunc dimittis didn't follow: " + JSON.stringify(got));
    if (got.used.join("|") !== "Magnificat in Q - Nobody|Nunc dimittis in Q - Nobody") throw new Error("+ service: " + got.used);
  });
  await step("Planner: N/A in one field, and a Sunday without music", async () => {
    const got = await page.evaluate(() => {
      setMode("service"); const keep = B.svc["agnus dei"];
      setSvc("agnus dei", "n/a");                         // typed any way: written N/A, not taken for a piece
      const one = {text: sundayText(), hint: ($("#sh-agnus_dei") || {}).textContent || ""};
      // something typed in the service, put aside while there is no music and back when it is unticked
      B.svc["agnus dei"] = keep || ""; const organist = B.svc.organist; B.svc.organist = "ZZ"; B.noMusic = true; renderBuilder();
      const none = {text: sundayText(), todo: $("#todo").textContent, inputs: document.querySelectorAll("#tab-builder .svrow input.fill").length,
                    mail: ($("#mailcard") || {}).textContent || "(no email card)"};
      B.noMusic = false; renderBuilder();
      const back = /organist:\s+ZZ/.test(sundayText()); B.svc.organist = organist; renderBuilder();
      return {one, none, back};
    });
    if (!/agnus dei:\s+N\/A/.test(got.one.text) || !/N\/A: nothing in this place/.test(got.one.hint)) throw new Error("N/A in one field: " + JSON.stringify(got.one));
    if (!/no music: yes/.test(got.none.text) || /organist:/.test(got.none.text)) throw new Error("no music, the file:\n" + got.none.text);
    if (!/No music this Sunday/.test(got.none.todo) || got.none.inputs) throw new Error("no music, the planner: " + JSON.stringify(got.none));
    if (/Save, build/.test(got.none.mail)) throw new Error("no music, yet the email can be written: " + got.none.mail);
    if (!got.back) throw new Error("unticking no music lost the rest of the service");
  });
  await step("Sync: the confirmation opens and cancels", async () => {
    await page.click("button.sync"); await wait(200);
    await page.click("#syncpop button:has-text('Cancel')");
  });
  await step("Phone width: the Chants list is usable", async () => {
    await page.setViewportSize({width: 390, height: 800});
    await page.click("nav button[data-tab=chants]"); await wait(300);
    await page.click("#clist .crow:not(.head) >> nth=2", {timeout: 3000});
    const w = await page.evaluate(() => document.documentElement.scrollWidth);
    if (w > 400) throw new Error("the page scrolls sideways: " + w + "px");
  });
} finally {
  await browser.close();
  server.kill();
  rmSync(home, {recursive: true, force: true});
}
console.log(steps.join("\n"));
if (errors.length) { console.error("\n" + errors.join("\n")); process.exit(1); }
console.log("\nPrecentor works.");
