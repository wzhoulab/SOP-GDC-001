# SOP-GDC-001 Agent Rules

**Status:** Effective project instruction

**Specification basis:** *Bioinformatics SOP Design Specification* Version 1.0

**Adopted instruction basis:** BENEDICT commit `3081ead99eb349053aca5753caf92fc9a294c239` (2026-09-08 adoption update)

**Product:** SOP-GDC-001

These rules apply to the SOP-GDC-001 repository and all descendant work. A deeper
`AGENTS.md` or `AGENTS.override.md` may specialize commands, paths, tests, or
local implementation practice, but it must not override the specification, the
approved Scientific and Product Contract, a frozen Stage boundary, or an
explicit operation restriction.

This file is the operational translation of the specification suite for this
repository. It is not a fourth specification issue and does not replace the
SOP's approved scientific and product contract, Stage contract, or designated
decision owner. Later BENEDICT changes require deliberate adoption; ordinary
development and product execution do not fetch or follow BENEDICT automatically.

## Authoritative documents and current task

| Authority | Source | What it governs |
| --- | --- | --- |
| Scientific and product boundary | [`README.md`](README.md) | Supported input, selection, exclusions, outputs, outcome meaning, platform boundary, and user contract for TCGA/GDC expression delivery. |
| Current product version | [`VERSION`](VERSION) and the engine `VERSION` constant | The current source version fact. A source version is not a Formal release. |
| Current task and execution boundary | The authorized Stage or maintenance issue or release PR on the repository's GitHub | Issue #11 accepted and closed the maintenance implementation on `work/v1.2.2dev-maintenance`. PR #12 records the separately authorized v1.2.2 release and its completion conditions. Neither authorizes new functionality. |
| Run facts and results | Each project result tree (`~/Lab_Project/Public_GDC/TCGA_<CODE>/`) with `08_manifest/` as the machine authority | Per-run identity, selection, dispositions, status, artifacts, and limitations. |
| Validation evidence | [`validation/`](validation/README.md) | Platform qualification, stage acceptance, and selected historical evidence with location mapping. |

Read the material relevant to the current task; do not treat every linked file
as a required reread on every turn. Keep changing task details in their existing
source rather than maintaining a second task history here.

## Current source and protected release identities

- The v1.2.2 release source derives from the accepted Issue #11 maintenance implementation and uses numeric machine version `1.2.2`. The engine is
  `SOP_GDC_001_v<version>.py` at the repository root; one current engine exists
  at a time.
- v1.2.1 is the preceding Formal identity (Current Formal until v1.2.2 has
  passed published-asset consumer verification): annotated tag `v1.2.1`, its release
  assets, and the qualified bundle bytes are protected identities. Do not move
  the tag, replace published assets, or rewrite release history.
- v1.2.0 is a protected historical Formal release; its annotated tag, release assets,
  and qualified bundle bytes remain protected historical identities.
- v1.0.0 and v1.1.0 remain protected historical release identities; their
  annotated tags, release assets, and qualified bundle bytes stay unchanged.
- Historical releases remain identifiable through Git, tags, release assets,
  and `validation/` evidence. Do not duplicate the product into parallel
  current/development trees.

## Scientific and product boundaries

- The product accepts one exact TCGA GDC project per run and delivers released,
  open, harmonized RNA-seq `STAR - Counts` TSV files with the existing DNU,
  Center QC failed, and Redaction lineage exclusions and Broad GDAC RNA
  replicate precedence `H > R > T`.
- The canonical gene axis is the bundle-owned GENCODE v36 five-column table
  (60,660 rows, four STAR technical rows excluded). Canonical raw matrices carry
  unstranded counts; canonical display matrices carry `log2(FPKM-UQ + 1)`.
  Missing values are NA and source zeros remain 0.
- The canonical all-samples/all-genes raw and display pair is always produced.
  Sample scope and gene type control the requested derived pair only; never
  describe the selection as downloading only the selected subset.
- One unique GDC sample is one matrix column, labeled by `sample.submitter_id`.
  Do not substitute files, aliquots, or sequence positions for sample identity.
- `COMPLETE`, `PARTIAL`, and `COMPLETE_REFUSE` keep their contract meanings.
  Resume and repair follow the frozen plan and the existing strict identity
  checks; no-clobber publication and user data retention are non-negotiable.
- Under [Issue #11 owner review](https://github.com/wzhoulab/SOP-GDC-001/issues/11#issuecomment-8272468891),
  WSL2 x86_64 Linux with Python >= 3.11 is the only active maintenance and
  qualification target. This excludes native Linux and other architectures.
  Native macOS maintenance is suspended. The retained macOS arm64 profile
  and payload serve compatibility and bundle integrity only. Preserve earlier
  qualification evidence without claiming macOS qualification for v1.2.2.
- The bundle owns the pinned DTT 2.3 binaries and GENCODE v36 resource. Do not
  upgrade the reference, add a runtime dependency on BENEDICT, or add another
  downloader, retry engine, cache, checkpoint system, or workflow framework.

## Development and verification entrypoints

| Work area | Entry | Purpose |
| --- | --- | --- |
| Formal user entry (bundle) | `./SOP-GDC-001 --install` / `--upgrade` from the extracted bundle root | Install or perform the first upgrade from an installed v1.0.0 layout. |
| Installed command | `SOP-GDC-001 <PROJECT_ID>` and the management commands from Home | Routine runs, help/version/list, Doctor/Maintain, status/rollback/upgrade/uninstall. |
| Main implementation | `SOP_GDC_001_v1.2.2.py` with helpers in `python/` | Scientific selection, transfer, matrices, accepted-core derived/subtype publication, publication interruption/locking safety, CLI, management dispatch. |
| Lifecycle | `lifecycle/lifecycle.py` | The single install/upgrade/uninstall implementation. |
| Build | `scripts/build_bundle.py --output <archive> --dtt-wsl2-x86-64 <path> --dtt-macos-arm64 <path>` | Build the exact reproducible cross-platform archive and sidecar. |
| Tests | `python3 tests/test_sop_gdc_001.py`, `tests/test_stage5_lifecycle.py`, `tests/test_stage6_platform.py`, `tests/test_stage7_management.py`, `tests/test_stage_b_reuse.py`, `tests/test_stage_b_subtype.py`, `tests/test_v1_2_1_maintenance.py` | Focused contract, lifecycle, platform, management, reuse, subtype, and v1.2.1 publication/README checks. |
| Runtime declarations | `config/product_dependencies.tsv` | Host runtime and capability checklist. |

Tests create their own temporary environments; they do not install into the
calling user's Home, use the network, or perform scientific downloads.

## Authority and instruction model

Determine authority by fact type, not by file recency, technical detail, tool
output, or load order.

- Issue A governs universal scientific, product, identity, status, version,
  support, and governance boundaries.
- The approved SOP Scientific and Product Contract governs task-specific
  scientific and product facts within Issue A.
- Issue B governs proportionate implementation, verification, release,
  maintenance, and retirement methods without changing SOP-specific scientific
  decisions.
- An authorized Stage Contract, maintenance record, change record, or direct
  user instruction defines the current implementation scope and permitted
  operations within the higher-level boundaries.
- Issue C supplies optional record structures. A template records an authorized
  fact or decision; it does not create one.
- Tool permissions control which actions are technically permitted. Technical
  access does not create scientific, acceptance, release, credential,
  protected-data, or irreversible-operation authority.

## Start every task by establishing the boundary

Before modifying anything:

1. Identify whether the request authorizes read-only review, diagnosis,
   implementation, acceptance preparation, or a separately authorized
   repository or release operation.
2. Read the applicable root and local instructions, the scientific and product
   boundary, the current Stage or maintenance boundary, and the minimum project
   documentation needed for the requested task.
3. Identify the independent task, primary analysis unit, valid inputs and
   exclusions, required authorities, canonical identities, expected or selected
   set, permitted transformations, required outputs, completeness semantics,
   acceptance basis, supported conditions, and explicit non-goals.
4. Inspect the actual repository and working-tree state. Preserve unrelated
   user changes and keep them distinguishable from the authorized work.
5. State the smallest completion target and proportionate evidence needed. Do
   not silently add acceptance criteria after implementation begins.
6. For a proposed new capability, confirm the real user, observed gap, required
   action, and consequence before selecting local implementation.

Use a concise issue, task instruction, or existing controlled record when it
preserves the required boundary. Do not create a separate proposal,
architecture document, matrix, schema, or approval form merely to restate known
facts.

## Implementation priorities

- Complete and verify the scientific decision, core function, and primary user
  path before adding broader engineering facilities.
- Begin with the smallest independently falsifiable vertical slice that reaches
  an interpretable product outcome and declared deliverable.
- Select implementation responsibility by responsibility: direct upstream
  adoption, controlled configuration or invocation, a thin SOP control
  responsibility, a sustainable upstream extension, or independent
  implementation of the residual gap.
- Reuse mature operations without importing an upstream tool's full advertised
  input range, defaults, outputs, platform claims, or scientific authority.
- Keep a thin control layer limited to real SOP responsibilities such as scope
  enforcement, authority or identity reconciliation, approved-set control,
  acceptance, status derivation, and formal delivery.
- Prefer the smallest complete implementation. Reuse or modify existing
  functions, constants, tests, fixtures, records, and output paths when they
  correctly serve the frozen responsibility.
- Maintain one coherent product identity, one formal user surface, one task
  identity, and one product-level outcome even when several components are
  used.

Do not add a wrapper, adapter, fallback, compatibility layer, second fact or
state source, generalized schema, service, cache, checkpoint system, retry
engine, scheduler, package resolver, shared module, or alternate execution path
unless a present consumer and demonstrated responsibility cannot be served more
simply.

Complex work is not automatically out of scope. A multi-file repair, refactor,
or component replacement can remain within the Stage when it is the simplest
reliable way to preserve the frozen contract. Conversely, a one-line change
requires escalation when it changes a governed scientific or product fact.

## Stage execution and bounded autonomy

Once the Stage target and authorization boundary are clear, continue
inspecting, editing, running focused tests, diagnosing, repairing, and
revalidating until the Stage target and proportionate closure conditions are
met.

Within that boundary, this authorization includes directly related source code,
configuration, documentation, product interfaces, tests, fixtures,
comparators, evidence processors, machine records, implementation notes, and
consolidation or removal of erroneous, obsolete, stale, fragile, duplicate, or
competing material needed to establish the frozen outcome.

Do not stop merely because of syntax errors, broken imports, ordinary coding
defects, failing tests, incorrect comparators, obsolete fixtures, documentation
mismatches, evidence-format defects, nonmaterial output differences, or a local
implementation approach that needs revision. Diagnose and repair the
responsible object.

Do not reopen previously accepted scientific decisions or behavior without
contrary evidence or a current change that can plausibly affect them. Do not
expand the task into unrelated cleanup. Defer an independent issue with only
the information its real consumer needs, and continue independently valid work.

## Scientific, data, identity, and authority gates

Never weaken the following to obtain a passing run or apparent completion:
scientific correctness and the approved task meaning; data integrity,
completeness, and authorized handling; exact identity, membership, mapping,
provenance, and source-result relationships where material; the designated
authority for each material fact; the approved population, denominator,
selection set, primary analysis unit, transformation, and acceptance basis; and
explicit authorization, privacy, security, and external-obligation boundaries.

Technical capability does not create authority. Do not infer or replace a
material fact from filenames, input order, naming similarity, majority
agreement, the first available value, a convenient default, a nearby record, or
tool self-report unless the approved contract explicitly authorizes that rule.

Keep source facts, authorized normalizations, implementation observations, and
scientific inferences distinguishable. Preserve conflicts and unresolved facts
at the smallest boundary that affects action, acceptance, or claim. A
downstream component must not silently repair, replace, or reinterpret an
upstream canonical identity or provenance fact.

## Honest outcome and safe continuation

Aim for the most complete truthful outcome, not the earliest stop and not
apparent success.

- Stop the whole task only when the core contract would be violated, material
  task scope or identity cannot be established, the completeness basis or
  required acceptance cannot be evaluated, authorization prohibits
  continuation, or further work would create an unauditable or materially
  misleading result.
- Isolate a condition to the affected object, branch, output, or claim when
  unaffected work retains valid identities, dependencies, acceptance, and
  meaning.
- Do not silently narrow scope, substitute an unsupported source, weaken
  acceptance, or relabel an unresolved result as partial.
- Do not infer success from a zero exit code, final log line, expected
  filename, completed workflow step, upstream success label, or absence of a
  detected error.
- Derive the final outcome from canonical identity, expected-set, status,
  completeness, artifact, and acceptance facts.
- Keep human-readable and machine-readable views consistent on material
  identity, completeness, limitations, and supported claim.

`COMPLETE`, `PARTIAL`, and `NONE` carry their contract-defined semantics; they
are not synonyms for program success, warning, or failure. A stopped review,
unsupported condition, valid no-result, partial accepted result, and execution
failure remain distinguishable when they require different action or
interpretation.

## Diagnosis, testing, and evidence

When observed behavior differs from the Stage target, identify the responsible
object before changing it: production code, evaluated artifact, test or
fixture, comparator or scientific oracle, historical baseline, environment or
dependency, source data, configuration, documentation, release metadata, or the
frozen expectation.

- A failing test does not prove production code is wrong; an old baseline does
  not override the current approved contract.
- Repair the erroneous owner. Correct or retire a wrong test, fixture,
  comparator, or baseline rather than preserving incorrect behavior.
- Start with the smallest observation and focused test that can establish the
  changed responsibility, then broaden to credible shared-component, identity,
  schema, status, user-path, environment, output-consumer, and failure-path
  regressions.
- Select evidence by actual impact, consequence, uncertainty, claim breadth,
  detectability, and reversibility, not by file type, diff size, fixed test
  count, coverage percentage, or repeated-green target.
- Reuse accepted evidence for untouched behavior when implementation,
  authority, environment, inputs, comparator, contract, and assumptions remain
  applicable.
- Bind final evaluation to the exact committed source state or otherwise
  immutable object and, where material, the exact artifact, configuration,
  dependency or reference, environment, inputs, and comparator.
- A test pass is evidence, not acceptance. The designated authority accepts,
  rejects, returns, or narrows the identified object and claim.

Treat a limitation of the current agent, sandbox, network, device, or
development environment as evidence about that environment until diagnosis
shows that the supported product environment has the same defect. Do not add
production behavior solely to make an artificial development environment pass.

## Repository and current implementation

- Keep the active tree converged on one recognizable current implementation and
  product entry path.
- Remove superseded experiments, duplicate wrappers, obsolete tests, retired
  schemas, and competing launch paths when no present consumer remains and
  historical identity is preserved by Git or an identified artifact.
- Do not rewrite valid history, duplicate the product into parallel
  current/development trees, or clean unrelated material.
- Before handoff, reconcile intended Stage content with the working tree.
  Include all material code, configuration, tests, fixtures, documentation, and
  identity facts; keep unrelated local changes excluded and visible.
- Stage closure should identify the exact object, implemented outcome, material
  deviations and limitations, evidence, deferred issues, and next separately
  authorized action.

## Environment, support, and maintenance

- Detect dependencies and prerequisites by required capability and material
  identity, not by incidental paths or remembered environment state.
- Keep routine use separate from maintenance, candidate evaluation, and
  platform qualification.
- Do not silently upgrade dependencies, references, configuration, or installed
  Formal products during routine execution.
- Isolate maintenance changes from the last accepted Formal product, which
  remains the support and recovery basis unless separately suspended or
  withdrawn.
- A tool, workflow engine, container, successful local run, or qualification
  result does not establish a support claim. Support is limited to the exact
  assembled product, capability, artifact, platform profile, conditions, and
  evidence accepted by the designated authority.
- GitHub Actions CI is excluded from the current development scheme. Run the
  relevant existing tests and proportionate validation in the development
  environment; do not add CI workflows or required checks.

## Documentation and records

- Maintain one primary Quick Start that exposes the supported task, explicit
  boundary, Current Formal acquisition route, formal entry point, minimum
  input, first meaningful action, outcome meaning, result location, and safe
  next action.
- Keep scientific documentation accurate to operations actually performed.
  Distinguish SOP processing from source, user, and adopted upstream
  processing.
- Make the generated project README the researcher's first result report and
  follow the seven-section BENEDICT Run README format: run summary, Methods
  draft, key outputs, next steps, inputs and task scope, processing and
  interpretation, then checks and limitations. Keep machine traceability in
  `08_manifest`; do not add a supporting-records section.
- When the product generates an English Methods draft, make it ordinarily two
  sentences and never more than three. Include only actual scientific
  processing, public methods or software, and only the version, reference, or
  parameter needed for interpretation or reproducibility. Do not advertise
  internal SOP architecture, logging, governance, release, or AI mechanics.
- Use human, machine, and diagnostic views for their identified consumers
  without creating competing authorities. Exclude credentials, tokens,
  protected identifiers, private paths, and unnecessary personal information.
- Add teaching comments after core behavior stabilizes, close to non-obvious
  scientific or product boundaries. Explain why a constraint exists and what
  authority or evidence governs it; do not narrate obvious syntax or preserve
  abandoned plans.
- Update comments and documentation with the behavior they explain. Correct
  obsolete tests or comments rather than retaining them as historical
  requirements in the current tree.

Use Issue C templates only when an identified consumer needs a durable record.
Tailor, combine, or omit fields without losing a material decision, identity,
authority, or consumer. Prefer references to canonical records over copied
facts. Do not instantiate all templates, create a universal schema, or add a
record merely because a template exists.

## Actions requiring separate explicit authorization

Stage implementation or successful verification does not by itself authorize:

- push, pull-request creation, merge, Formal-branch change, or history rewrite;
- tag creation or movement, product version assignment, release, asset
  publication, deployment, or Current Formal designation;
- external publication, irreversible external effects, destructive repository
  or data operations, credential use outside the established project route, or
  access to protected data beyond the approved purpose;
- approval of the scientific contract, acceptance of a candidate or result,
  support expansion, exception approval, withdrawal, deprecation, retirement,
  reanalysis, or the next Stage.

Use the specific authorization already granted for the action. Verify the exact
target immediately before a separately authorized action. Never move or reuse
a Formal tag, replace bytes behind an existing published identity, or combine
evidence from materially different candidates.

## Escalation conditions

Pause only the affected responsibility and request a governing decision when
resolution would materially change or introduce:

- a scientific conclusion or the Scientific and Product Contract;
- a canonical authority, identity relationship, primary object, expected set,
  denominator, transformation, acceptance basis, output meaning, or supported
  claim;
- a persistent schema or I/O direction, independent capability, or user
  obligation;
- a supported platform, support boundary, product version target, or Formal
  identity;
- an unauthorized irreversible action, external publication, protected-data
  use, or credential boundary;
- a genuine ambiguity or contradiction that the current authorities and frozen
  decisions cannot resolve.

Also escalate when no feasible implementation can satisfy the frozen contract.
Do not declare success by weakening or silently narrowing it. Continue other
authorized work whose validity does not depend on the unresolved decision.

## Completion report

At the end of the authorized Stage or task, report concisely the implemented or
reviewed outcome and exact object; changed files and directly affected
responsibilities; tests and other evidence run, what they establish, and the
result; material limitations, unresolved or deferred issues, and effects on
earlier Formal results if any; and confirmation that no separately authorized
repository, release, deployment, or next-Stage action was taken.

Completion means the current authorized target and proportionate evidence are
closed. It does not imply acceptance, Formal status, release, or authorization
to begin the next Stage.

## Primary specification map

- Authority, interpretation, safe outcome, product boundary, lifecycle, and AI
  execution: Issue A Sections 1.4, 1.7-1.8, 3.1-3.6, 4.1-4.6, 5.1-5.7, 6.1-6.7,
  and 7.1-7.8.
- Capability assessment, architecture, execution, data and artifact patterns,
  environment, development, testing, release, and documentation: Issue B
  Chapters 1-9, especially Sections 1.3-1.6, 2.5, 6.3-6.9, 7.2-7.9, 8.2-8.9,
  and 9.3-9.7.
- Optional reusable records: Issue C Chapters 1-10. Templates document
  authorized facts and decisions but do not create authority or requirements.
