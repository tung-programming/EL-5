// Run npm run test:feedback in frontend/ with Chrome installed. Use the real
// checker, explorer and SQLite endpoint, but no external speech or student DB.
import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { chromium } from "playwright-core";
import { ui } from "../src/lib/uiText.js";

const cwd = fileURLToPath(new URL("../../", import.meta.url));
const local = join(cwd, "venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const python = process.env.PYTHON || (existsSync(local) ? local : "python");
const dir = mkdtempSync(join(tmpdir(), "studio-feedback-"));
const env = { ...process.env, ALGEBRA_FEEDBACK_DB: join(dir, "test.sqlite3"), SARVAM_API_KEY: "" };
let server, browser, url;

async function start() {
  server = spawn(python, ["-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "0"],
    { cwd, env, windowsHide: true, stdio: ["ignore", "ignore", "pipe"] });
  for await (const line of server.stderr.iterator({ destroyOnReturn: false })) {
    const address = line.toString().match(/http:\/\/127\.0\.0\.1:\d+/);
    if (address) {
      url = address[0];
      server.stderr.resume();
      return;
    }
  }
  throw new Error("Could not start the test server");
}

async function stop() {
  if (server?.exitCode === null && !server.killed) {
    server.kill();
    await once(server, "exit");
  }
}

before(async () => {
  browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL || "chrome" });
  await start();
});
after(async () => {
  await browser?.close();
  await stop();
  rmSync(dir, { recursive: true, force: true });
});

async function setup(t, language = "en-IN", silent = false) {
  const page = await browser.newPage({ viewport: { width: 1024, height: 760 } });
  page.setDefaultTimeout(10000);
  const errors = [], audio = [], posts = [], checks = [];
  page.on("pageerror", (error) => errors.push(error.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.addInitScript((silent) => {
    sessionStorage.setItem("welcome-heard", "yes");
    if (silent) localStorage.setItem("announcement-mode", "screen-reader");
    window.played = window.paused = 0;
    window.Audio = class extends EventTarget {
      play() { window.played++; this.onplaying?.(); return Promise.resolve(); }
      pause() { window.paused++; }
    };
  }, silent);
  await page.route("**/api/*-speech", (route) => {
    audio.push(route.request().postDataJSON());
    return route.fulfill({ contentType: "audio/mpeg", body: "mock" });
  });
  page.on("request", (request) => {
    if (request.url().endsWith("/api/feedback")) posts.push(request.postDataJSON());
    if (request.url().endsWith("/api/check-step")) checks.push(request.postDataJSON());
  });
  await page.goto(url);
  await page.waitForSelector("#previous-equation:focus");
  const press = (key) => page.keyboard.press(key);
  for (let i = 0; i < ["en-IN", "hi-IN", "kn-IN"].indexOf(language); i++) await press("l");
  const dialog = page.locator("dialog");
  const check = async (step = "3x=10", previous = "3x+5=14") => {
    if (await page.isEditable("#previous-equation")) await page.fill("#previous-equation", previous);
    await page.fill("#current-equation", step);
    const result = page.waitForResponse("**/api/check-step");
    await press("Enter");
    await result;
    await page.waitForSelector('.result:is([data-status="invalid"],[data-status="unknown"],[data-status="valid"])');
    await press("Tab");
  };
  const waitStatus = (key) => page.locator(".feedback-status").filter({ hasText: ui(language, key) }).waitFor();
  return { page, dialog, press, check, audio, posts, checks, waitStatus };
}

for (const lang of ["en-IN", "hi-IN", "kn-IN"]) {
  test(lang + " checker: instructions, focus, both ratings, duplicate and cancel", async (t) => {
    const { page, dialog, check, press, posts, checks, audio, waitStatus } = await setup(t, lang);
    await check();
    await page.waitForFunction(() => window.played > 0);
    await press("u");
    await press("d");
    assert.equal(posts.length, 0);
    const origin = await page.evaluateHandle(() => document.activeElement);
    const paused = await page.evaluate(() => window.paused);
    const prompt = page.waitForRequest("**/api/explorer-speech");
    await press("Shift+a");
    assert.deepEqual((await prompt).postDataJSON(), {
      lang, text: ui(lang, "feedbackQuestion") + " " + ui(lang, "feedbackInstructions"),
    });
    assert.ok(await page.evaluate(() => window.paused) > paused);
    assert.equal(await dialog.getAttribute("lang"), lang);
    assert.equal(await page.locator(":focus").innerText(), ui(lang, "feedbackTitle"));
    if (process.env.FEEDBACK_SCREENSHOTS) {
      await dialog.screenshot({ path: join(process.env.FEEDBACK_SCREENSHOTS, lang + ".png") });
    }
    for (const key of ["e", "l", "?", "q"]) await press(key);
    assert.equal(await page.locator("html").getAttribute("lang"), lang);
    assert.equal(await page.locator(".key-help").count(), 0);
    await press("Shift+Tab");
    assert.equal(await page.locator(":focus").getAttribute("aria-keyshortcuts"), "Escape");
    await press("Tab");
    assert.equal(await page.locator(":focus").getAttribute("aria-keyshortcuts"), "U");
    const confirmation = page.waitForRequest((r) => r.url().endsWith("/api/explorer-speech") &&
      r.postDataJSON().text === ui(lang, "feedbackSaved"));
    await press("u");
    await waitStatus("feedbackSaved");
    assert.equal((await confirmation).postDataJSON().lang, lang);
    assert.ok(await page.evaluate((el) => document.activeElement === el, origin));
    assert.equal(posts[0].rating, "good");
    assert.equal(posts[0].verification_verdict, "invalid");
    assert.equal(posts[0].speech_provider, "sarvam");
    assert.equal(posts[0].language, lang);
    assert.ok(await page.isVisible('.result[data-status="invalid"]'));
    await press("a");
    await waitStatus("feedbackDuplicate");
    assert.equal(posts.length, 1);
    await page.getByText(ui(lang, "detail"), { exact: true }).click();
    await press("a");
    await press("Shift+d");
    await waitStatus("feedbackSaved");
    assert.equal(posts[1].explanation_type, "detailed");
    assert.equal(posts[1].rating, "bad");
    assert.notEqual(posts[1].explanation_id, posts[0].explanation_id);
    assert.equal(checks.length, 1);
    await check("3x=9");
    await press("a");
    await press("Escape");
    await waitStatus("feedbackCancelled");
    assert.equal(posts.length, 2);
    assert.equal(await page.locator(".history li").count(), 2);
    assert.equal(audio.filter(({ text }) => text.startsWith(ui(lang, "feedbackQuestion"))).length, 1);
  });

  test(lang + " explorer: spoken instructions, U, D and Escape at high zoom", async (t) => {
    const { page, press, dialog, posts, waitStatus } = await setup(t, lang);
    await page.setViewportSize({ width: 360, height: 400 });
    await press("e");
    await press("Enter");
    await page.waitForSelector('[role="treeitem"]:focus');
    const requestFor = (key) => page.waitForRequest((r) => r.url().endsWith("/api/explorer-speech") &&
      r.postDataJSON().lang === lang && r.postDataJSON().text.startsWith(ui(lang, key)));
    const prompt = requestFor("feedbackQuestion");
    await press("a");
    await prompt;
    assert.ok(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth));
    const confirm = requestFor("feedbackSaved");
    await press("u");
    await confirm;
    await waitStatus("feedbackSaved");
    assert.equal(posts[0].explanation_type, "opening");
    await press("ArrowDown");
    await press("a");
    await press("d");
    await waitStatus("feedbackSaved");
    assert.equal(posts[1].explorer_node_id, "n0.0");
    assert.equal(posts[1].explanation_type, "quick");
    await press("ArrowDown");
    await press("a");
    await press("Escape");
    await waitStatus("feedbackCancelled");
    assert.equal(posts.length, 2);
  });

  test(lang + " explorer: screen reader, current node, focus and depth", async (t) => {
    const { page, press, dialog, posts, audio, waitStatus } = await setup(t, lang, true);
    await press("e");
    await press("Enter");
    await page.waitForSelector('[role="treeitem"]:focus');
    await press("ArrowDown");
    await press("i");
    await press("a");
    assert.equal(await dialog.locator("#feedback-instructions").textContent(), ui(lang, "feedbackInstructions"));
    await press("ArrowDown");
    await press("Tab");
    await press("Enter");
    await waitStatus("feedbackSaved");
    assert.equal(await page.locator(":focus").getAttribute("data-node-id"), "n0.0");
    assert.equal(posts[0].explorer_node_id, "n0.0");
    assert.equal(posts[0].explorer_node_role, "left_side");
    assert.equal(posts[0].explanation_type, "detailed");
    assert.equal(posts[0].speech_provider, "screen_reader");
    await press("a");
    await waitStatus("feedbackDuplicate");
    await press("c");
    await press("a");
    await press("Tab");
    await press("Tab");
    await press("Space");
    await waitStatus("feedbackSaved");
    assert.equal(posts[1].rating, "bad");
    assert.equal(posts[1].explanation_type, "context");
    await press("r");
    await press("a");
    await press("Escape");
    await waitStatus("feedbackCancelled");
    assert.equal(posts.length, 2);
    assert.deepEqual(audio, []);
  });
}

test("editing, modifiers, help toggle, unknown verdict, mouse and narrow dialog", async (t) => {
  const { page, press, check, dialog, posts, waitStatus } = await setup(t, "en-IN", true);
  await press("Tab");
  await press("Tab");
  await press("a");
  await waitStatus("feedbackMissing");
  await check("x=2", "x^3=8");
  await page.focus("#current-equation");
  await press("a");
  assert.match(await page.inputValue("#current-equation"), /a/);
  await press("Tab");
  for (const key of ["Alt+a", "Control+a", "Meta+a"]) await press(key);
  for (const options of [{ isComposing: true }, { repeat: true }]) {
    await page.dispatchEvent(":focus", "keydown", { key: "a", ...options });
  }
  assert.equal(await dialog.isVisible(), false);
  await press("?");
  await page.locator(".key-help").getByText("Give feedback on the explanation").waitFor();
  await page.locator(".feedback-keys input").uncheck();
  await press("Escape");
  await press("Tab");
  await press("a");
  assert.equal(await dialog.isVisible(), false);
  await page.setViewportSize({ width: 320, height: 360 });
  await page.getByText("Give feedback", { exact: true }).click();
  await press("u");
  assert.ok(await dialog.isVisible());
  assert.ok(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth));
  await dialog.locator(".rating").last().click();
  await waitStatus("feedbackSaved");
  assert.equal(posts[0].verification_verdict, "unknown");
});

test("pending request locks buttons, failure allows an idempotent retry", async (t) => {
  const { page, press, check, dialog, posts, waitStatus } = await setup(t);
  await check();
  let respond;
  await page.route("**/api/feedback", (route) => new Promise((resolve) => {
    respond = () => resolve(route.fulfill({ status: 503 }));
  }), { times: 1 });
  await press("a");
  await press("d");
  await waitStatus("feedbackSaving");
  await press("u");
  await press("d");
  assert.equal(await dialog.locator(".rating:disabled").count(), 2);
  assert.equal(posts.length, 1);
  respond();
  await waitStatus("feedbackFailed");
  await press("d");
  await waitStatus("feedbackSaved");
  assert.deepEqual(posts[0], posts[1]);
});

test("late audio and a late response cannot affect a closed dialog", async (t) => {
  const { page, press, check, posts, dialog, waitStatus } = await setup(t);
  await check();
  await page.waitForFunction(() => window.played > 0);
  let releaseAudio, releaseWrite;
  await page.route("**/api/explorer-speech", (route) => new Promise((resolve) => {
    releaseAudio = () => resolve(route.fulfill({ contentType: "audio/mpeg", body: "late" }));
  }), { times: 1 });
  await page.route("**/api/feedback", (route) => new Promise((resolve) => {
    releaseWrite = () => resolve(route.fulfill({ json: { success: true } }));
  }), { times: 1 });
  const prompt = page.waitForRequest("**/api/explorer-speech");
  await press("a");
  await prompt;
  await press("u");
  await waitStatus("feedbackSaving");
  await press("Escape");
  await waitStatus("feedbackUnconfirmed");
  await page.waitForFunction(() => window.played === 2);
  releaseAudio();
  releaseWrite();
  await page.waitForLoadState("networkidle");
  assert.equal(await page.evaluate(() => window.played), 2);
  assert.equal(posts.length, 1);
  assert.equal(await dialog.isVisible(), false);
  await waitStatus("feedbackUnconfirmed");
});

test("Kannada has no English speech fallback when neither voice is available", async (t) => {
  const { page, press, check, dialog } = await setup(t, "kn-IN");
  await check();
  await page.evaluate(() => {
    window.speechSynthesis.getVoices = () => [{ lang: "en-IN" }];
    window.speechSynthesis.speak = () => { window.wrongVoice = true; };
  });
  await page.route("**/api/explorer-speech", (route) => route.fulfill({ status: 503 }));
  await press("a");
  await dialog.getByText(ui("kn-IN", "feedbackNoAudio"), { exact: false }).first().waitFor();
  assert.equal(await page.evaluate(() => window.wrongVoice), undefined);
  assert.ok(await dialog.getByText(ui("kn-IN", "feedbackGood")).isVisible());
});

test("a new process can read all committed ratings and no cancellations", async () => {
  await stop();
  await start();
  const report = execFileSync(python, ["-m", "feedback.summary"], { cwd, env, encoding: "utf8" });
  assert.match(report, /^Total 20 .*Good 9 .*Bad 11 /);
});
