# Contributor documentation

This guide is for people changing or maintaining sonicprobe. For installation, configuration and everyday use, start with the [user documentation](https://github.com/decryptus/sonicprobe/blob/master/README.md).

## Tests and release

```sh
python -m pip install -e . mock
python .github/scripts/check-test-collection.py --runner unittest tests
python -m unittest discover -s tests -v
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
```

CI tests core workers, helpers, SQL and local server behavior on the configured
interpreter matrix. PyPI publishing is gated by these tests and artifact validation.
Update `VERSION`, `RELEASE` and `setup.yml` together. Merging to master creates a
new `vX.Y.Z` or `vX.Y.ZrcN` tag and publishes via Trusted Publishing (`decryptus/sonicprobe`,
workflow `pypi.yml`, environment `pypi`). Existing tags are never overwritten. A GitHub release with versioned notes and
distributions is created after successful PyPI publication.
Use a positive candidate number without leading zeroes. Candidates are
published as prereleases and never marked latest. Keep release authorization
separate from development approval. Record both package SHA-256 digests and
the Python payload fingerprint from the successful build. Before promotion,
compare the stable build against the candidate with identical runtime code,
dependencies and build inputs apart from release identity. Keep the same
tests and use the tested artifacts from each run without rebuilding.

License: GPL-3.0-or-later; original module copyrights remain in the source.

See the [September 2026 code and architecture review](https://github.com/decryptus/sonicprobe/blob/master/docs/REVIEW.md) (French).

See the [XYS schema guide](https://github.com/decryptus/sonicprobe/blob/master/docs/xys.md) for configuration validation, extensions,
modifier semantics and compatibility notes for the proposed validator cleanup.

## Documentation rules

Keep user instructions and contributor material separate. The repository [engineering requirements](https://github.com/decryptus/sonicprobe/blob/master/AGENTS.md) define the review and validation rules. Preserve user-facing compatibility, security and recovery guidance when moving internal explanations.

## Propagate shared-library releases

A stable release of Sonicprobe, DWho or HTTPdis includes a consumer follow-up.
After confirming the package and matching immutable tag, discover the current
dependent repositories and inspect existing update PRs. Raise maintained minimum
requirements or exact pins to the adopted release, even when an older `>=` bound
already permits it. Preserve extras, environment markers and supported Python
versions. An incompatible upper bound or interpreter requirement needs a reviewed
compatibility decision, not a forced resolver override.

Update coupled source SHAs, locks and verified archive hashes, expected installed
environments, examples and user documentation in the same PR. Keep historical
release records and explicitly tested legacy/rollback fixtures unchanged. Update
a separately qualified component set together instead of replacing one pin in it.
Run collection guards, installed-package and relevant consumer/integration checks;
review and merge the final tested head under the repository merge policy.

A daily external follow-up checks published stable releases and resumes incomplete
consumer updates. It must reuse existing PRs, avoid concurrent work and report only
changes or actionable blockers. It is not a GitHub release webhook or a guarantee
of immediate propagation. Repository delivery must still record affected consumers
and any remaining publication work. Shared-library cycles must not generate an
endless series of releases: batch dependency updates and retain the existing
release/deployment authorization and qualification gates. Never rewrite a release.

## SQLite timeout compatibility

The 0.3.67 driver fix belongs in Sonicprobe, which owns SQLite connection
creation; HTTPdis and Atraxis must not patch the driver locally. The installed
package matrix exercises Python 3.15 with HTTPdis 0.8.2, while
preserving legacy interpreters. Existing real SQLite timeout assertions and
driver-call checks cover units and the keyword-only argument contract.

Publishing this prepared version is a separate authorized operation: merging
the version change triggers registry publication. Consumer adoption follows
only after the fixed stable package and matching tag are available.

## Catalog compatibility

The shared validator in `sonicprobe.libs.i18n` has no storage or application
dependency. Keep locale selection, file loading and output escaping in the
consumer. Test complete raw dictionaries separately from partial overrides.
