const {GitHub, Manifest, registerVersioningStrategy} = require('release-please');
const {DefaultVersioningStrategy} = require('release-please/build/src/versioning-strategies/default');

class PerfMinor extends DefaultVersioningStrategy {
  determineReleaseType(version, commits) {
    // Only version selection should see feat; keep perf in the changelog.
    return super.determineReleaseType(version, commits.map(commit =>
      commit.type.toLowerCase() === 'perf' ? {...commit, type: 'feat'} : commit
    ));
  }
}
registerVersioningStrategy('perf-minor', options => new PerfMinor(options));

async function buildManifest(github) {
  const manifest = await Manifest.fromManifest(github, github.repository.defaultBranch);
  manifest.repositoryConfig['.'].versioning = 'perf-minor';
  return manifest;
}

async function main() {
  const [owner, repo] = process.env.GITHUB_REPOSITORY.split('/');
  const github = await GitHub.create({owner, repo, token: process.env.GITHUB_TOKEN});
  const manifest = await buildManifest(github);
  await manifest.createPullRequests();
}

if (require.main === module) {
  main().catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

module.exports = {buildManifest};
