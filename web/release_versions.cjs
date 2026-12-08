// GitHub's latest stable release plus the most recently published prerelease.
function selectVersions(releases, stable) {
  const solverReleases = releases.filter(release =>
    !release.draft && release.published_at && !release.tag_name.startsWith("puzzle-banks-")
  ).sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at));
  if (stable?.tag_name.startsWith("puzzle-banks-")) {
    stable = solverReleases.find(release => !release.prerelease);
  }
  const prerelease = solverReleases.find(release => release.prerelease);
  const versions = [];
  if (stable) versions.push(version(stable, "release"));
  if (prerelease && (!stable ||
      Date.parse(prerelease.published_at) > Date.parse(stable.published_at))) {
    versions.push(version(prerelease, "prerelease"));
  }
  if (!versions.length) throw new Error("No published release or prerelease is available");
  return { default: versions[0].id, versions };
}

function version(release, id) {
  return {
    id, tag: release.tag_name, prerelease: release.prerelease,
    published_at: release.published_at, path: `${id}/solver.js`,
  };
}

module.exports = { selectVersions };
