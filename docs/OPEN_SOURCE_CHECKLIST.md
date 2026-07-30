# Open-source release checklist

Use this checklist before making the repository or a release artifact public.

## Source and licensing

- [ ] `LICENSE`, `NOTICE`, `README.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`,
      `CONTRIBUTING.md`, and `GOVERNANCE.md` are present and current.
- [ ] Every dependency is represented by a committed manifest and lockfile.
- [ ] New copied code, data, fonts, icons, or images have compatible licenses and
      attribution.
- [ ] The public name and trademarks have completed the review described in
      [NAMING.md](NAMING.md).

## Secrets and privacy

- [ ] Run `.\scripts\check-release.ps1`.
- [ ] Review `git status --short --ignored` before staging.
- [ ] Confirm `.env`, virtual environments, private keys, credentials, databases,
      logs, dependency trees, build directories, and release binaries are ignored.
- [ ] Search the full Git history, not only the working tree, with the hosting
      provider's secret-scanning tools.
- [ ] Enable GitHub secret scanning and push protection.
- [ ] Revoke and rotate any credential that was ever committed; deleting the current
      file is not sufficient.
- [ ] Sanitize logs and screenshots so they do not expose user names, home directories,
      checkout paths, repository contents, tokens, or connection strings.

## Security and operations

- [ ] Keep published ports bound to loopback in local-development configurations.
- [ ] Replace all example passwords for any shared or non-local deployment.
- [ ] Confirm `PROOFLAYER_LOCAL_ONLY=true`; multi-user authentication is not implemented.
- [ ] Restrict `PROOFLAYER_ALLOWED_REPOSITORY_ROOTS` to the smallest required directories.
- [ ] Run CodeQL, dependency review, unit tests, integration tests, linters, type checks,
      container builds, and launcher tests.
- [ ] Review container images and GitHub Actions for pinned, supported versions.
- [ ] Generate a software bill of materials and provenance attestations for public
      release artifacts.

## Release artifacts

- [ ] Build `ProofLayer.exe` from a clean checkout with
      `.\scripts\build-launcher.ps1`.
- [ ] Record and publish the SHA-256 digest.
- [ ] Malware-scan and, when a project signing certificate exists, Authenticode-sign the
      Windows executable.
- [ ] Do not commit `dist\ProofLayer.exe`; attach it to a versioned release.
- [ ] Verify the launcher from a path different from the build checkout.
- [ ] Test `doctor`, `status`, `frontend`, `backend`, `all`, and `stop`.
- [ ] Verify occupied PostgreSQL and Redis ports are handled without exposing services
      beyond `127.0.0.1`.
- [ ] Follow [RELEASING.md](RELEASING.md) and verify the downloaded candidate attestation.

## Communication

- [ ] Update `CHANGELOG.md` and the implementation ledger.
- [ ] Publish known limitations and migration notes.
- [ ] Confirm the private vulnerability-reporting path works.
- [ ] Avoid claiming production readiness, multi-tenant isolation, or implemented
      roadmap features that are not present in the source.
