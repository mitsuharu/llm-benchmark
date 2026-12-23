"""Exercise the same comparison helpers used by Pages, without a browser."""
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node.js is required for Pages tests")
class ComparisonTests(unittest.TestCase):
    def test_comparison(self):
        script = Path(__file__).resolve().parents[1] / "site" / "comparison.js"
        checks = """
const assert = require('node:assert/strict');
const runs = ['a','b','c','d','e'].map(id => ({id, version:'2'}));
runs.push({id:'legacy', version:'1'});
const link = {};
const run3d = (id, tested) => ({id, version:'0.2.0', sections:[{id:'agent', comparison:true, tested}]});
linkModels3d(link, [run3d('low',1), run3d('retry',0), run3d('default',1)]);
const shared = new URL(link.href, 'https://example.org/').searchParams;
assert.deepEqual(shared.getAll('id'), ['low','default']);
const back = runComparisonHref(shared.get('version'), shared.getAll('id'));
assert.equal(back, 'compare-runs.html?version=0.2.0&id=low&id=default');
for (const n of [0,1,5]) assert.equal(runComparisonHref('2', runs.slice(0,n).map(r=>r.id)), null);
assert.equal(runComparisonHref('2', ['d','c','a','b']), 'compare-runs.html?version=2&id=d&id=c&id=a&id=b');
assert.equal(shared.get('only'), '1');
assert.equal(shared.get('sort'), 'selected');
assert.ok(link.textContent.includes('2/3'));
linkModels3d(link, [run3d('retry',0)]);
assert.equal(link.href, 'compare.html');
linkModels3d(link, [{sections:[]}]);
assert.equal(link.hidden, true);
const params = comparisonParams('2', ['legacy','missing','c','a','c','d','b','e']);
assert.deepEqual(selectedRuns(runs, '2', params).map(r=>r.id), ['c','a','d','b']);
const item = (id, score, max=5) => ({case_id:id, score, max_score:max});
const details = [
  {cases:[item('swift-01', 0),item('ja-01', null),item('creative-01', 90, 100)],sections:[]},
  {cases:[item('ja-01', 2),item('swift-01', 4),item('extra', 5)],
   sections:[{summary:{id:'lean'},cases:[item('lean-01', 1)]}]},
];
const rows = comparisonRows(details, 'core');
assert.equal(rows.length, 3);
assert.deepEqual(comparisonTotals(rows, 2), {count:1,max:5,scores:[0,4]});
assert.deepEqual(rows.filter(r=>r.different).map(r=>r.id), ['swift-01']);
assert.equal(comparisonRows(details, 'html').length, 1);
assert.deepEqual(comparisonTotals(comparisonRows(details, 'lean'),2),
  {count:0,max:0,scores:[0,0]});
details[0].cases[0].max_score = 6;
assert.equal(comparisonTotals(comparisonRows(details,'core'),2).count, 0);
details[0].cases[0] = item('swift-01', 4.000001);
assert.equal(comparisonRows(details,'core').some(r=>r.different), false);
"""
        subprocess.run(["node"], input=script.read_text("utf8") + checks,
                       encoding="utf8", check=True)
