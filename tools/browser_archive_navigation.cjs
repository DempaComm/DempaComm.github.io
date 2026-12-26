// Shared acceptance checks for the staged site and the published Pages site.
const assert = require('node:assert/strict');

module.exports = async function archiveNavigation(page, go, report, width) {
  const fits = async selector => {
    const excess = await page.locator(selector).first().evaluate(el =>
      Math.max(el.scrollWidth - el.clientWidth, document.documentElement.scrollWidth - innerWidth));
    assert(excess < 3, selector + ' overflows by ' + excess + 'px at ' + width);
  };
  await go('/');
  const updates = page.locator('#recent-revisions');
  assert.equal(await updates.locator(':scope > ol li').count(), 5);
  await updates.locator('summary').click();
  const dates = await updates.locator('time').evaluateAll(times => times.map(time => time.dateTime));
  assert(dates.length >= 58);
  assert.deepEqual(dates, [...dates].sort().reverse());
  await fits('#recent-revisions');
  await updates.locator('li a').first().click();
  await page.locator('#corrections-title').waitFor();

  for (const slug of ['2026-10-11-01', '2026-11-08-01', '2026-11-13-01']) {
    await go('/lineage/#paper-' + slug);
    const timeline = page.locator('#paper-' + slug + '[open] .lineage-timeline');
    await timeline.waitFor();
    assert.match(await timeline.innerText(), /数識電収で初出/);
    assert.doesNotMatch(await timeline.innerText(), /電波通信で初出/);
    const instants = await timeline.locator('time').evaluateAll(times => times.map(t => Date.parse(t.dateTime)));
    assert.deepEqual(instants, [...instants].sort((a, b) => a - b));
  }
  await go('/papers/2016-12-09-01/');
  await page.locator('.lineage-relations a[href="../2026-10-11-01/"]').click();
  await page.locator('.lineage-relations a[href="../2016-12-09-01/"]').waitFor();
  await page.locator('a[href*="graph/?paper="]').click();
  await page.locator('.graph-related').filter({hasText:'未完のリスト'}).waitFor({state:'attached'});

  await go('/statements/kinds/theorem/?paper=2026-07-02-01');
  const titles = await page.locator('.statement-list li[data-paper="2026-07-02-01"] > a').allTextContents();
  const earlier = titles.findIndex(s => s.includes('2.8.'));
  assert(earlier >= 0 && earlier < titles.findIndex(s => s.includes('2.31.')));
  await go('/statements/');
  const lookup = async query => {
    await page.locator('#lookup-query').fill(query);
    await page.locator('#lookup-results li').first().waitFor();
    return page.locator('#lookup-status').innerText();
  };
  assert.equal(await lookup('Urysohnの補題'), await lookup('ウリゾーンの補題'));
  assert.equal(await lookup('Tietze'), await lookup('ティーツェ'));
  assert.equal(await lookup('ティーチェ'), await lookup('Tietze'));
  await lookup('領域不変性定理');
  await page.locator('#lookup-results a[href$="#compare-invariance-of-domain"]').first().click();
  const comparison = page.locator('#compare-invariance-of-domain');
  assert.equal(await comparison.locator('a.proof-preparation').count(), 3);
  await fits('#compare-invariance-of-domain');
  await comparison.locator('li > a').first().click();
  assert.equal(new URL(page.url()).hash, '#Thmthm38');
  await page.locator('details.proof-guide summary').click();
  await page.locator('details.proof-guide a[href$="#S4.Thmthm2"]').click();
  assert.equal(new URL(page.url()).hash, '#S4.Thmthm2');
  await page.locator('details.proof-guide summary').click();
  await fits('details.proof-guide');

  await go('/');
  await page.locator('#home-query').fill('MATS-0001');
  await page.locator('#home-query').press('Enter');
  const materials = page.locator('#material-results');
  await materials.locator('a[href$="#MATS-0001"]').click();
  await page.locator('article#MATS-0001').waitFor();
  await go('/search/?q=UR34');
  await materials.locator('a[href$="#UR34"]').waitFor();
  assert.equal(await materials.locator('li').count(), 1);
  assert.equal(await page.locator('#fulltext-results li').count(), 0);
  await materials.locator('a').click();
  assert.match(await page.locator('#UR34 h3').innerText(), /Über nulldimensionale Punktmengen/);
  await fits('#UR34');
  await page.locator('#UR34 a[href="#O34"]').first().click();
  assert.equal(new URL(page.url()).hash, '#O34');
  await go('/search/?q=Morita%20completions');
  const morita = materials.locator('a[href$="#ref-Morita1970Completions"]');
  await morita.waitFor();
  await fits('#material-results');
  await morita.click();
  await page.locator('#ref-Morita1970Completions').waitFor();
  report.checks.push(width + ': revisions, origins, explicit relations, statement order, aliases, proof comparisons, material anchors');
};
