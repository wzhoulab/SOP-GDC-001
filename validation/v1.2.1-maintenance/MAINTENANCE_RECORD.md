# v1.2.1 maintenance record (Issue #9)

Scope: bounded v1.2.1 maintenance for four confirmed v1.2.0 product gaps:
publication-critical `KeyboardInterrupt` recovery, same-project publication
serialization and stale-candidate refusal, cumulative Run README semantics, and
canonical-core versus current-generation identity wording.

Status: WSL2 x86_64 implementation/evidence and native macOS arm64 qualification
of the same affected paths are complete. Reviewer acceptance was recorded in
Issue #9 comment 5932203910. The accepted implementation was published as the
v1.2.1 Formal release under Issue #10; see
`../v1.2.1-release/RELEASE_RECORD.md`.

Qualified implementation: `ded6ee90ff1947232c78a4fccb9f4fe621ab4054` on
`work/v1.2.1-maintenance`, identified in Issue #9 handoff comment 5926076141.
Native qualification tested that exact clean commit. The later native evidence
update changes only this record; its evidence-tip SHA is recorded separately in
the Issue #9 continuation comment and is not a new implementation identity.

## Implementation object

| Surface | Change |
| --- | --- |
| `SOP_GDC_001_v1.2.1.py` | `ProjectPublicationLock` (per-project `flock` beside the tree), `accepted_tree_identity()`, state-based `restore_prepublication_tree()`, reworked `_replace_accepted_tree()` critical section, cumulative Run README generation, canonical-core/current-generation wording |
| `SOP-GDC-001`, `lifecycle/lifecycle.py`, `scripts/build_bundle.py`, `python/platform_runtime.py`, `VERSION` | v1.2.1 candidate identity and v1.2.0 predecessor support |
| `tests/test_v1_2_1_maintenance.py` | focused evidence for the four corrections |
| `tests/test_stage_b_reuse.py`, `tests/test_stage_b_subtype.py`, `tests/test_sop_gdc_001.py`, `tests/stage_b_fixtures.py`, `tests/test_stage7_management.py` | engine/version alignment; corrected last-request-only README expectation |
| `README.md`, `CHANGELOG.md`, `AGENTS.md` | version identity, cumulative README and publication-safety wording, current task boundary |

No scientific, selection, matrix, status, subtype, or platform behavior changed.

## WSL2 environment

- Platform: WSL2 x86_64 (`6.18.40.1-microsoft-standard-WSL2`).
- Python: 3.13.5; every suite run as `python3 -B tests/<file>.py` with the
  unittest runner. Tests create their own temporary environments, use no
  network, and perform no scientific download.

## WSL2 x86_64 results

| Suite | Tests | Result |
| --- | --- | --- |
| `tests/test_sop_gdc_001.py` | 38 | OK |
| `tests/test_stage_b_reuse.py` | 13 | OK |
| `tests/test_stage_b_subtype.py` | 11 | OK |
| `tests/test_v1_2_1_maintenance.py` | 13 | OK |
| `tests/test_stage5_lifecycle.py` | 27 | OK |
| `tests/test_stage6_platform.py` | 8 | OK |
| `tests/test_stage7_management.py` | 13 | OK |

## Native macOS arm64 continuation (2026-10-01)

Environment verified before testing: macOS **15.7.7 / 24G720**, hardware/process
**arm64**, `sysctl.proc_translated = 0`; Python **3.12.4** reporting arm64,
with a Mach-O arm64 executable. This satisfies native macOS >=14 / Python >=3.11;
no Rosetta or Intel Python was used.

Every suite below ran against exact implementation
`ded6ee90ff1947232c78a4fccb9f4fe621ab4054` as
`python3 -B tests/<file>.py`, with `PYTHONDONTWRITEBYTECODE=1` also inherited by
subprocesses. No suite or product source was edited. All completed without
failures or skipped tests:

| Suite | Tests | Result |
| --- | --- | --- |
| `tests/test_sop_gdc_001.py` | 38 | OK |
| `tests/test_stage_b_reuse.py` | 13 | OK |
| `tests/test_stage_b_subtype.py` | 11 | OK |
| `tests/test_v1_2_1_maintenance.py` | 13 | OK |
| `tests/test_stage5_lifecycle.py` | 27 | OK |
| `tests/test_stage6_platform.py` | 8 | OK |
| `tests/test_stage7_management.py` | 13 | OK |

**123/123 PASS on native macOS.** The focused evidence map below now applies
to both executed platforms, not only WSL. Native production-path assertions
established:

- Catchable KeyboardInterrupt after the accepted tree moved to quarantine,
  after the candidate reached the formal path, and during publication
  verification restores and re-verifies the old accepted generation. Candidate
  bytes remain isolated; the CLI interruption exits 3 with `keyboard_interrupt`
  and no success claim. Ordinary RuntimeError rollback still reports
  `derived_atomicity` and preserves accepted data. A moved-object identity
  divergence refuses with `accepted_core_changed` rather than accepting a stale
  candidate.
- Independent native Python processes exercise production `ProjectPublicationLock`
  and native `fcntl.flock`. Same-project publication waits while the lock is
  held (nonblocking acquisition raises BlockingIOError and the accepted path
  stays unchanged for >3 seconds); it publishes only after release. A stale
  candidate refuses with `accepted_core_changed`, preserving the newer generation
  and its cumulative artifact bytes. Unrelated TCGA-OV publication succeeds
  while TCGA-BRCA is locked. Catchable publication interruption releases the
  lock, and the recovered candidate can subsequently publish.
- Shared `promote_repair()` publication succeeds and marks replacement
  verification PASS; interruption restores the accepted PARTIAL baseline with
  no replacement record created. Existing repair regression also exercises
  PARTIAL-to-PARTIAL and PARTIAL-to-COMPLETE using synthetic source fixtures.
- PAM50 -> Clinical receptor -> plain derived keeps both systems discoverable
  in the final seven-section top-level README, with exactly three Methods
  sentences and no mixed taxonomy. Accepted assignment records and subtype
  matrix bytes remain unchanged; manifest remains the cumulative authority.
- Multiple derived generations keep `canonical_core_run_id` distinct from the
  current accepted generation in terminal/preflight/result, README, derived
  report and log. The real CLI child process also publishes through the actual
  maintenance engine and lock/identity path against a fixture HOME.

Engine SHA-256 (unchanged):
`a294eb3cd4dfd67ede814c042b1556c47f012fb770aba0471530639727219855`.
Focused maintenance-test SHA-256 (unchanged):
`b1b9e99170d8060ec23de199b1dc882d5439670513791c68a860ff2ffca4c6f1`.
The worktree remained clean through all test executions. Test-generated trees
were temporary synthetic fixtures, not scientific acquisition. Runner output
was transient; this record and unchanged tests preserve reproducible evidence.
No real expression data or published annotation were reacquired; no 33-project,
full BRCA or new scientific qualification was performed. Accepted WSL evidence
is inherited unchanged; documentation-only evidence updates require no product
qualification rerun.

## Focused evidence map

- Interruption fault injection: `PublicationRecoveryTests` interrupts after the
  old accepted tree moved, after the candidate reached the formal path, and
  during final publication verification; each case restores and re-verifies the
  pre-publication accepted generation, and the reuse CLI still reports the
  interruption instead of success.
- Ordinary rollback: `PublicationRecoveryTests` plus the existing
  `test_publication_failure_rolls_back_the_accepted_tree`.
- Checked-versus-replaced object identity:
  `PublicationRecoveryTests.test_object_moved_into_quarantine_is_reidentified_before_acceptance`
  diverges the moved object after the baseline check and verifies the candidate
  is refused while the moved object is restored.
- Real-process serialization and stale refusal: `ConcurrentPublicationTests`
  uses independent Python processes on the production publication path; the
  newer accepted generation and its added artifact survive a refused stale
  candidate, and a TCGA-OV publication completes while the TCGA-BRCA
  publication lock is held.
- PARTIAL repair publication: `PartialRepairPublicationTests` exercises the
  shared `promote_repair()` path with success and interruption.
- Cumulative Run README: `ReuseSequenceTests` runs PAM50 -> Clinical receptor ->
  plain derived and checks both systems, the three-sentence Methods, unchanged
  assignment/matrix bytes, and manifest authority.
- Identity wording: `ReuseSequenceTests.test_identity_wording_after_multiple_generations`
  checks terminal, report, README, and log surfaces against a distinct
  `canonical_core_run_id` and current accepted generation.
- Real CLI execution: `ReuseSequenceTests.test_real_cli_process_reuse_publication`
  runs `SOP_GDC_001_v1.2.1.py TCGA-BRCA` as a separate process against a fixture
  HOME and verifies the published result identity and README facts.

## Inherited evidence

Accepted v1.2.0 Stage C/D evidence remains applicable to unchanged scientific,
acquisition, canonical-construction, subtype, DTT, GENCODE, and lifecycle
behavior: `validation/stage-c-v1.2.0/`, `validation/stage-d-v1.2.0/`, and
`validation/README.md`. The v1.1.0 33-project acquisition qualification and the
full BRCA dataset were not rerun for this patch, and no expression data were
reacquired.

## Remaining limitations and continuation

- Required native macOS publication/reuse/repair and researcher-facing
  qualification is complete, and reviewer acceptance was recorded in Issue #9.
  Formal publication was executed separately under Issue #10.
- Uncatchable `SIGKILL` and host power loss are explicitly outside the recovery
  claim, as is arbitrary filesystem crash consistency. A partially replaced
  tree is refused by the next publication rather than clobbered; the native
  evidence does not broaden recovery to those uncatchable conditions.
- The byte-identical no-op correctness contract is preserved; its temporary
  copy/rebuild cost remains deferred and is not optimized in this stage.
