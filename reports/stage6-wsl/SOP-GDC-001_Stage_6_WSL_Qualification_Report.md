# SOP-GDC-001 Stage 6 WSL parity qualification record

Status: PASS — WSL parity qualified locally for the corrected v0.8.0 candidate

This record covers WSL2 x86_64 qualification of the exact Mac-handoff source
line and unchanged product candidate. It is a local qualification record; it
does not designate a Formal product, release, deployment, or remote close.

## Source and test-port correction

- New source checkpoint: `b11f8eee683bf8afb42e84232acb42a129c32c29`, tree
  `f97ca15802fb0d5d46fa876dccf6be2f274a6714`, parent
  `8ae706413cd1ac2e6ae7f35061d4e9c7c2d4a52f`.
- The authorized S6-TESTPORT-02 change is confined to
  `tests/test_stage6_platform.py`. Darwin keeps the PATH-first incompatible
  Python negative contract; WSL2 puts the same fake Python first but requires
  the fixed `/usr/bin/python3`, proves the fake was not executed, and expects
  the next controlled `LIFECYCLE_ERROR: cannot read JSON metadata` gate.
- Test-only commits retained from the imported source line:
  `90378c89d70418abbcc5d97b16f2872cf64dc39d` (parent `b11f8eee...`, tree
  `e02e511158f44f59880d36bb97aba19c8a960d36`) and
  `8cd870457143f11aba822b211af46a98001c54d3` (parent `90378c89...`, tree
  `66a3dc31e10f483abb9770381580bc6bef9e9b27`). The second commit only makes
  the source-tree fixture use the required candidate-root name.
- Relative to `b11f8eee...`, the only changed tracked path is the test file;
  its intersection with the candidate product-member source allowlist is
  empty. Product implementation, builder, scientific code, and archive bytes
  were not changed.
- Source tests: failing test alone PASS; six platform tests PASS; complete
  suite `61/61 PASS` (`Ran 61 tests ... OK`); `git diff --check` PASS.

## WSL runtime and candidate

- WSL2 kernel: `6.18.33.2-microsoft-standard-WSL2`; architecture `x86_64`;
  system Bash `5.3.9`.
- Required interpreter: `/usr/bin/python3` resolves to
  `/usr/bin/python3.14`, actual version `3.14.4`. Python `>=3.11` remains a
  hard product requirement; no Python compatibility downgrade or probe was
  added, and no system Python/PATH/profile was modified.
- Candidate archive: `SOP-GDC-001-v0.8.0.tar.gz`, size `33,172,971` bytes,
  SHA-256
  `a0dfa2eef03408748b96bb9b51e52fafa933214fb4366f5338be97187a834491`.
- Archive validation PASS: 29 members; one ASCII top-level directory; no
  unsafe, duplicate, case-fold-colliding, symlink, hardlink, device, FIFO or
  socket member; manifest format 2; 19 manifest files; safe extraction and
  internal `SHA256SUMS` PASS. No builder was called.
- Dispatcher selected `wsl2-x86_64`. The selected ELF x86_64 DTT is SHA-256
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96` and
  reports version `2.3`. The foreign Mach-O arm64 DTT is SHA-256
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`;
  it was hashed/file-typed only and not executed.

## Lifecycle and Doctor

All lifecycle actions used fresh qualification HOME/output roots outside the
repository and did not touch the real HOME or Formal installation. PASS cases
include clean install, repeated-install no-clobber, status, exact Git-anchored
v0.7 upgrade and retention, rollback, corrupted rollback-target refusal,
formal v0.1.0 inventory upgrade, uninstall, repeated uninstall, unknown/user
data preservation, failure-injection protections, interrupted staging,
activation failure, symlink/type/mode/owner protections, and single-active
release behavior.

Bundle and installed Doctor both PASS. Installed Doctor reported WSL2 x86_64,
`/usr/bin/python3.14 / 3.14.4`, manifest format 2, selected Linux DTT 2.3,
the exact foreign Mac DTT hash with `NOT_EXECUTED_FOREIGN_PAYLOAD`, license /
provenance presence, and a healthy lifecycle state.

## Metadata and scientific parity

The first restricted metadata attempt recorded an environment-only DNS
observation; the authorized public retry completed successfully. Public GDC
metadata preflight PASS: release `46.0`, 200 cases, 697 observed samples, 151
selected files, and 639,823,772 estimated source bytes (<5 GiB). The isolated
production-like `TCGA_LAML` run published `COMPLETE` using the release-owned
WSL DTT.

The WSL scientific readback exactly matches the Mac readback for the selected
file UUID ordered/set hashes, sample UUID ordered/set hashes,
`sample.submitter_id` ordered/set hashes, complete header, gene axis,
counts-only payload, source manifest and canonical raw matrix. The result has
60,660 unique gene rows and 151 unique sample columns; sample.submitter_id is
the column authority; C-locale/bytewise ordering is preserved; raw counts are
non-negative decimal integers with no NA; and canonical/display axes agree.
The canonical raw SHA-256 is
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`.

The formal v0.1.0 raw SHA-256
`05b3afac273fae2a4ffe157276460adb314cc3ac421977977c6975ff2a4945cd` is
retained only as the historical protection anchor, not as the v0.8.0 expected
hash.

## Maintain and preservation

Repeated invocation against the WSL `COMPLETE` result returned
`COMPLETE_REFUSE`, exit 3, with no network or mutation. Maintain returned
`NO_REVISION_NEEDED`. Source management tests and the isolated lifecycle
matrix revalidated PARTIAL/resume/supersede/no-clobber behavior and artifact
inventory handling.

## Formal and repository preservation

Formal v0.1.0 tag object `3fd77f2c8c3c703423dfa38501f1f92430c747dc`, peeled
commit `a0858da81ac42178026fce2f8b1df36cea8fe223`, protected installation,
formal `TCGA_LAML` SUCCESS, 15/15 inventory entries, 16/16 validation checks,
and the `60,660 x 151` historical matrix remain MATCH. The local
`dev/v0.7.0` ref remains at `79eaad283f6fb8b3108119f4c54a1b2e27ad8404` with
its original tree. No pull, merge, rebase, push, tag, release, deployment,
origin change, Formal execution or Formal modification occurred.

The remote `git ls-remote` check remains an `EXPECTED METADATA GAP` because
WSL DNS could not resolve the remote host; the local `origin/main` ref and
bundle advertised refs were verified independently, and no fetch was used.

## Final status

`STAGE 6 LOCAL QUALIFICATION PASS`

`REMOTE CHECKPOINT PENDING`
