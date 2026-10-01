# Native macOS Stage C continuation — in progress

Owner authorization: [Issue #7 comment 5920190324](https://github.com/wzhoulab/SOP-GDC-001/issues/7#issuecomment-5920190324).
The WSL continuation and its acceptance are comments 5920129906 and 5920156470.
This record does not claim Mac qualification or Stage C acceptance.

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

## Required transfer and remaining evidence

The frozen final v1.2.0 candidate archive/sidecar and WSL-qualified CHOL tree
were not found in the local Downloads, attachments, or workspace validation
storage. The user has been asked for a shared/transfer location. No candidate
was rebuilt or substituted and no CHOL acquisition was started.

Required inputs:

- `SOP-GDC-001-v1.2.0.tar.gz`, SHA-256
  `df316ec779627cadb8baa9bbc28f5efa7d1e72a039c514fa7e44efbc428a0230`,
  with its sidecar.
- Byte-identical accepted WSL TCGA-CHOL tree from the recorded Stage C result
  location, plus a WSL all-file hash manifest or equivalent recorded hashes.
  Committed WSL canonical anchors: raw
  `8ed0517840c5fb9fe2800010cca29d64a1aba14b8196631e39c8a962984ad37d`,
  display `4a466559377dd9e29e3b83c4063f010ef05d29a0c1f0013de86187cbaeb0318c`,
  core run `20260930T193736Z_5948caa4`, COMPLETE 44/44. These anchors alone do
  not establish byte identity of the entire transferred tree.

After exact transfer verification: verify candidate payload; native v1.2.0
install/version/Doctor/status; actual v1.1.0 upgrade/rollback/reactivation;
record CHOL pre-mutation baseline; inspect existing derived selections;
publish a genuinely new selection through installed CORE_REUSE; audit exact
canonical subsets/order and zero network/DTT/expression acquisition; prove
repeat no-op and user-path behavior; qualify isolated uninstall and retention.

No Mac completion, final handoff, or acceptance is claimed. Everyday
installation/result trees were not used or modified; no product defect was
identified in the independent checks. No Stage D, merge, tag, Release,
Current Formal change, or Issue closure was performed.
