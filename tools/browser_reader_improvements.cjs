// Reader journeys shared by desktop and narrow-screen checks.
const assert = require('node:assert/strict');

module.exports = async function checkReaderImprovements(page, go, report, width) {
  await go('/');
  await page.locator('#home-query').fill('下半連続');
  await page.locator('#home-query').press('Enter');
  await page.locator('#metadata-results li:visible').first().waitFor();
  assert.equal(await page.locator('#metadata-results li:visible').count(), 2);
  await page.waitForFunction(() => document.querySelector('#fulltext-results').children.length === 4);
  const section = page.locator('#fulltext-results .fulltext-passages a').first();
  await section.click();
  assert(new URL(page.url()).hash);
  await page.goBack();
  await page.locator('#metadata-results li:visible').first().waitFor();
  assert.equal(await page.locator('#fulltext-query').inputValue(), '下半連続');

  await go('/statements/');
  const query = page.locator('#lookup-query');
  await query.fill('ウリゾーンの補題');
  const named = page.locator('#lookup-results li').filter({hasText: '定理 7 (ウリゾーンの補題)'});
  await named.locator('.statement-excerpt math').first().waitFor();
  await named.locator('a').first().click();
  assert.equal(new URL(page.url()).hash, '#Thmtheorem7');
  await page.goBack();
  await query.fill('素数は無限に存在する');
  const prime = page.locator('#lookup-results li').filter({hasText:'定理 4.'}).filter({hasText:'素数の無限性'});
  await prime.waitFor();
  assert.match(await prime.locator('p').innerText(), /素数は無限に存在する/);

  await go('/papers/2026-11-08-01/');
  await page.getByRole('link', {name: '原本の頁から誤植表を引く'}).click();
  await page.locator('#printed-page').fill('４頁');
  await page.locator('#printed-page').press('Enter');
  const issue = page.locator('#MATS-0001');
  await issue.waitFor();
  assert.match(await issue.innerText(), /条件・解釈を要確認/);
  assert.match(await issue.innerText(), /条件を区別する反例/);
  assert(await issue.locator('math').count() > 0);
  assert((await issue.innerText()).includes('§1'));
  await issue.locator('a').first().click();
  assert.equal(new URL(page.url()).hash, '#MATS-0001');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

  await go('/reading-paths/');
  await page.getByRole('link', {name: /正規空間で連続関数をどう作るか/}).click();
  assert.equal(await page.getByRole('link', {name:'原稿ページ',exact:true}).count(), 3);
  await page.getByRole('link', {name:'原稿ページ',exact:true}).last().click();
  assert.match(new URL(page.url()).pathname, /2016-01-31-01/);
  await go('/papers/2026-11-13-01/');
  await page.getByRole('link', {name:/最終改訂.*変更点/}).click();
  assert.equal(new URL(page.url()).hash, '#corrections-title');
  assert.match(await page.locator('.correction-list').innerText(), /UR34の著者順/);
  await go('/papers/2015-09-01-01/html/');
  const readerNav = page.getByRole('navigation', {name:'HTML版の案内'});
  await readerNav.getByRole('link', {name:/最終改訂.*変更点/}).click();
  assert.equal(new URL(page.url()).pathname, '/papers/2015-09-01-01/');
  assert.equal(new URL(page.url()).hash, '#corrections-title');
  report.checks.push(width + ': catalog and text search, theorem statement search, errata pages, reading path and revision links');
};
