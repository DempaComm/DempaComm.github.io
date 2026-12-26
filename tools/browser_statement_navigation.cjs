// Run the same reader journeys on staging and on the published Pages site.
const assert = require('node:assert/strict');

module.exports = async function statementNavigation(page, go, report, width) {
  const fits = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2),
    'Horizontal document overflow at ' + width + 'px on ' + page.url());
  const root = page.locator('#lookup-results');
  const lookup = async query => {
    await page.locator('#lookup-query').fill(query);
    await root.locator('li').first().waitFor();
    return root.locator('li > a').evaluateAll(links => links.map(a => a.href));
  };
  await go('/statements/');
  assert.equal(await page.locator('[data-statement-directory] .explore-card').count(), 12);
  const numbered = await lookup('定理4.2');
  assert.deepEqual(await lookup('定理 4.2'), numbered);
  assert.deepEqual(await lookup('Theorem 4.2'), numbered);
  assert(numbered.some(url => url.endsWith('#S4.Thmthm2')));
  const hits = (await lookup('等長埋め込み')).filter(url => url.includes('/papers/2018-')).sort();
  assert(hits.length >= 11);
  await go('/statements/years/2018/?q=等長埋め込み');
  const scoped = page.locator('.statement-list li:not([hidden])');
  assert.deepEqual((await scoped.locator('> a').evaluateAll(links => links.map(a => a.href))).sort(), hits);
  await scoped.locator('.statement-match mark').first().waitFor();
  assert.equal(await scoped.locator('.statement-match:has(math)').count(), 14);
  assert(!/\\[a-z]+/i.test((await scoped.locator('.statement-match').allTextContents()).join(' ')));
  assert.equal(await scoped.locator('math mark').count(), 0);
  await fits();
  await go('/statements/kinds/theorem/?q=等長埋め込み');
  await scoped.locator('mark').first().waitFor();
  await go('/statements/kinds/counterexample/?q=切り詰め 有限入射性');
  const example = scoped.locator('a[href$="#S7.Thmthm2"]');
  await example.click();
  await page.locator('[id="S7.Thmthm2"]').waitFor();
  assert.equal(new URL(page.url()).hash, '#S7.Thmthm2');
  await fits();
  report.checks.push(width + 'px statement categories, numbers, passage matches and counterexample');

  await go('/statements/?q=距離空間');
  await page.locator('#lookup-more').click();
  const result = root.locator('li > a').nth(24);
  await result.scrollIntoViewIfNeeded();
  const href = await result.evaluate(a => a.href);
  await result.click();
  await page.waitForURL(href);
  await page.goBack();
  await page.waitForFunction(href => document.querySelectorAll('#lookup-results li').length === 40
    && document.activeElement.href === href, href);
  assert(await result.evaluate(a => a.getBoundingClientRect().bottom > 0 && a.getBoundingClientRect().top < innerHeight));
  await page.reload();
  await page.waitForFunction(() => document.querySelectorAll('#lookup-results li').length === 40);
  await lookup('定理4.2');
  assert.equal(await root.locator('li').count(), numbered.length);
  report.checks.push(width + 'px result count, focus and return position');

  for (const query of ['松島 4ページ', '松島 4頁', '松島 原本4頁', '児玉 定理39.2', '児玉 定理 39.2']) {
    await go('/search/?q=' + encodeURIComponent(query));
    const links = page.locator('#material-results li a');
    await links.first().waitFor();
    if (query.startsWith('松島')) {
      assert.equal(await links.count(), 1);
      assert.match(await links.first().getAttribute('href'), /#MATS-0001$/);
    } else {
      assert.match(await links.first().getAttribute('href'), /#match-morita1970-39-2-full/);
    }
  }
  await go('/papers/2022-05-21-01/html/');
  const toc = page.locator('.reader-toc');
  await toc.locator('summary').click();
  assert(await toc.locator('nav a').count() >= 25);
  const jump = toc.locator('a[href="#S3"]');
  const title = await jump.textContent();
  await jump.click();
  await page.waitForFunction(t => document.querySelector('.reader-toc summary').textContent.includes(t), title);
  assert(await page.evaluate(() => document.querySelector('#S3').getBoundingClientRect().top >=
    document.querySelector('.reader-toc').getBoundingClientRect().bottom - 1));
  await toc.locator('summary').click();
  await toc.locator('a[href="#main-content"]').click();
  assert.equal(new URL(page.url()).hash, '#main-content');
  for (const slug of ['2022-03-12-02', '2024-07-21-01', '2023-12-01-02']) {
    await go('/papers/' + slug + '/html/');
    await fits();
  }
  report.checks.push(width + 'px numbered materials, sticky contents and narrow reading layouts');

  await go('/papers/2022-03-12-02/');
  const citations = page.locator('.paper-citations');
  await citations.locator('a[href$="#bib.bib3"]').first().waitFor();
  await citations.locator('a[href$="#p12"]').first().waitFor();
  await citations.locator('a[href="../2021-02-28-01/"]').click();
  await citations.locator('a[href="../2022-03-12-02/"]').waitFor();
  await fits();
  await citations.locator('a[href*="citations=1"]').click();
  await page.locator('.graph-evidence a[href$="#bib.bib3"]').waitFor();
  assert(await page.locator('.graph-connection.citation[marker-end]').count() > 0);
  await page.locator('.graph-evidence a[href$="#p12"]').first().click();
  assert.equal(new URL(page.url()).hash, '#p12');
  await go('/graph/?citations=1');
  await page.locator('.graph-connection.citation').first().waitFor({state: 'attached'});
  assert(await page.locator('.graph-connection.citation').count() >= 80);
  await page.locator('.graph-settings summary').click();
  await page.locator('#graph-citations').uncheck();
  await page.locator('.graph-connection.tags').first().waitFor({state: 'attached'});
  assert.equal(await page.locator('.graph-connection.citation').count(), 0);
  report.checks.push(width + 'px directed references, evidence, graph switch and return to text');
};
