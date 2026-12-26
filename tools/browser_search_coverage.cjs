const assert = require('node:assert/strict');

// Run on staging or Pages. Only the staging run simulates a slow connection.
module.exports = async function checkCoverage(page, go, report, width, delayGuide = false) {
  const find = selector => page.locator(selector);
  const submit = async query => {
    await find('#fulltext-query').fill(query);
    await find('#fulltext-query').press('Enter');
  };
  const loaded = () => page.waitForFunction(() =>
    !/検索中|入力してください/.test(document.querySelector('#fulltext-status')?.textContent || '検索中'));
  const inView = element => element.evaluate(node => {
    const rect = node.getBoundingClientRect();
    return rect.top > (document.querySelector('.reader-toc summary')?.getBoundingClientRect().bottom || 0)
      && rect.bottom < innerHeight;
  });
  if (delayGuide) {
    let release;
    const wait = new Promise(resolve => { release = resolve; });
    const path = '**/kodama-nagami/search.json';
    const hold = async route => { await wait; await route.continue(); };
    await page.context().route(path, hold);
    try {
      await go('/search/?q=等長埋め込み&exact=1');
      await loaded();
      await find('#statement-match-results a').first().waitFor();
      assert.equal(await find('#fulltext-results > li').count(), 3);
      assert.match(await find('#material-status').textContent(), /検索しています/);
    } finally {
      release();
    }
    await page.waitForFunction(() => document.querySelector('#material-status').textContent.includes('件が一致'));
    await page.context().unroute(path, hold);
    report.checks.push(width + 'px body and statements arrive while the bibliography is pending');
  }
  await go('/search/?q=Urysohn&exact=1');
  await loaded();
  assert.match(await find('#metadata-status').textContent(), /^4件/);
  await find('#fulltext-exact').uncheck();
  await loaded();
  assert.match(await find('#metadata-status').textContent(), /^14件/);
  await submit('ディリクレ積分');
  await loaded();
  await page.waitForFunction(() => document.querySelectorAll('#fulltext-results > li > p:has(mfrac)').length === 2);
  const denominators = await find('#fulltext-results > li > p').evaluateAll(nodes =>
    nodes.map(p => [...p.querySelectorAll('mfrac')].some(f =>
      f.firstElementChild.textContent === 'π' && f.lastElementChild.textContent === '2')));
  assert.deepEqual(denominators, [true, true]);
  assert.equal(await find('#fulltext-results p math [id], #fulltext-results p math a').count(), 0);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  report.checks.push(width + 'px exact metadata and MathML in both integral excerpts');

  const ids = async q => {
    await submit(q);
    await page.waitForFunction(() => document.querySelector('#material-status').textContent.includes('件が一致'));
    return find('#material-results a').evaluateAll(links => links.map(link => link.hash));
  };
  assert.deepEqual(await ids('松島 222頁'), ['#MATS-0285']);
  assert.deepEqual((await ids('松島 199ページ')).sort(), ['#MATS-0177', '#MATS-0180', '#MATS-0285']);
  for (const key of ['M1', 'COL', 'F4', 'UR-B001', 'UR34']) {
    assert.deepEqual(await ids(key), ['#' + key]);
  }
  report.checks.push(width + 'px secondary printed pages and exact catalogue identifiers');

  await submit('コンパクト開位相');
  await find('#fulltext-exact').check();
  await loaded();
  const destination = find('#fulltext-results h2 a[href*="2024-01-04-05"]');
  await destination.click();
  const mark = find('mark.pagefind-highlight').filter({hasText: 'コンパクト開位相'}).first();
  await mark.waitFor();
  await page.waitForFunction(() => {
    const mark = document.querySelector('mark.pagefind-highlight');
    return mark && mark.getBoundingClientRect().bottom < innerHeight;
  });
  assert(await inView(mark));
  await go('/papers/2023-12-01-02/html/');
  await find('.reader-toc summary').waitFor();
  assert.deepEqual(await find('.reader-toc a[href^="#bib"]').evaluateAll(links => links.map(a => a.textContent.trim())),
    ['タイトルの参考にした映画', 'はてなブログ「電波通信」', '和文参考文献', '一般の参考文献']);
  await go('/papers/2017-06-25-01/html/');
  assert.equal(await find('.html-version-header nav a[href$=".pdf"]').getAttribute('href'), '../main.pdf');
  report.checks.push(width + 'px direct passage, distinct bibliographies and missing PDF action');

  await go('/statements/?q=逆関数定理');
  const status = find('#lookup-status');
  await find('#lookup-results li').first().waitFor();
  assert.match(await status.textContent(), /見出し・主張 2件／原稿名による一致 47件/);
  await find('#lookup-claims').check();
  await page.waitForFunction(() => document.querySelectorAll('#lookup-results li').length === 2);
  assert.equal(new URL(page.url()).searchParams.get('claims'), '1');
  assert.match(await find('#lookup-facets a').first().getAttribute('href'), /claims=1/);
  await find('#lookup-claims').uncheck();
  for (const [query, count] of [['∈', 1037], ['≤', 288], ['π', 56], ['ℝ', 483], ['\\emptyset', 110], ['∅', 110]]) {
    await find('#lookup-query').fill(query);
    await find('#lookup-results li').first().waitFor();
    assert((await status.textContent()).startsWith(count + '件'), query + ' ' + await status.textContent());
  }
  await find('#lookup-results .formula-match').first().waitFor();
  await find('#lookup-facets a').first().click();
  await page.waitForFunction(() => document.querySelector('#statement-query')?.value === '∅');
  assert.equal(await find('#statement-query').inputValue(), '∅');
  await find('li:not([hidden]) .formula-match').first().waitFor();
  report.checks.push(width + 'px theorem symbols and claims-only filtering');
};
