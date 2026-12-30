const assert = require('node:assert/strict');
const {test} = require('node:test');
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {buildManifest} = require('./release-pr.cjs');

// Exercise release-please's commit parser, Python strategy and changelog without GitHub writes.
async function preview(...messages) {
  const read = path => readFileSync(resolve(__dirname, '../..', path), 'utf8');
  const github = {
    repository: {owner: 'timonwong', repo: 'cyksuid', defaultBranch: 'master'},
    getFileJson: path => path === '.release-please-manifest.json' ? {'.': '2.1.1'} : JSON.parse(read(path)),
    getFileContentsOnBranch: path => ({parsedContent: read(path)}),
    findFilesByFilenameAndRef: () => [],
    async *releaseIterator() {
      yield {tagName: 'v2.1.1', sha: 'base'};
    },
    async *mergeCommitIterator() {
      for (const [i, message] of messages.entries()) {
        yield {sha: String(i + 1).repeat(40), message, files: ['cyksuid/_ksuid.pyx']};
      }
      yield {sha: 'base'};
    },
  };
  const manifest = await buildManifest(github);
  const [pr] = await manifest.buildPullRequests();
  return pr;
}

test('release PR updates the root package version in uv.lock', async () => {
  const pr = await preview('fix: padding');
  const update = pr.updates.find(update => update.path === 'uv.lock');
  assert.ok(update, 'expected a uv.lock update');
  const locked = update.updater.updateContent(
    readFileSync(resolve(__dirname, '../..', 'uv.lock'), 'utf8')
  );
  assert.match(locked, /name = "cyksuid"\nversion = "2\.1\.2"/);
});

test('perf bumps minor without moving the entry into Features', async () => {
  const pr = await preview('perf: accelerate Base62 conversion');
  assert.equal(pr.version.toString(), '2.2.0');
  assert.match(pr.body.toString(), /### Performance Improvements/);
  assert.doesNotMatch(pr.body.toString(), /### Features/);
});

for (const [expected, ...messages] of [
  ['2.2.0', 'fix: padding', 'perf(codec): speed up parsing'],
  ['2.1.2', 'fix: padding'],
  ['2.2.0', 'feat: new generator'],
  ['3.0.0', 'perf!: replace wire format'],
  ['3.0.0', 'perf: faster parsing', 'feat!: remove v1'],
  ['2.1.5', 'perf: faster parsing', 'chore: release\n\nRelease-As: 2.1.5'],
]) {
  test(`${messages.join(', ')} → ${expected}`, async () => {
    assert.equal((await preview(...messages)).version.toString(), expected);
  });
}
