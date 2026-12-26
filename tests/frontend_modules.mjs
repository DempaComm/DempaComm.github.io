import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const base = pathToFileURL(process.argv[2] + '/');
const load = path => import(new URL(path, base));
// Importing every leaf also checks named exports and relative public module paths.
for (const path of ['graph/graph-dom.js', 'graph/graph-inspector.js', 'graph/graph-view.js',
  'search-engine.js', 'search-results.js', 'material-search.js', 'phrase-search.js']) await load(path);
const {searchKey, bodyQueries, queryTerms, statementNumber, literalKey} = await load('search-terms.js');
assert.equal(literalKey(' Ｕｒｙｓｏｈｎ  ４．２ '), 'urysohn 4.2');
const [literal] = queryTerms('距離 空間', true);
assert(literal.test('距離 空間'));
assert(!literal.test('距離と空間'));
assert(!queryTerms('Urysohn', true)[0].test('ウリゾーン'));
const matches = (query, text) => queryTerms(query).every(term => term.test(searchKey(text)));
for (const query of ['４ページ', '4 頁', 'p. 4']) {
  assert(matches(query, '原本4頁'));
  assert(!matches(query, '原本44頁・104頁'));
}
for (const query of ['定理4.2', '定理 ４．２', 'Theorem 4.2']) {
  assert(matches(query, 'Theorem 4.2 (領域不変性定理).'));
  assert(matches(query, '定理 4.2'));
  assert(!matches(query, '定理 4.20'));
  assert(!matches(query, '定理 4.2.1'));
  assert(statementNumber(query).test('Theorem 4.2 (領域不変性定理)'));
  assert(!statementNumber(query).test('定理 42、定理 4.20、定理 4.2.1'));
}
const {statementEntry, statementRank} = await load('statement-search.js');
const formula = statementEntry({title: '定理 1', paper_title: '逆関数定理', text: 'A=\\emptyset', symbols: ['A=∅']});
assert.equal(statementRank(formula, queryTerms('∅')), 1);
assert.equal(statementRank(formula, queryTerms('\\emptyset')), 1);
assert.equal(statementRank(formula, queryTerms('定理1')), 2);
assert.equal(statementRank(formula, queryTerms('逆関数定理')), 0);
assert.equal(statementRank(formula, queryTerms('ℝ')), -1);
assert.notEqual(literalKey('ℝ'), literalKey('R'));
assert(!queryTerms('\\in')[0].test('\\infty'));
const entry = statementEntry({title: '例 7.2', paper_title: 'Urysohn', text: '仮定。後半で等長埋め込みを扱う。'});
assert(matches('ウリゾーン 等長埋め込み', entry.search));
assert.equal(searchKey('Ｕｒｙｓｏｈｎの補題'), searchKey('ウリゾーンの補題'));
assert.equal(searchKey('ティーチェの拡張定理'), searchKey('Tietzeの拡張定理'));
assert.equal(searchKey('ティーツェ'), searchKey('Tietze'));
assert.equal(searchKey('Arzelà'), searchKey('アルツェラ'));
assert.equal(searchKey('milestone'), 'milestone');
assert.notEqual(searchKey('ホレル'), searchKey('ボレル'));
assert(bodyQueries('Urysohnの補題').includes('ウリゾーンの補題'));
assert.deepEqual(bodyQueries('下半連続'), ['下半連続']);
const {defaults, readOptions, optionsUrl} = await load('graph/graph-state.js');
const data = {tags: [{name: '位相'}], years: [2026]};
const nodes = new Map([['paper', {}]]), groups = new Map([['topology', {}]]);
const read = value => readOptions(value, data, nodes, groups);
assert.deepEqual(read(''), defaults);
assert.deepEqual(read('?citations=1'), {...defaults, citations: true});
assert.deepEqual(read('?paper=missing&group=missing&tag=missing&year=1900&content=missing'), defaults);
const filters = {...defaults, q: '距離 空間', tag: '位相', paper: 'paper', group: 'topology', year: '2026',
  content: 'html', tags: false, paths: false, depth: 2, labels: 'all', spacing: 160};
const url = optionsUrl(filters, 'https://example.test/graph/?q=old&extra=keep#position');
assert.deepEqual(read(url.search), filters);
assert.equal(url.hash, '#position');
assert.equal(url.searchParams.get('extra'), 'keep');
assert.equal(optionsUrl(defaults, url).search, '?extra=keep');
assert.equal(read('?spacing=-10').spacing, 70);
assert.equal(read('?spacing=999').spacing, 160);
assert.equal(read('?spacing=not-a-number').spacing, 100);
assert.equal(read('?depth=3&labels=unknown').depth, 1);
assert.equal(read('?depth=3&labels=unknown').labels, 'auto');
assert.equal(defaults.tags, true, 'parsing does not mutate defaults');
console.log('Public module imports and graph URL contracts passed.');
