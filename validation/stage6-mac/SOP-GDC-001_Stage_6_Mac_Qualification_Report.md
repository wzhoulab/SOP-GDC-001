# SOP-GDC-001 Stage 6 Mac qualification record

Status: PASS — corrected v0.8.0 Mac scientific qualification

This record covers the local native macOS arm64 candidate qualification only.
It is not a Formal release and does not close Stage 6. WSL parity remains
pending.

## Runtime and repository

- Repository base: exact `dev/v0.7.0` commit `79eaad283f6fb8b3108119f4c54a1b2e27ad8404`.
- Qualification host: macOS 15.7.7 build 24G720, Darwin 24.6.0, MacBookAir10,1,
  Apple M1, native arm64, Rosetta observation `0`.
- Default PATH `/usr/bin/python3` 3.9.6 correctly failed before network or
  file side effects (S6-RUNTIME-01 negative case).
- Qualification PATH resolved a native Darwin arm64 Python 3.12.4 and the
  candidate ran normally. Source, manifest and installed content contain no
  fixed qualification-interpreter path.

## Candidate and DTT

- Candidate archive: `SOP-GDC-001-v0.8.0.tar.gz`.
- Candidate archive SHA-256: `a0dfa2eef03408748b96bb9b51e52fafa933214fb4366f5338be97187a834491`.
- A byte-identical reproducibility build produced the same SHA-256.
- Manifest format: 2; one unique ASCII top-level directory; 29 members;
  internal SHA256SUMS and safe extraction passed.
- Mac DTT: regular executable Mach-O arm64, SHA-256
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`, direct
  and `arch -arm64` version output `2.3`, LC_BUILD_VERSION macOS minos 11.0,
  SDK 11.3. Embedded ad-hoc signature verifies; TeamIdentifier is not set.
- `spctl --assess` returned `internal error in Code Signing subsystem`; this
  is recorded as an inconclusive observation, with no bypass or signing change.
- Linux DTT was hashed and retained as a foreign payload but never executed.

## Qualification evidence

- Static/source, Bash 3.2 syntax, unit and regression suite: PASS (61 tests).
- Lifecycle isolation matrix: PASS for clean install, repeated-install
  no-clobber, exact v0.7 and v0.1 fixture upgrades, rollback, failure
  injection, symlink/type/mode protections, interrupted staging and user/
  legacy-data preservation.
- Final candidate Doctor: PASS; selected Mac DTT and foreign-DTT hash were
  reported, with foreign payload not executed.
- Live metadata preflight for TCGA_LAML: PASS for public metadata-only gate;
  GDC release 46.0, 200 cases, 697 samples, 151 selected files,
  639823772 estimated bytes, stable status.
- Production-like qualification run completed in isolated HOME with 151
  selected files and a 60660-row canonical matrix. The TSV has five gene
  fields plus 151 sample columns. Corrected S6-SCI-01 scientific readback is
  PASS: sample/file identity, 151 unique sample columns, GENCODE v36 axis,
  integer counts, canonical/display axes, SUCCESS, manifests and artifact
  inventory all agree.

## Scientific identity boundary

Formal v0.1.0 raw-matrix SHA-256 is a protected historical reference only:
`05b3afac273fae2a4ffe157276460adb314cc3ac421977977c6975ff2a4945cd`.
It is not the v0.8.0 expected output hash because the formal file has three
gene fields and case columns, while v0.8.0 has five gene fields and sample
columns.

Observed v0.8.0 Mac canonical raw-matrix SHA-256:
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`.
This value is eligible for cross-platform acceptance only after WSL produces
byte-identical output from the same archive.

The retained live selected-file UUID set matches the retained metadata
preflight selection; no external selected-file identity mismatch was found.
No scientific rule, header, gene fields, sample identity or output schema was
changed.

## Resume, Maintain and revalidation

- Repeated invocation against the COMPLETE result returned
  `COMPLETE_REFUSE` (exit 3) with no network or mutation.
- Maintain returned `NO_REVISION_NEEDED` in the isolated qualification HOME.
- Doctor returned PASS and reported the selected Mac DTT plus the hashed,
  unexecuted foreign Linux payload.
- Existing PARTIAL/resume/supersede/no-clobber lifecycle evidence remains
  PASS; artifact inventory was revalidated with all 16 listed entries exact.

No push, merge, tag, release, deployment or checkpoint commit was performed.
No formal v0.1.0 installation, formal TCGA_LAML result, real HOME program
files, PATH/profile/conda settings, Gatekeeper state, signatures or system
settings were changed. Qualification data remain confined to the isolated
qualification directory.
