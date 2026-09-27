# Stage C native macOS arm64 validation

Execution date: 2026-09-27. Scope: Issue #3, WSL acceptance 5858086239,
handoff 5858158688, and the owner's Mac continuation instruction.
This is execution evidence for reviewer acceptance, not self-acceptance,
a release, or a Current Formal designation. v1.0.0 remains Current Formal.

## Object and isolation

- Fetched `work/v1.1.0-stage-c` at full remote/local SHA
  `c5cbb2bde4dadc062e0af2b614d91410b59bbe44`, with accepted WSL commit
  `0977cf0ddd1d38e481859c6551375b69fe8b27de` verified as an ancestor.
  The checkout was clean before this work. The final evidence commit is the
  commit containing this report; the Issue handoff supplies its full SHA.
- Used a separate detached build checkout at
  `ee435c7850ba96612ad6f152965fc7f6f809b95c`. The working Stage branch was not
  reset. Its existing differences from the build source were validation-only.
- Rebuilt with the unchanged `python3 scripts/build_bundle.py --output ...
  --dtt-wsl2-x86-64 ... --dtt-macos-arm64 ...`, using the documented official
  DTT 2.3 URLs. Both upstream ZIP SHA-256/MD5 values, nested ZIP/binary SHA-256
  values, and committed GENCODE v36 table/provenance identities match the
  pinned records. The Mac binary is Mach-O arm64 and actually reports `2.3`.
- Archive SHA-256 **exactly equals the accepted candidate**:
  `cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6`.
  Sidecar, all 19 internal checksum entries, format-2 release manifest,
  exact 20-file inventory, and modes verified before installation.
  RELEASE_MANIFEST SHA-256:
  `86afd8549a416bc1dac6d454d1480e4d4bcc3fdc419c1176556cd4cf39088344`.
- Native Darwin arm64, macOS 15.7.7 / 24G720, kernel 24.6.0;
  Python 3.12.4 arm64, zlib 1.2.13. No interpreter replacement, shell-profile
  edit, Gatekeeper change, platform spoofing or hidden dependency repair.
- Persistent `<MAC_STAGE_ROOT>` is the shared development workspace's
  `_validation/SOP-GDC-001/stage-c-mac/`. `home-install` retains the valid
  v1.1.0 installation and result; separate `home-upgrade` exercised migration
  and was uninstalled using the product. The normal user Home installation
  and data were never used or modified. Published paths are normalized;
  original transcripts and authoritative results remain in this stage space.

See [build identities](results/build-inputs.json),
[independent identity/list checks](results/identity-list.json), and the
timestamped [command records](commands/).

## Actual lifecycle and interaction

| Responsibility | Native installed/bundle observation |
| --- | --- |
| Fresh install | `Installed: SOP-GDC-001 1.1.0`; version correct; Doctor PASS; all 18 installed manifest entries verified |
| Platform dispatch | Doctor reports native arm64, Rosetta state 0, Mac DTT hash/version; foreign WSL binary explicitly NOT_EXECUTED_FOREIGN_PAYLOAD |
| First upgrade | Authentic Formal v1.0.0 archive `89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869`, sidecar verified; fresh second Home; `Upgraded: ... 1.0.0 -> 1.1.0`; predecessor retained |
| Same archive | ALREADY_CURRENT; installed hashes/modes unchanged |
| Identity conflict | Test-only same-version README mutation with coherent internal/external checksums refused; installation unchanged |
| Older archive | Authentic v1.0.0 refused as older; installation unchanged |
| Failure protection | Wrong sidecar refused; installed hashes/modes unchanged; generic switch/validation recovery tests also passed |
| Rollback/reactivation | 1.1.0 -> 1.0.0, version observed; exact supplied 1.1.0 reactivated; full installation snapshot restored |
| Uninstall | N cancels without change; Y removes owned installation/launcher; unrelated Lab_Project sentinel preserved throughout |
| Home boundary | Help/version/Doctor work from Home; all three refuse non-Home with exit 2 |
| Menus | Numbered All samples/All selections, immediate scope echo, invalid scope/gene/confirmation retry, Q and EOF cancellation observed |
| Cancellation | Exit 3, explicit cancellation and no-expression-download messages, no `[FAIL]`; cancelled DLBC leaves no project tree |
| Complete protection | Reinvocation of CHOL returns COMPLETE_REFUSE, exit 3; every retained result file SHA unchanged |
| Official list | 33 project IDs **and names** match current official API exactly, release 46.0; aligned columns verified |

The first migration Doctor ran under the restricted execution sandbox and
reported `native arm64 inferred; sysctl unavailable`; the independent direct
installation Doctor outside that restriction observed Rosetta state 0.
This is recorded as an execution-environment distinction, not a product defect.
No native claims are based on the mocked unit-test platform/DTT fixtures.

## Real project and scientific deliverables

TCGA-CHOL was chosen as an allowed small complete workflow. Preflight reported
44 selected source files and 185,940,909 source bytes; about 46 GiB disk was
available before execution. This byte count is neither matrix size nor
measured network traffic. Installed command, cwd `home-install`, input
`1\n1\nP\n` (All samples + All + Proceed), no production helper invocation.

- Execution: 2026-09-27T17:43:27.457040Z to 17:45:57.387389Z,
  149.934 seconds; captured process exit 0.
- Actual release 46.0 (2026-08-10), run
  `20260927T174327Z_1126b21a`; **COMPLETE 44/44**, failed 0.
- Retained result:
  `<MAC_STAGE_ROOT>/home-install/Lab_Project/Public_GDC/TCGA_CHOL/`.
  The Mac `dtt_backend` record identifies the installed
  `releases/1.1.0/dtt/macos-arm64/gdc-client`; recorded DTT attempts and
  source verification demonstrate real transfer, not a WSL result copy.
- Run manifest SHA-256:
  `819a6e4880a447bf7be70d42a9e6030da4970e6b2d195a928842d7bd7d4e385d`;
  artifact inventory SHA-256:
  `71685e00a903bc99e2a72d1d23e065ef842965f4800f3a1c9d80565797a25531`.
- All 16 inventory entries match size/hash; all 10 validation checks PASS;
  selected file/sample identities one-to-one, eligible and project-consistent;
  delivered sample set equals the planned set and canonical columns.
- Exactly one canonical raw/display pair, each 60,660 rows × 44 samples plus
  the five identity columns. Both full gene axes match the pinned v36 table
  exactly; row counts/widths and raw/display axes agree, sample headers are
  unique and byte-sorted, and no STAR technical rows or duplicate derived
  pair exists. No staging/result residue was substituted for publication.
- Reused the accepted Stage C project verifier (600 sampled positions for
  NA/zero/nonnegative-count semantics) plus independent full reference-axis,
  unequal-length and row-width checks. Zero reported problems.
- Reused the accepted independent source comparator with Mac paths only:
  two selected source files reacquired by the installed Mac DTT, original
  MD5/size checked, seed 20260926, 12 deterministic positions per file.
  **24 gene/sample positions / 48 scalar comparisons, zero mismatches**,
  exact raw string and `.12g` display comparison; no tolerance. This is
  proportionate sampled source-value evidence, not exhaustive cell validation.
- Actual [Run README](results/Run_README.txt) inspected: seven sections,
  two-sentence Methods, true release/44-of-44/default selection, raw vs
  log2(FPKM-UQ+1) meaning and limitations. All three local links resolve in
  the retained result tree. No machine-record burden was added.
- Actual terminal includes metadata, transfer, verification, matrices and
  publication stages; one `Downloaded: 44/44 samples` and final SUCCESS with
  the result path. Larger 50-sample milestones are covered by inherited WSL
  observations and focused tests, not claimed from this 44-sample run.

See [coverage](coverage.tsv), [verification](results/TCGA-CHOL-verify.json),
[source comparison](results/spotcheck/TCGA-CHOL.json),
[actual command](commands/CHOL-all.log), and
[product event log](results/product-run.log).

## Corrections, regressions and evidence inheritance

No product payload defect or change was needed. One existing test-harness
defect was exposed by ordinary Python test discovery: direct bundle imports
created `__pycache__`, causing four failures and one error in manifest/no-clobber
tests. Real launchers already use `python -B`. The unchanged suite passed
86/86 under `-B`, isolating the cause. `tests/test_stage5_lifecycle.py` now
temporarily disables bytecode for that fixture class and restores the prior
policy afterward. Ordinary `python3 -m unittest discover -s tests -p
'test_*.py'` then passed **86/86**. Original failures and both successful
conclusions are retained in [tests](tests/). No inventory rules were weakened.

The new stage-only official-list comparator initially treated the API's
structured release field as a string. It was corrected to major/minor from
the actual API; independent list/identity checks then passed. An initial
internal-checksum command used the archive parent directory and found no
SHA256SUMS; rerunning in the extracted bundle verified every entry before
installation. Anonymous Formal asset acquisition returned 404; the existing
configured GitHub credential route retrieved the exact identified assets,
without publishing or persisting credentials. These are evaluator/acquisition
observations, not candidate changes.

This commit changes tests and validation material only. The accepted exact
archive, engine, lifecycle, DTT/reference and scientific behavior remain
unchanged. Inherit accepted WSL evidence at
`0977cf0ddd1d38e481859c6551375b69fe8b27de`: 33/33 official projects,
11,239 delivered samples, release 46.0, 792 sampled positions / 1,584 scalar
comparisons with zero mismatches, and accepted Stage B unaffected behavior.
Do not sum the Mac CHOL samples into that WSL denominator or describe the
WSL runs as fresh Mac execution. No additional WSL scientific revalidation
is required by this test/evidence-only change; no full scan was repeated.

## Reproduction and remaining boundary

Stage helpers accept the persistent stage directory explicitly. The command
recorder executes actual commands with process-local HOME isolation and logs
the exact input, command, start/end and exit. Lifecycle fixtures are clearly
test-only and are never accepted/installed candidates. Run `verify_result.py
<stage> verify TCGA-CHOL` and `verify_result.py <stage> spotcheck TCGA-CHOL`
to repeat the recorded result checks; the latter reacquires only two files.
`retain_evidence.py` normalizes personal stage paths without changing source
artifacts or their recorded hashes. `checksums.sha256` covers retained files.

The requested available-platform execution scope is complete and submitted
for independent review; reviewer acceptance remains outstanding. No unresolved
Mac execution failure or payload change requires a WSL follow-up. Mac evidence
is one real small-project workflow on the recorded host, not a Mac full-TCGA
scan or broader platform claim. The valid isolated installation and COMPLETE
result remain available. Issue #3 stays open. No main/other-branch push, merge,
tag, Release/assets, Current Formal change or next-stage action is authorized
or performed by this handoff.
