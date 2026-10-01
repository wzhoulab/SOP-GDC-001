# v1.2.1 maintenance record (Issue #9)

Scope: bounded v1.2.1 maintenance for four confirmed v1.2.0 product gaps:
publication-critical `KeyboardInterrupt` recovery, same-project publication
serialization and stale-candidate refusal, cumulative Run README semantics, and
canonical-core versus current-generation identity wording.

Status: WSL2 x86_64 implementation and evidence complete. Native macOS arm64
revalidation of the same affected paths is still required under Issue #9 before
the maintenance stage can be called fully qualified. No Formal release, tag,
merge, or Current Formal transition was performed.

Candidate source: branch `work/v1.2.1-maintenance`. The exact branch-tip source
SHA is recorded in Issue #9's handoff comment after the candidate commit is
pushed.

## Implementation object

| Surface | Change |
| --- | --- |
| `SOP_GDC_001_v1.2.1.py` | `ProjectPublicationLock` (per-project `flock` beside the tree), `accepted_tree_identity()`, state-based `restore_prepublication_tree()`, reworked `_replace_accepted_tree()` critical section, cumulative Run README generation, canonical-core/current-generation wording |
| `SOP-GDC-001`, `lifecycle/lifecycle.py`, `scripts/build_bundle.py`, `python/platform_runtime.py`, `VERSION` | v1.2.1 candidate identity and v1.2.0 predecessor support |
| `tests/test_v1_2_1_maintenance.py` | focused evidence for the four corrections |
| `tests/test_stage_b_reuse.py`, `tests/test_stage_b_subtype.py`, `tests/test_sop_gdc_001.py`, `tests/stage_b_fixtures.py`, `tests/test_stage7_management.py` | engine/version alignment; corrected last-request-only README expectation |
| `README.md`, `CHANGELOG.md`, `AGENTS.md` | version identity, cumulative README and publication-safety wording, current task boundary |

No scientific, selection, matrix, status, subtype, or platform behavior changed.

## Environment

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

- Native macOS arm64 revalidation of the changed publication/reuse/repair paths
  and researcher-facing output is required under Issue #9 before the maintenance
  stage is fully qualified. Run the same suites on native arm64 macOS >= 14 with
  Python >= 3.11 against the exact candidate commit and record the results; no
  new scientific work is required.
- Uncatchable `SIGKILL` and host power loss are explicitly outside the recovery
  claim. A partially replaced tree is refused by the next publication rather
  than clobbered.
- The byte-identical no-op correctness contract is preserved; its temporary
  copy/rebuild cost remains deferred and is not optimized in this stage.
