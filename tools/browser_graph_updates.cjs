// Verify the actual work done on a drag/filter, without machine-specific timing limits.
const assert = require('node:assert/strict');

module.exports = async function checkGraphUpdates(page, go, report, graphData) {
  await go('/graph/?spacing=100');
  const svg = page.locator('#paper-graph');
  const points = svg.locator('.graph-point');
  await points.first().waitFor();
  await svg.evaluate(element => element.scrollIntoView({block: 'center'}));
  const start = await svg.evaluate(element => {
    const bounds = element.getBoundingClientRect();
    const nodes = [...element.querySelectorAll('.graph-point')];
    const lines = [...element.querySelectorAll('line')];
    const items = [...document.querySelectorAll('#graph-paper-list li')];
    const mutations = [];
    const observer = new MutationObserver(batch => mutations.push(...batch));
    for (const node of nodes) {
      const dot = node.querySelector('.graph-point-dot').getBoundingClientRect();
      const x = dot.x + dot.width / 2, y = dot.y + dot.height / 2;
      if (x < bounds.x + 60 || x > bounds.right - 100 || y < bounds.y + 80 || y > bounds.bottom - 100) continue;
      if (document.elementFromPoint(x, y)?.closest('.graph-point') !== node) continue;
      const {e, f} = node.transform.baseVal.getItem(0).matrix;
      const incident = lines.filter(line => [1, 2].some(i =>
        Math.abs(Number(line.getAttribute('x' + i)) - e) < 0.001 &&
        Math.abs(Number(line.getAttribute('y' + i)) - f) < 0.001));
      if (!incident.length) continue;
      window.graphCheck = {nodes, lines, items, node, incident, mutations, observer};
      observer.observe(element, {subtree: true, attributeFilter: ['transform', 'x1', 'y1', 'x2', 'y2', 'r']});
      return {x, y, slug: node.dataset.graphSlug};
    }
  });
  assert(start, 'Expected a visible connected node');
  await page.mouse.move(start.x, start.y);
  await page.mouse.down();
  await page.mouse.move(start.x + 36, start.y + 18, {steps: 4});
  await page.mouse.up();
  const result = await page.evaluate(() => {
    const {node, incident, mutations, observer} = window.graphCheck;
    observer.disconnect();
    const touched = new Set(mutations.map(record => record.target));
    const {e, f} = node.transform.baseVal.getItem(0).matrix;
    window.graphCheck.position = node.getAttribute('transform');
    return {count: touched.size, degree: incident.length, attached: incident.every(line =>
      touched.has(line) && [1, 2].some(i => Math.abs(Number(line.getAttribute('x' + i)) - e) < 0.001 &&
        Math.abs(Number(line.getAttribute('y' + i)) - f) < 0.001))};
  });
  assert(result.attached);
  assert.equal(result.degree, graphData.edges.filter(edge => edge.source === start.slug || edge.target === start.slug).length);
  assert.equal(result.count, result.degree + 1, 'Only the dragged point and its incident lines move');
  const search = page.locator('#graph-query');
  await search.fill('距離');
  await page.waitForFunction(total => {
    const count = document.querySelectorAll('#paper-graph .graph-point').length;
    return count > 0 && count < total;
  }, graphData.nodes.length);
  await search.fill('');
  await page.waitForFunction(total => document.querySelectorAll('#paper-graph .graph-point').length === total,
    graphData.nodes.length);
  assert(await svg.evaluate(element => {
    const {nodes, lines, items, node, position} = window.graphCheck;
    delete window.graphCheck;
    const same = (before, after) => before.length === after.length && before.every((el, i) => el === after[i]);
    return same(nodes, element.querySelectorAll('.graph-point')) && same(lines, element.querySelectorAll('line')) &&
      same(items, document.querySelectorAll('#graph-paper-list li')) && node.getAttribute('transform') === position;
  }), 'Clearing search must reuse points, lines and list entries, including the manual position');
  report.checks.push('Graph drag only updates incident edges and search preserves element identity and positions');

  const zoom = await svg.evaluate(async element => {
    const bounds = element.getBoundingClientRect();
    const target = new DOMPoint(Math.round(bounds.x + bounds.width * 0.4), Math.round(bounds.y + bounds.height * 0.6));
    const anchor = target.matrixTransform(element.getScreenCTM().inverse());
    const dot = element.querySelector('.graph-point-dot');
    const diameter = dot.getBoundingClientRect().width;
    const width = element.viewBox.baseVal.width;
    let paints = 0;
    const observer = new MutationObserver(batch => paints += batch.length);
    observer.observe(element, {attributeFilter: ['viewBox']});
    for (let i = 0; i < 8; i++) {
      element.dispatchEvent(new WheelEvent('wheel', {deltaY: -20, clientX: target.x, clientY: target.y, cancelable: true}));
    }
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    observer.disconnect();
    const after = anchor.matrixTransform(element.getScreenCTM());
    return {paints, drift: Math.hypot(target.x - after.x, target.y - after.y),
      ratio: element.viewBox.baseVal.width / width, growth: dot.getBoundingClientRect().width - diameter};
  });
  assert.equal(zoom.paints, 1);
  assert(Math.abs(zoom.ratio - Math.exp(-8 * 20 * 0.003)) < 0.00001);
  assert(zoom.drift < 0.1 && Math.abs(zoom.growth) < 0.1);
  report.checks.push('Wheel bursts preserve the pointer anchor and dot size in one frame');

  // Reduced motion makes the final positions deterministic. A newly selected
  // citation graph must never be overwritten by a prior pending arrangement.
  const changeSpacing = value => page.locator('#graph-spacing').evaluate((slider, next) => {
    slider.value = next;
    slider.dispatchEvent(new Event('change'));
    return document.getElementById('paper-graph').hasAttribute('aria-busy');
  }, value);
  const before = await points.first().getAttribute('transform');
  const worker = page.waitForEvent('worker');
  assert(await changeSpacing('125'));
  assert(new URL((await worker).url()).pathname.endsWith('/graph-worker.js'));
  await page.waitForFunction(() => !document.querySelector('#paper-graph').hasAttribute('aria-busy'));
  assert.notEqual(await points.first().getAttribute('transform'), before);
  await page.evaluate(() => {
    const slider = document.querySelector('#graph-spacing');
    slider.value = '130';
    slider.dispatchEvent(new Event('change'));
    document.querySelector('#graph-reset').click();
    document.querySelector('#graph-citations').click();
  });
  const linked = new Set(graphData.citations.flatMap(edge => [edge.source, edge.target]));
  assert.equal(await points.count(), linked.size);
  assert.equal(await svg.locator('line[marker-end]').count(), graphData.citations.length);
  assert.equal(await svg.getAttribute('aria-busy'), null);
  await search.fill('多項式に関する一致の定理');
  await page.waitForFunction(() => document.querySelectorAll('.graph-connection.citation').length === 3);
  assert.equal(await points.count(), 4);
  assert.equal(await svg.locator('marker').count(), 1);
  report.checks.push('Custom layout runs in a worker, interruption and filtered citation arrows stay consistent');
};
