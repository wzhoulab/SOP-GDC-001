# SOP-GDC-001 Stage 4 v0.5.0 final report

## Outcome

Stage 4 was reconstructed from the protected `dev/v0.4.0` source state and
closed locally on a new `dev/v0.5.0` branch. The implementation adds the
product-specific WSL bundle build and manifest-owned local lifecycle while
preserving the accepted scientific and output contract. The recovered
v0.5.0 files were used only as reconstruction material; no recovered Python
candidate was copied over or executed as the implementation.

## Lifecycle safety repair record

The original Stage 4 remote close checkpoint was commit
`2e0097f244d7aa137173cb86ccfaa4c9edff2bdd`. On 2026-08-29, a read-only audit
of the GitHub private repository identified a lifecycle ownership blocker in
that closed implementation: installed-path resolution could follow symlinks,
uninstall did not re-preflight ownership after confirmation, product-root
cleanup traversed unregistered empty directories, and the builder resolved
`--dtt` before enforcing its absolute-path contract. The original Stage 4
PASS was therefore reopened for this bounded v0.5.0 lifecycle safety repair;
the original close commit remains preserved history.

The repair uses lexical installed-owned paths with lstat checks for every
parent component and regular-file leaves, revalidates the installed manifest
and all deletions after confirmation, unlinks only declared paths, and derives
deepest-first cleanup candidates only from owned manifest paths. Rollback and
upgrade cleanup use the same ownership checks. The builder rejects relative
`--dtt` before any resolution and then requires a regular executable with the
pinned hash and exact `2.3` version. No scientific, identity, output, API,
download, or Stage 5 behavior was changed.

## Reconstruction audit

The bounded `forensic_recovery` search found one file named
`SOP_GDC_001_v0.5.0.py`. Its SHA256 is
`48ed30c155bef2f61910e3ab64e16fa806ba67ec0f88bd54bbd006925dc00f77`, matching
the supplied byte-identical candidate. The adjacent README has SHA256
`a1e2c7565ba2df58ccec987da6b4e9891f540894d46a0b07d068dcf51e8827fe`.

The adjacent `.git`, `.gitignore`, `SOP-GDC-001`, and `tests` entries are each
190-byte cachedir signature files with SHA256
`8b55d7cbbc76e617005d85c23c06a52019a10c6a622a0a43287c198b6f6f2100`; they
are unrelated artifacts, not truncated source or tests. No other same-name
candidate or usable Stage 4 test file was found inside that bounded tree.

The separate complete extracted candidate is distinct reconstruction material:
its engine SHA256 is
`53a404a9886f894453850f87c9de716e268bd6d117beb7557bc023d6a0a05c01`, its
README SHA256 is the value above, and its pinned DTT payload SHA256 is
`1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`.
Its manifest, wrappers, lifecycle, legal payload, and bundle layout establish
the intended Stage 4 delivery boundary. The source implementation below was
re-authored from the trusted v0.4.0 tree and those observed intentions.

## Candidate change inventory and disposition

| Candidate change | Frozen-contract assessment | Disposition |
|---|---|---|
| Version 0.4.0 to 0.5.0 and release-root resource lookup | Stage 4 delivery identity; no scientific change | Adopted with a versioned core. |
| Bundle-owned DTT 2.3.0 and GENCODE v36 payload identity | Runtime delivery only; the existing DTT/API and GENCODE scientific rules remain unchanged | Adopted. A validated bundle is manifest-gated to its DTT; the builder requires an external qualified absolute DTT and never downloads it. |
| Root/bundle launcher, installed stable launcher, local install/upgrade/uninstall | Product-specific local lifecycle boundary | Adopted with no-clobber staging, complete checksums, v0.1.0 exact asset validation, and rollback. |
| Release manifest, checksum manifest, version file, license and legacy inventory | Product-owned delivery/control records, not a general schema | Adopted only for this product and release. |
| README claims for TCGA-only, inclusion-first selection, sample UUID authority, submitter column names, all-sample/ALL-gene canonical matrices, raw STAR counts and log2(FPKM-UQ+1) | Consistent with frozen decisions | Retained and regression-tested; no logic changes. |
| Candidate fallback from bundled DTT to environment DTT | Potentially weakens a validated bundle boundary | Not adopted in the bundle path; source-tree direct tests retain only the existing qualified env route when no release manifest exists. |
| Recovered candidate Python, candidate wrappers, binary, archive, or cache files | Not Git/source authority; direct adoption prohibited | Not copied into the repository. The recovered DTT was used only as a pinned, metadata-only builder input in `/tmp`; no GDC data transfer occurred. |
| CPTAC/TARGET, new sample identity or exclusion rules, schema generalization, Broad precedence changes, `--upgrade --from`, network upgrade, Doctor/maintenance, release or deployment behavior | Outside frozen Stage 4 boundary or already accepted behavior | Rejected/deferred. |

## Implemented files

- `SOP_GDC_001_v0.5.0.py`: v0.4.0 core preserved with only version, release-root
  resource lookup, manifest-gated DTT selection, and v0.5.0 help changes.
- `SOP-GDC-001`, `bin/SOP-GDC-001`: extracted-bundle and installed stable
  launchers using `/usr/bin/python3` and `-B`.
- `scripts/build_bundle.py`: product-specific no-download builder that pins
  DTT and GENCODE identities and writes the bundle manifest/checksums.
- `lifecycle/sop_gdc_lifecycle.py`: manifest-owned staging, validation,
  publication, exact v0.1.0 upgrade, no-op/refusal rules, uninstall, and
  rollback control.
- `lifecycle/legacy_v0.1.0_inventory.json` and `licenses/dtt/*`: narrow
  lifecycle identity and DTT legal records.
- `tests/test_stage4_lifecycle.py`: five focused tests for bundle identity,
  tamper/path rejection, install/no-op/uninstall, exact v0.1.0 upgrade, and
  switch rollback. Existing tests were redirected to the v0.5.0 core and
  retained otherwise.
- `README.md`: v0.5.0 bundle/lifecycle Quick Start and unchanged scientific
  contract.

The GENCODE table/provenance bytes and all matrix, sample, annotation,
selection, and output-path implementation were not changed.

## Verification

- Python compile: `python3 -m py_compile` over the v0.5.0 core, lifecycle,
  builder, and both test modules — PASS.
- Shell syntax: `bash -n SOP-GDC-001 bin/SOP-GDC-001` — PASS.
- Direct related and complete suite:
  `python3 -m unittest discover -s tests -p 'test_*.py'` — **38/38 PASS**.
- Focused lifecycle safety suite — **12/12 PASS**, covering relative-DTT
  refusal, absolute qualified-DTT acceptance, leaf and parent symlink refusal,
  confirmation-time replacement, owned-parent cleanup, unknown file/directory
  preservation, exact v0.1.0 upgrade, bundle protections, and switch rollback.
- `git diff --check` — PASS.
- Real pinned DTT metadata-only bundle build and lifecycle validation — PASS;
  binary SHA256
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`, version
  `2.3`, upstream archive SHA256
  `5805635e5551962280589f5a59d047bde93b380c653de2b9b62460e7336c8189`, 15
  declared payload files, core `SOP-GDC-001 0.5.0`, and the pinned GENCODE
  checksums validated. The generated bundle was kept out of the repository
  under `/tmp`.
- The scientific core remained SHA256
  `cbb999aeb694037de594c2a9e07babd9bed2bf6c1dd46155d0307abddb6a0c15`; the
  GENCODE table and provenance remained SHA256
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355` and
  `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`.
- No GDC `/data` request, expression download, formal result write, or
  deployment was performed.

## Baseline and protected identities

The local baseline before implementation was exact:

```text
parent / origin/dev/v0.4.0 = 7a70265de064db1b760e3385f91f16703626c729
parent tree                 = 4788a11c82047e33de812a7f7273fa18a954b82f
origin/main                 = a0858da81ac42178026fce2f8b1df36cea8fe223
v0.1.0 annotated tag        = 3fd77f2c8c3c703423dfa38501f1f92430c747dc
v0.1.0^{}                   = a0858da81ac42178026fce2f8b1df36cea8fe223
main tree                   = 5ad3d2a6f54f724c11271d68dd4dc3a00395dc63
```

At repair entry, `origin/dev/v0.5.0` matched the original close commit above,
`origin/dev/v0.4.0` remained the protected parent, and no local v0.6.0 ref
existed. The repair is a normal local child of the v0.5.0 close commit; its
final `HEAD` and `HEAD^{tree}` are recorded by the close commit at handoff.

`origin/main` was initially absent only because the recovery bundle was
single-branch. After verifying the Stage 3 checkpoint, the one authorized
metadata operation `RECOVERY_LOCAL_REMOTE_TRACKING_REF_REPAIR` created
`refs/remotes/origin/main` with old-value-empty protection. No commit, tree,
tag, working tree, or remote was changed; `git fsck --full --strict` passed.

Protected rechecks matched:

```text
installed launcher              930174ab13f12d01d68e35ae769dca7a09d23a9838132f59a5c2dc04dba8fe94
installed v0.1.0 core            13b5eebf271f0450f98bc0f7fa7008160a7df5e2921073a89e0d02ddf9a3edbc
formal TCGA_LAML/SUCCESS        5c3d275f360740e1d6e86fc27d7151bdcc4a7c2d705e082edbe7171ca2e1948b
formal TCGA_LAML/run_manifest   57ea6f9e63ba81e85c78561e07a5cebe7bd1d2429030f7695e3083af001f84e8
```

The installed v0.1.0 launcher and core remain byte-identical to their
`origin/main` counterparts. No push, PR, merge, tag, release, deployment, or
formal main/result modification occurred. Stage 5 was not entered.

The original close commit remains `2e0097f244d7aa137173cb86ccfaa4c9edff2bdd`.
The repair close commit and final tree are the `HEAD` and `HEAD^{tree}` of the
local `dev/v0.5.0` branch at handoff; this report is included in that close
commit. Its parent is the original close commit, whose parent remains the
protected v0.4.0 commit above.

The evidence-format correction makes `reports/stage4/checksums.sha256` a
machine-verifiable manifest containing only tracked repository-relative paths;
the manifest excludes itself. Protected and reconstruction identities are
instead retained with their classes and verification sources in
`reports/stage4/evidence-index.txt`. The final command
`sha256sum --check --strict reports/stage4/checksums.sha256` passed. The repair
close changes only the lifecycle safety implementation, its direct tests, and
the corresponding evidence; source scientific logic, tests outside the direct
repair scope, scientific contract, and formal results are unchanged.
