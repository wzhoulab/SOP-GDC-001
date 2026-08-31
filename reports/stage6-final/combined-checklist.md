# SOP-GDC-001 Stage 6 combined checklist

- [x] Mac accepted source/candidate identity retained.
- [x] New WSL handoff bundle and advertised refs verified.
- [x] S6-TESTPORT-02 is test-only and product-member intersection is empty.
- [x] Source suite: 61/61 PASS.
- [x] WSL2 x86_64 and `/usr/bin/python3` Python 3.14.4 preflight PASS.
- [x] Candidate archive size/SHA, 29 members, manifest v2 and internal checksums PASS.
- [x] WSL DTT selected and version 2.3; foreign Mac DTT not executed.
- [x] Isolated lifecycle, Doctor, protection and user-data preservation PASS.
- [x] Public GDC metadata preflight PASS; transfer estimate below 5 GiB.
- [x] TCGA_LAML production-like result COMPLETE.
- [x] Scientific fingerprints and canonical raw SHA exact MATCH Mac.
- [x] COMPLETE_REFUSE exit 3 has no network or mutation.
- [x] Maintain is `NO_REVISION_NEEDED`; PARTIAL/resume/supersede evidence PASS.
- [x] Formal v0.1.0 and formal TCGA_LAML remain unchanged.
- [x] No pull, merge, rebase, push, tag, release, deployment or origin change.
- [x] Remote checkpoint remains pending because remote ls-remote has an
  EXPECTED METADATA GAP from WSL DNS.

Final status:

`STAGE 6 LOCAL QUALIFICATION PASS`

`REMOTE CHECKPOINT PENDING`
