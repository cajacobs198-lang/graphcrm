// Optional Playwright check. Use a fresh demo with the default eight accounts.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH || undefined, headless:true, args:['--disable-dev-shm-usage','--disable-background-networking','--no-first-run']});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:880},deviceScaleFactor:1});
    const errors = [];
    const origin='http://127.0.0.1:'+(process.env.PORT||8080);
    page.setDefaultTimeout(7000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console', m=>{if(m.type()==='error') console.error(m.text());});
    await page.route('**/*', r=>{if(new URL(r.request().url()).origin!==origin){errors.push('Unexpected outbound request');return r.abort();}return r.continue();});
    const click = s=>page.locator(s).click();
    const check = async s=>await page.locator(s).first().waitFor();
    async function reset() {
      await click('#reset');
      await click('#confirm [value=ok]');
      await check('#notice:text("Demo restored")');
    }
    await page.goto(origin);
    await check('.node');
    await reset();
    await page.waitForFunction(()=>document.getElementById("notice").hidden);
    console.log('Testing',await page.locator('#backend').innerText());
    for(const [width,height] of [[1440,880],[1180,740],[390,844],[320,720]]) {
      await page.setViewportSize({width,height});
      await page.waitForTimeout(150);
      if (process.env.CAPTURE_DIR) await page.screenshot({path:process.env.CAPTURE_DIR+'/ui-'+width+'.png',fullPage:true});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
      const clipped=await page.evaluate(()=>{
        const b=document.querySelector('svg.diagram').getBoundingClientRect();
        return Array.from(document.querySelectorAll('.diagram text')).filter(n=>{const r=n.getBoundingClientRect();return r.x<b.x||r.right>b.right||r.bottom>b.bottom||r.y<b.y;}).map(n=>n.textContent);
      });
      assert.deepEqual(clipped,[]);
    }
    await click('[data-node="northstar-p2"]');
    await check('#inspector :text("Review needed")');
    assert.equal(await page.locator('[data-action]').count(),0);
    await page.setViewportSize({width:1440,height:880});
    await click('[data-node="northstar-p1"]');
    // Pause one response to verify that a second write cannot be lost.
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    await page.route(origin+'/api/action', async route => {
      await pending;
      await route.continue();
    }, {times: 1});
    try {
      await click('[data-action="queue"]');
      await check('#saving');
      for (const selector of ['#visit', '#reset', '[data-action="withdraw"]']) {
        assert(await page.locator(selector).isDisabled());
      }
      await click('[data-node="score"]');
      await click('[data-node="northstar-p1"]');
      assert(await page.locator('[data-action="withdraw"]').isDisabled());
    } finally { release(); }
    await check('[data-action="simulate"]');
    await click('[data-action="withdraw"]');
    await check('#inspector :text("Blocked")');
    assert.equal(await page.locator('[data-action]').count(),0);
    await click('#visit');
    await check('#count:text("7 events")');
    await click('[data-node="score"]');
    await check('#inspector :text("87 / 100")');
    await click('#reset');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(250);
    await check('#inspector :text("87 / 100")');
    await click('#log');
    assert.equal(await page.locator('.history .activity').count(),7);
    await click('#map');
    await page.locator('#preset').selectOption('ready');
    assert.equal(await page.locator('.account').count(),2);
    await page.locator('#search').fill("Cind");
    await click('.account');
    await click('[data-action="queue"]');
    await click('[data-action="simulate"]');
    await check('#inspector :text("Simulated locally")');
    await reset();
    assert.equal(await page.locator('.account').count(),8);
    await click('#reset');
    await page.keyboard.press('Escape');
    await check('#count:text("6 events")');
    assert.deepEqual(errors,[]);
    console.log('PASS viewport checks, selection, evidence, queue, withdraw, visit, activity, filter, simulate, reset. No external network activity from app.');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
