# Release process

ProofLayer has not reached its first public version. Do not create a branded release until
the naming review in [NAMING.md](NAMING.md) is complete.

## Prepare

1. Start from a clean, reviewed commit.
2. Update versions and `CHANGELOG.md`.
3. Run the full CI matrix and `.\scripts\check-release.ps1`.
4. Run the PostgreSQL RLS integration test and a complete index/search/capsule smoke test.
5. Review dependencies, licenses, generated SBOM, and known limitations.

## Build a candidate

Run the manual **Release candidate** GitHub Actions workflow. It:

- formats, lints, tests, and builds the native Windows launcher;
- creates `SHA256SUMS.txt`;
- generates an SPDX JSON software bill of materials;
- creates GitHub/Sigstore provenance and SBOM attestations; and
- uploads the unsigned candidate as a workflow artifact.

Verify a downloaded candidate:

```bash
sha256sum -c SHA256SUMS.txt
gh attestation verify ProofLayer.exe --repo kam6l/repotruth
```

The candidate is not Authenticode-signed. Windows may show an unknown-publisher warning.
Do not imply code signing until a project-controlled certificate and protected signing
process exist.

## Publish

After candidate review:

1. create a signed semantic-version tag;
2. attach the executable, checksum, SBOM, and release notes;
3. publish the exact known limitations and upgrade notes;
4. verify the downloaded artifact and attestation again; and
5. keep the source commit and build workflow immutable.

Release publication is intentionally not automatic: the maintainer must review the
binary, SBOM, naming status, and notes before making an artifact public.
