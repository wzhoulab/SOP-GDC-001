# Native macOS Stage C qualification — completed execution, pending review

Owner authorization: [Issue #7 comment 5920190324](https://github.com/wzhoulab/SOP-GDC-001/issues/7#issuecomment-5920190324).
The WSL continuation and its acceptance are comments 5920129906 and 5920156470.
The CHOL reconstruction amendment is comment 5923633922; the deterministic
candidate reconstruction amendment is comment 5923708542, also directly
authorized by the user.
This record reports completed native execution, not reviewer acceptance or
Formal status.

## Source and environment

The clean starting evidence tip was `b4659ff4e3ff7049d211e4ffad5b8a97c4139f9e`
on `work/v1.2.0-stage-c`; remote `main` was read back as
`f1206efe321490265479bf3841d46d3f875bf182`. Final product source remains
`83a9611382283575f640856d3c0e1d34215e5dbf`. Product payload paths have no diff
from that source. Engine SHA-256 is
`3a756313e0688df4ec2bb0824904ccd6d00d35aec09993f72bafc63c9a5306f0`.

Native profile: macOS 15.7.7 / 24G720, Apple M1 / MacBookAir10,1, arm64,
`sysctl.proc_translated = 0`, effective `/opt/anaconda3/bin/python3` 3.12.4
with arm64 runtime and Mach-O arm64 executable. Exact normalized validation
Homes and the restricted qualification PATH are in `PLATFORM_IDENTITY.txt`.

## Established independent evidence

- `reuse-tests.txt`: `python3 tests/test_stage_b_reuse.py`, **13/13 PASS**.
  Covers dispatch, local additive publication, canonical preservation,
  byte-identical no-op, refusals, atomic rollback, and safe cancellation.
- `subtype-tests.txt`: `python3 tests/test_stage_b_subtype.py`, **11/11 PASS**.
  The final source has 11 tests, superseding the checklist's historical
  nine-test count. Includes native non-BRCA gating, same-system additional
  gene type, assignment reuse, generated folder README handling, controlled
  parsing/classification, Run README, and researcher-facing `All`.
- `live-annotation.json`: actual final product acquisition/parser on native
  Python. Acquisition verified inner `mmc2.xlsx` SHA-256
  `a14aafe4acc0700d4d0a40032904380988ba266b3d226ee8e8540df0cc8d623f`
  before parser consumption; expected sheet and all required headers accepted;
  **1198 records** parsed. The temporary directory was removed after parsing;
  no workbook was published into a result tree. The diagnostic is
  `check_live_annotation.py`; it disables bytecode writing and uses the actual
  final source functions. Outer archive identity is recorded as non-authoritative.
- `formal-acquisition.txt`: exact actual v1.1.0 GitHub Release archive/sidecar,
  asset IDs 593539010 / 593539014, acquired via the established project Git
  credential route without persisting credentials. Archive SHA-256:
  `7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f`;
  sidecar SHA-256:
  `b52ce441f177986046efdcabe94a08051d46653616cdaf6faf43a27eb038d3a6`.
  Sidecar verification and all 19 internal `SHA256SUMS` entries passed before
  isolated installation. GENCODE v36 has 60,660 data rows and table SHA-256
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`.
  Native DTT 2.3 payload SHA-256 is
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`.
- `formal-installed.txt`: supported native isolated v1.1.0 installation
  succeeded; `--version = SOP-GDC-001 1.1.0`, `DOCTOR: PASS`,
  `--status = active 1.1.0 / macos-arm64 / HEALTHY`. The installed Doctor's
  restricted-sandbox sysctl observation was unavailable; a separate permitted
  platform observation established native process translation state 0.

Tests ran with `PYTHONDONTWRITEBYTECODE=1` to preserve the release inventory
when validation imports product modules. Anonymous Release acquisition
returned 404; the established authenticated route succeeded. An internal
checksum command initially used the archive parent rather than bundle root;
the corrected bundle-root check passed before installation. These are
environment/evaluator observations; product bytes were not changed.

## Final candidate and installed lifecycle

The transfer paths were unavailable. Under the explicit reconstruction
authorization, the existing `scripts/build_bundle.py` was executed from a clean
isolated checkout at exact source `83a9611382283575f640856d3c0e1d34215e5dbf`.
Both DTT inputs came from the verified actual Formal bundle. The native build
reproduced **exactly**
`df316ec779627cadb8baa9bbc28f5efa7d1e72a039c514fa7e44efbc428a0230`.
No manual archive construction, product change, or new candidate identity was
needed. Sidecar, all 19 internal checksums, manifest/platform/version/runtime,
GENCODE table hash and 60,660 data rows passed. See `candidate-reconstruction.txt`.

`home-native`: supported install PASS, version 1.2.0, Doctor PASS,
status HEALTHY / macos-arm64. `home-lifecycle`: actual Formal 1.1.0 installation
was followed by installed `--upgrade --from <reconstructed archive>`;
upgrade to 1.2.0 PASS, retained 1.1.0, Doctor PASS, HEALTHY. Rollback returned
1.1.0, Doctor PASS, both releases retained. Rollback status accurately reported
`LEGACY_ACTIVE_PLATFORM_SUPPORT_NOT_ASSERTED` (not an invented HEALTHY claim).
Re-upgrade reactivated identical 1.2.0, Doctor PASS / HEALTHY. Uninstall `N`
cancelled without changes; subsequent `Y` removed only the isolated product
installation. Unrelated and Lab_Project sentinel contents survived exactly;
the independent real CHOL tree in `home-native` remained byte-identical.
See `lifecycle-qualification.txt` and uninstall terminal excerpts.

## macOS Stage C qualification reconstruction

This is a **new macOS Stage C qualification reconstruction**, not the
historical WSL accepted tree. Normal installed-product acquisition selected
TCGA-CHOL / All samples / All on GDC release **46.0** (2026-08-10).
Acquisition start/end: **2026-10-01T02:50:04Z / 02:53:25Z**.
Fresh run and stable core: **20261001T025004Z_2738c517**.
Planned/delivered: **44/44**, failures 0, status **COMPLETE**.
Canonical matrices have 60,660 rows and 44 unique delivered sample columns in
byte order. No duplicate default derived pair or subtype output was created.

- Canonical raw SHA256:
  `8ed0517840c5fb9fe2800010cca29d64a1aba14b8196631e39c8a962984ad37d`
- Canonical display SHA256:
  `4a466559377dd9e29e3b83c4063f010ef05d29a0c1f0013de86187cbaeb0318c`
- Fresh manifest SHA256:
  `8b722d947e3f2694f3168510f7d5284eaa97136d724fa9fa44eb3ba0602c43d7`
- Fresh inventory SHA256:
  `93f168eca57b2bed5082369898dd733a185f2dc069aea37bb90e11cdef28c882`
- Fresh SUCCESS SHA256:
  `774d39801ff80eb1962e7efe85bfc1efab0e4d914f03707aa74ea8ed1341a066`

Equal canonical bytes to recorded WSL anchors do not make this the same tree:
run, acquisition, manifest, inventory and SUCCESS identities are new.
Fresh audit and 18-file baseline: `chol-fresh-audit.json`,
`chol-fresh-snapshot.json`, `chol-fresh-terminal.txt`.

## CORE_REUSE, derived publication, no-op and user paths

Installed command locally verified COMPLETE and entered CORE_REUSE. The new
request was **All tumors + protein_coding** (35 samples × 19,962 genes).
Both derived matrices passed independent full-row/value/axis/subset auditing.
New accepted generation: **20261001T025426Z_c180785d**. Stable canonical core
remained **20261001T025004Z_2738c517**, with both canonical hashes unchanged.
All 11 prior source/metadata/annotation/canonical files stayed byte-identical;
only the seven normal generation authority/check/report records changed and
the two new derived artifacts were added. Published authority verification PASS.

Reuse and repeat ran through the unmodified installed entry under macOS
`sandbox-exec` policy `(version 1)(allow default)(deny network*)` plus
`(deny process-exec (literal <installed native DTT path>))`.
Negative controls confirmed network errno 1 and DTT exit 71 / Operation not
permitted. Real publication and repeat succeeded nonetheless: no network,
no DTT, expression downloads **0**, annotation acquisitions **0**.
This is a per-process qualification restriction, not a product or system change.

Exact repeat reported already available, exit 0; **all 20 file paths/hashes**,
manifest, inventory, SUCCESS and generation identity were byte-identical.
Accepted generation authority hashes (also identical after cancellation):
manifest `87de5b3ed7ff4cfdff00cba18da2019e55a1fe8821c558f515988bfc7990a1ba`;
inventory `81d9db93e24e30948bafcd1d9da55331de15dad88157f09986dd7050c667cfbd`;
SUCCESS `c5472477e2db7850385a17e1aa11fa1cf579d61ff05ac8c6c3af96d194b0c423`.

Observed menus use `All`, no Clinical/PAM50 selection is offered for CHOL,
local reuse/download-0 wording is present, and `Q` safely returns
STOPPED_FOR_REVIEW / exit 3 with no FAIL and no result-tree byte change.
Run README has all seven sections, two Methods sentences, and no inappropriate
subtype processing claim. The terminal's `Accepted core run` label displays
the current accepted generation after publication; the distinct stable core
identity was checked against the manifest rather than inferred from that label.

Evidence: `chol-derived-audit.json`, `chol-derived-snapshot.json`,
`chol-noop-audit.json`, `chol-noop-snapshot.json`, terminal excerpts and
`snapshot_reconstruction.py`. An initial ad-hoc retention comparator omitted
the normal `validation_checks.tsv` generation update; the evaluator expectation
was corrected, and the exact retention comparison then passed. No product
change or weakened scientific assertion was made.

## Final evidence, retention and boundaries

At exact accepted source the native focused suites were rerun: **13/13 reuse**
(47.779 s) and **11/11 subtype** (47.366 s), both PASS. Live actual final-source
annotation acquisition/hash/parser was rerun: pinned inner SHA verified before
parsing, 1198 records, transient cleanup, no published XLSX. The outer archive
hash changed as expected for non-authoritative repackaging; see
`live-annotation.json`.

Retained local qualification root (personal prefix normalized):
`<workspace>/_validation/SOP-GDC-001/stage-c-v120-mac/`.
Reconstructed candidate is in `reconstructed-candidate/`; exact-source build
checkout in `reconstruction-build-source/`; real reconstruction tree in
`home-native/Lab_Project/Public_GDC/TCGA_CHOL/`. Full local terminal records and
cancel snapshot are retained there. No archives, matrices, source downloads,
workbooks or credentials are committed.

Native execution scope is finished, pending reviewer acceptance. No claim is
made that this reconstructed tree replaces unavailable historical WSL evidence.
Accepted WSL BRCA full-universe evidence and v1.1.0 33/33 acquisition evidence
remain inherited: product bytes and those scientific responsibilities were not
changed. No second BRCA acquisition or 33-project rerun occurred.
Everyday installations/results, main, tags, Release/assets and Current Formal
remain untouched. Issue #7 stays open; no self-acceptance or Stage D action.
