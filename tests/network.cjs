// Optional Playwright check against a fresh --relationships demo.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined, headless: true});
  const origin = "http://127.0.0.1:" + (process.env.PORT || 8080);
  try {
    const page = await browser.newPage();
    const errors = [];
    page.setDefaultTimeout(5000);
    page.on("pageerror", e => errors.push(e.message));
    await page.route("**/*", route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      errors.push("External request");
      return route.abort();
    });
    await page.goto(origin);
    await page.locator("#detail h2").waitFor();
    // Avoid editing any real workspace.
    assert.equal(await page.locator("#mode").innerText(), "Synthetic demo");
    for (const width of [1280, 390, 320]) {
      await page.setViewportSize({width, height: 820});
      assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    }
    await page.selectOption("#degree", "2nd");
    assert.equal(await page.locator(".contact").count(), 1);
    assert.match(await page.locator("#detail").innerText(), /Known through · Rory Lane/);
    await page.selectOption("[name=stage]", "Introduction requested");
    await page.fill("[name=note]", "Fictional intro request");
    await page.click(".primary");
    await page.locator("#status").getByText(/Update saved/).waitFor();
    assert.match(await page.locator("#detail").innerText(), /Sales · Unreviewed/);
    await page.click("[data-view=review]");
    assert.equal(await page.locator(".contact").count(), 1);
    assert.match(await page.locator("#detail").innerText(), /Ari Reed/);
    await page.click("[data-view=all]");
    await page.fill("#query", "Kai Lake");
    assert.equal(await page.locator("form").count(), 0);
    assert.deepEqual(errors, []);
    console.log("Relationship filters, editing, hold and responsive layout passed.");
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
