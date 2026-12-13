import { strict as assert } from 'node:assert';
import { readFile } from 'node:fs/promises';
import { isAbsolute } from 'node:path';
import { pathToFileURL } from 'node:url';

// A disposable in-memory database, not an operator connection. No URL/DSN accepted.
const modulePath = process.argv[2];
if (!modulePath || !isAbsolute(modulePath)) {
  throw new Error('Provide the absolute path to the installed PGlite entry point');
}
const { PGlite } = await import(pathToFileURL(modulePath));
const fixture = await readFile(new URL('./fixtures/first-week-milestones-synthetic.sql', import.meta.url), 'utf8');
const report = await readFile(new URL('./first-week-learning-milestones.sql', import.meta.url), 'utf8');
const db = new PGlite();
const fields = ['week_started', 'observed_accounts', 'completed_on_d0', 'completion_d0_pct',
  'returned_on_d1', 'return_d1_pct', 'returned_on_d7', 'return_d7_pct'];
try {
  await db.exec("SET TIME ZONE 'America/New_York'");
  await db.exec(fixture);
  const runs = await db.exec(report, { parsers: { 1082: value => value } });
  const resultSets = runs.filter(result => result.rows.length > 0);
  assert.equal(resultSets.length, 1, 'no row-level result sets');
  const [results] = resultSets;
  assert.deepEqual(results.fields.map(field => field.name), fields);
  const groups = results.rows.map(row => Object.values(row).slice(1).map(value => value === null ? null : Number(value)));
  assert.deepEqual(groups, [
    [40, 25, 62.5, null, null, 12, 48],
    [20, null, null, null, null, null, null],
    [40, 25, 62.5, 15, 60, 12, 48],
  ], 'deduplicates across sources, excludes immature/small cohorts and non-learning records');
  await db.exec("SET TIME ZONE 'UTC'");
  assert.deepEqual((await db.exec(report, { parsers: { 1082: value => value } })).find(result => result.rows.length > 0).rows, results.rows,
    'calculations do not depend on session time zone');
  console.log('PASS: aggregate-only Warsaw cohort report, suppression, deduplication and maturity.');
} finally {
  await db.close();
}
