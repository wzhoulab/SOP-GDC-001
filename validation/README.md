# Validation evidence

This directory holds the SOP-GDC-001 qualification, acceptance, and stage evidence.
It was moved from the former `reports/` directory during the v1.1.0 alignment work;
all evidence files keep their original bytes and identities, and the historical
reports still contain their original `reports/...` path text.

## Location mapping

| Former location | Current location |
| --- | --- |
| `reports/stage4/` | `validation/stage4/` |
| `reports/stage5/` | `validation/stage5/` |
| `reports/post-stage5/` | `validation/post-stage5/` |
| `reports/stage6-final/` | `validation/stage6-final/` |
| `reports/stage6-mac/` | `validation/stage6-mac/` |
| `reports/stage6-wsl/` | `validation/stage6-wsl/` |
| `reports/stage7-final/` | `validation/stage7-final/` |
| `reports/stage7-mac/` | `validation/stage7-mac/` |
| `reports/stage7-wsl/` | `validation/stage7-wsl/` |
| `reports/stage8-final/` | `validation/stage8-final/` |
| `reports/stage8-mac/` | `validation/stage8-mac/` |
| `reports/stage8-wsl/` | `validation/stage8-wsl/` |

## Checksum coverage and verification

The per-directory `checksums.sha256` files use two schemes introduced at
different stages:

- Stages 7 and 8 record paths relative to their own directory. Verify in place:
  `cd validation/stage8-final && sha256sum --check --strict checksums.sha256`.
- Stages 4 through 6 and post-stage5 record paths relative to the repository
  root as they existed at that stage (`reports/<stage>/...`). After the move,
  map the prefix to verify the unchanged evidence bytes, for example:
  `sed 's|  reports/|  validation/|' validation/stage6-wsl/checksums.sha256 > /tmp/check.sha256 && sha256sum --check --strict /tmp/check.sha256`.
  The stage4 and stage5 records additionally cover historical source-tree
  snapshots (v0.5.0 and v0.6.0). Entries for the historical engine, launcher,
  tests, and build files describe those earlier objects and are not expected to
  match the current tree; entries for unchanged resources still verify.

The move itself did not change any evidence file byte. The Stage B verification
re-checked every directory: stages 7-8 verified in place, and stages 4-6 plus
post-stage5 verified through the prefix mapping above.

## Evidence scope

| Evidence | Product state | Scope |
| --- | --- | --- |
| `stage4/`, `stage5/`, `post-stage5/` | v0.5.0-v0.7.0 | lifecycle, CLI, and post-Stage-5 maturity evidence |
| `stage6-wsl/`, `stage6-mac/`, `stage6-final/` | v0.8.0 | platform qualification and scientific parity readback |
| `stage7-wsl/`, `stage7-mac/`, `stage7-final/` | v0.9.0 | release-candidate and management evidence |
| `stage8-wsl/`, `stage8-mac/`, `stage8-final/` | v1.0.0 | exact-candidate cross-platform qualification and closure |
| `stage-c/` | v1.1.0 | accepted WSL2 x86_64 full-TCGA and native macOS arm64 Stage C validation |
| `closeout-v1.1.0/` | v1.1.0 | Stage D presentation corrections, rebuilt candidate identity, and release verification |

Stage evidence records what was evaluated for the identified version and
conditions. It does not by itself establish the current release state.

## Stage B evidence

`stage-b/` holds the v1.1.0 revision evidence: the local source commit,
candidate archive identity, isolated lifecycle/upgrade verification, and the
focused real-project run summary used for the Stage B review. The authoritative
run records remain in the corresponding project result trees; this directory
keeps only the summary and identity records.

## Stage C evidence

`stage-c/` holds the accepted v1.1.0 Stage C validation (Issue #3 acceptance
comment `5858363053`): the WSL2 x86_64 full-TCGA coverage over 33 official
projects at GDC release 46.0 with per-project verification and independent
source spot checks, and the native macOS arm64 lifecycle, interaction, and
TCGA-CHOL real-data validation. The historical
`macos-continuation-checklist.md` records the earlier handoff conditions.

## v1.1.0 closeout evidence

`closeout-v1.1.0/` holds the Stage D (Issue #4) presentation corrections, the
rebuilt candidate identity for the changed payload bytes, the generated Run
README checks, and the release verification record. See
`closeout-v1.1.0/RELEASE_RECORD.md` for the candidate digest, source commit,
verification results, and the inherited-evidence basis.

## v1.2.0 Stage B evidence

`stage-b-v1.2.0/` holds the Stage B (Issue #6) implementation evidence for the
accepted-core reuse and TCGA-BRCA subtype candidate: the focused test results,
the reproducible Stage A oracle replay script and its real-data output, the
candidate archive identity with the isolated install/basic-entry verification,
and the report that records inherited v1.1.0 evidence and the historical Stage C
qualification scope, now completed and accepted. See `stage-b-v1.2.0/STAGE_B_REPORT.md`.

## v1.2.0 Stage C evidence

`stage-c-v1.2.0/` holds the completed, reviewer-accepted qualification (Issue #7):
the frozen candidate identity; WSL release-46 BRCA reconstruction, v1.1.0
compatibility, CORE_REUSE, PAM50/Clinical receptor publication/reuse/no-op and
the full 1106-Primary-Tumor audit; native macOS arm64 deterministic rebuild,
install/lifecycle, fresh CHOL reconstruction, COMPLETE/CORE_REUSE/derived/no-op,
focused tests and live annotation verification. The macOS reconstruction is
not the historical WSL validation tree. See `stage-c-v1.2.0/STAGE_C_REPORT.md`
and its linked platform records. Historical transfer limitations remain recorded.

## v1.2.0 Stage D release evidence

`stage-d-v1.2.0/` records Issue #8's bounded consistency corrections, inherited
qualification basis, deterministic Formal build, isolated consumer checks,
release identities, and published-asset readback. See
`stage-d-v1.2.0/RELEASE_RECORD.md` and `stage-d-v1.2.0/RELEASE_NOTES.md`.

## v1.2.1 maintenance evidence

`v1.2.1-maintenance/` holds Issue #9's accepted bounded maintenance evidence:
publication-interruption recovery, per-project publication serialization and
stale-candidate refusal, cumulative Run README semantics, and
canonical-core/current-generation wording, with focused WSL2 x86_64 and native
macOS arm64 results (123/123 on each accepted platform) and the inherited
v1.2.0 qualification basis. See `v1.2.1-maintenance/MAINTENANCE_RECORD.md`.

## v1.2.1 release evidence

`v1.2.1-release/` holds Issue #10's release record for the Current Formal
v1.2.1 release: the frozen release-source commit, deterministic archive
identity, sidecar and internal manifest/checksum identities, pre-release and
published-asset consumer verification, and the inherited-evidence basis. See
`v1.2.1-release/RELEASE_RECORD.md` and `v1.2.1-release/RELEASE_NOTES.md`.
