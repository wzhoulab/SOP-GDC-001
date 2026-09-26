# SOP-GDC-001 Post-Stage 5 v0.7.0 final report

## 1. Entry identity and boundary

This closure was performed on the authorized WSL host using isolated
temporary HOME directories. No disposable clean WSL distribution was
created. WSL2 / Ubuntu 26.04 LTS / x86_64 is the only platform qualified by
this report; no macOS, native Windows, release, deployment or Stage 6 action
was entered.

Entry source was `dev/v0.6.0` at
`4b97038bc5b4e72a4c44b83cf08a2579ee6881d1`, with the single parent
`4e5187b7ab06ed35a130d8da5fd7de7c79127361`, tree
`26112e5bba586299e22666560d4a7d0bc7c877c5`, and a clean working tree. The
local `dev/v0.7.0` branch was created directly from that commit. The
protected local identities remained `origin/main`
`a0858da81ac42178026fce2f8b1df36cea8fe223`,
`origin/dev/v0.5.0` `30cb9ca983683dc7004a5ae90d90ed80cf7cb8ab`, and annotated
`v0.1.0` tag object
`3fd77f2c8c3c703423dfa38501f1f92430c747dc` peeled to
`a0858da81ac42178026fce2f8b1df36cea8fe223`.

## 2. Frozen scope and dependency identity

The TCGA-only scope, inclusion-first disposition, sample/file identity,
Broad GDAC RNA precedence, approved exclusions, sample scopes, gene type
selection, canonical/derived outputs, status semantics, no-clobber behavior,
GENCODE v36 and DTT 2.3 contracts were not scientifically changed.

The sole bundle identity is `SOP-GDC-001-v0.7.0.tar.gz`. The final archive
was built after the final source change and has SHA-256
`451f8b990b9e6ee4d4bb86ef77f4e908b0e920a132a81e1f64fff496eb98f969`.
It has 25 tar members and 17 release-manifest files. Bundle validation,
internal checksums, DTT version/hash and GENCODE hashes passed.

Frozen dependency facts:

- DTT 2.3; binary SHA-256 `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`.
- DTT upstream archive SHA-256 `5805635e5551962280589f5a59d047bde93b380c653de2b9b62460e7336c8189`.
- GENCODE table SHA-256 `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`.
- GENCODE provenance SHA-256 `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`.
- Core, DTT and GENCODE are `BUNDLE_OWNED_PINNED`; Python and Bash are
  platform-owned dynamic compatible capabilities; GDC is a remote dynamic
  compatibility surface.

## 3. Changed paths and implementation

The v0.6.0 core was mechanically renamed to
`SOP_GDC_001_v0.7.0.py`. Direct implementation changes were:

- `management_home_error()` is one core pre-dispatch gate for the exact five
  management commands. It resolves actual HOME and cwd, rejects missing or
  unusable HOME and non-HOME calls before network, evidence reads or report
  writes, and leaves ordinary project runs and lifecycle modes unchanged.
- `doctor.py` reads failure records, PARTIAL manifests, machine timestamps,
  accepted evidence and dynamic same-request COMPLETE supersession. It has no
  network, DTT, resume, repair, cleanup or result mutation path.
- `maintenance.py` checks the installed release manifest/checksums, core,
  DTT, GENCODE, Python/Bash capabilities, GDC status/notifications and the
  metadata-only `TCGA-CHOL / Primary / protein_coding` contract. Official DTT
  candidates, when discovered, are downloaded only to a bounded temporary
  workspace, safely extracted, verified and removed; they cannot enter an
  active release.
- Existing run records gained only the frozen minimal failure-handoff fields,
  including deterministic request fingerprint, failure stage/time, evidence
  references, staging reference and resume eligibility. History is immutable;
  Doctor infers supersession without back-writing records.
- Lifecycle and builder identities moved to 0.7.0, added Doctor/Maintain to
  the payload, retained v0.6.0, v0.5.0 and exact v0.1.0 predecessor policy,
  and retained ownership, symlink, rollback, no-clobber and preservation
  protections.
- `HELP_TEXT` and `README.md` now describe the Home-only commands, WSL HOME,
  launcher roles, outcomes, records, Doctor, Maintain and platform boundary.

## 4. Help and documentation reference

Help structure follows the approved GEO-001 v1.5.0 reference:
annotated tag object `784bb0ddeb68da877a467a7a2799e9f2d7e6e02f`, peeled commit
`29145f756fe84b949e83dcd1ee37fa31ed8d980f`. Reused patterns are a purpose
first, command-role ordering, explicit examples, installation checks, home
directory guidance, outcome interpretation and failure next actions.

GEO-specific commands and meanings were not copied. GEO/GSM/SRX/SRR/FASTQ,
R, Bioconductor, Nextflow, fetchngs and GEO result semantics do not appear as
GDC product behavior.

## 5. Doctor evidence and conclusions

Decision: `MINIMAL_FAILURE_HANDOFF_REQUIRED`. A real A4 temporary-HOME
metadata failure created an immutable `FAILED` record at
`metadata_preflight`; Doctor selected that latest record and published a
single self-contained `INCOMPLETE_DELIVERY_FOUND` report. A no-failure HOME
printed `DOCTOR: PASS`, exited 0 and created no report. Focused tests also
covered multiple failures, PARTIAL, exact same-request COMPLETE supersede,
different request non-supersede, legacy insufficient records, corrupt
evidence, KeyboardInterrupt handoff and atomic no-replace publication.

The representative report is preserved at
`reports/post-stage5/representative-doctor-report.md`. Its qualification
output SHA-256 is
`4c30795792497edc3dccc4259ce43e4a7c16324ba4059b53e0a062eb4d5c9a63` and its
conclusion is `DOCTOR: INCOMPLETE_DELIVERY_FOUND` for the controlled WSL DNS
failure. It contains no credential or secret.

## 6. Maintain evidence and conclusions

Maintain reuses the core GDC client, bounded retry, pagination, status
identity, project/case/file/annotation queries, selection and disposition
functions. It performs no production download and no DTT transfer. The
metadata probe treats release numbers, project counts and current sample/file
counts as observations rather than fixed compatibility baselines. Contract
field/type/relationship or selection drift is classified as
`REVISION_REQUIRED`; incomplete source/network/evidence checks are
`MAINTENANCE_INCOMPLETE`; a valid newer candidate is
`REVISION_RECOMMENDED`; a rejected candidate with a healthy current install
does not replace the active release.

The final bundle was installed in A4. Its local baseline was PASS, but both
GDC and the official DTT information source were unavailable because WSL DNS
could not resolve the remote hosts. The command generated a reliable partial
report and exited nonzero as `MAINTENANCE_INCOMPLETE`. Controlled tests
covered current baseline, metadata success, upstream drift, candidate
success/rejection, traversal/symlink safety, network failure, atomic report
publication and zero active-install/result mutation.

The representative report is preserved at
`reports/post-stage5/representative-maintenance-report.md`. Its qualification
output SHA-256 is
`c29d30c5f8d4754a3c92a5ffdbe6bedf99e5f9a5a338b910320f65054dac1491` and its
conclusion is `MAINTENANCE_INCOMPLETE` with the exact DNS metadata gap.

## 7. Qualification matrix

All lifecycle qualification used current WSL plus isolated temporary HOME;
no real HOME, formal installation or formal result was used as a mutation
target.

- A fresh v0.7.0 install passed manifest, one-active-release, installed
  version/help/Doctor smoke, source relocation independence, failure handoff,
  Doctor report, Maintain report, non-HOME zero-side-effect rejection,
  cancel uninstall, confirmed uninstall and second no-install no-op.
- B was built from exact `4b97038...` without switching the development
  worktree. v0.6.0 installed and upgraded to v0.7.0; only v0.7.0 remained
  active, owned predecessor files were removed, and user/project/unknown
  hashes were unchanged. Same-version, downgrade and unknown predecessor
  attempts were refused.
- C reconstructed the exact formal v0.1.0 launcher/core bytes in a temporary
  HOME. Upgrade passed, legacy owned core was removed, user data remained,
  and a modified legacy core failed closed.
- Existing focused rollback tests passed for candidate collision, active
  switch failure and post-switch validation failure. Ownership, symlink,
  TOCTOU, unknown-content and uninstall protections passed.
- No v0.7.0 live production-like TCGA download was run because the GDC
  service was unavailable and the frozen scientific path was unchanged. The
  prior accepted v0.6.0 production-like result and formal TCGA_LAML were not
  modified or relabeled as v0.7.0 evidence.

The detailed rows are in `qualification-matrix.tsv`.

## 8. Verification and protected objects

Python compile, shell syntax, focused core/lifecycle/Doctor/Maintain tests,
full repository test discovery (55 tests), `git diff --check`, strict post-
stage5 repository checksum verification, bundle manifest/checksum validation
and `git fsck --full --strict` passed. GENCODE bytes and DTT identity remained
exact.

Formal protected hashes after qualification:

- formal v0.1.0 launcher: `930174ab13f12d01d68e35ae769dca7a09d23a9838132f59a5c2dc04dba8fe94`;
- formal v0.1.0 core: `13b5eebf271f0450f98bc0f7fa7008160a7df5e2921073a89e0d02ddf9a3edbc`;
- `TCGA_LAML/SUCCESS`:
  `5c3d275f360740e1d6e86fc27d7151bdcc4a7c2d705e082edbe7171ca2e1948b`;
- `TCGA_LAML/08_manifest/run_manifest.json`:
  `57ea6f9e63ba81e85c78561e07a5cebe7bd1d2429030f7695e3083af001f84e8`.

These match the protected entry values. Main, the v0.1.0 tag and formal
results were not changed.

## 9. Close and remote status

The final local close commit is created after this report and its checksum
manifest are fixed. Because a commit cannot contain its own final object ID
without a self-referential second commit, the exact close HEAD, parent and
tree are handed off immediately after commit creation; the close commit is a
single ordinary parent commit with message
`SOP-GDC-001 v0.7.0 Post-Stage 5 product maturity closure`.

At entry the local tracking metadata had `origin/dev/v0.6.0` equal to
`4b97038...`, and no local tracking `origin/dev/v0.7.0` existed. A final
read-only `ls-remote` was attempted and failed because WSL DNS could not
resolve `github.com`; this is a remote metadata gap, not a ref mutation.

No push, merge, tag, release, deployment, main change, formal tag change or
Stage 6 action was taken.
