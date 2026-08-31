# SOP-GDC-001 Stage 6 combined qualification record

Status: PASS — Mac and WSL parity qualified locally for candidate v0.8.0

The Mac accepted scientific readback and the WSL qualification record both
refer to the same candidate archive SHA-256
`a0dfa2eef03408748b96bb9b51e52fafa933214fb4366f5338be97187a834491`. WSL
used the corrected S6-TESTPORT-02 test-only source line; no product
implementation or candidate archive bytes changed.

## Combined identity

- Mac source checkpoint: `8ae706413cd1ac2e6ae7f35061d4e9c7c2d4a52f`, tree
  `4ce3987bc535b08eba069e3f72491c061d1df5fd`.
- WSL source handoff checkpoint: `b11f8eee683bf8afb42e84232acb42a129c32c29`,
  tree `f97ca15802fb0d5d46fa876dccf6be2f274a6714`, parent `8ae706413...`.
- WSL test-only correction is confined to `tests/test_stage6_platform.py`;
  source tests are `61/61 PASS`.
- Mac native profile is macOS arm64; WSL profile is WSL2 x86_64 with
  `/usr/bin/python3.14` Python 3.14.4. Both retain the hard Python >=3.11
  contract and use their platform-specific frozen launcher rules.

## Candidate and scientific parity

Both platforms pass 29-member safe archive validation, manifest v2/internal
checksums, platform dispatch, lifecycle, Doctor, public GDC metadata preflight
and TCGA_LAML production-like qualification. The common GDC anchors are
release 46.0, 200 cases, 697 observed samples, 151 selected files and
639,823,772 source bytes.

Both scientific readbacks match exactly for selected file/sample identity,
sample.submitter_id column authority and ordering, complete header, GENCODE
v36 axis, counts-only payload and the canonical raw matrix. The common result
is 60,660 unique gene rows x 151 sample columns and canonical raw SHA-256
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`.

Formal v0.1.0 installation and formal TCGA_LAML remain unchanged and match
their protected identities, including historical raw anchor
`05b3afac273fae2a4ffe157276460adb314cc3ac421977977c6975ff2a4945cd`. That
anchor is not the v0.8.0 expected output hash.

## Management and governance

WSL repeated invocation returned `COMPLETE_REFUSE` exit 3 without network or
mutation, and Maintain returned `NO_REVISION_NEEDED`. PARTIAL/resume/supersede,
no-clobber, artifact inventory and protection cases pass in the source and
isolated lifecycle evidence. The local remote check is an `EXPECTED METADATA
GAP` because WSL DNS could not resolve the remote host; no fetch occurred.

No pull, merge, rebase, push, tag, release, deployment, origin modification,
Formal execution/modification, real-HOME installation, archive rebuild or
builder invocation occurred.

## Final status

`STAGE 6 LOCAL QUALIFICATION PASS`

`REMOTE CHECKPOINT PENDING`
