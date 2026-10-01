## SOP-GDC-001 v1.2.1

v1.2.1 is a maintenance release for the accepted v1.2.0 product. It preserves
the v1.2.0 scientific, selection, matrix, subtype, lifecycle, and platform
contract.

### Maintenance corrections

- **Publication interruption recovery.** A catchable `Ctrl+C` during
  accepted-tree publication no longer leaves the accepted project absent from
  its formal path: recovery restores the pre-publication accepted generation
  from the filesystem state actually present, and the command still reports the
  interruption instead of success. Ordinary exception rollback and the shared
  `PARTIAL` repair publication path are unchanged.
- **Same-project publication serialization.** Publication of one project is
  serialized with publication of that same project only. A candidate built from
  an older accepted generation refuses cleanly after a newer generation has been
  published, preserving the newer generation and its cumulative artifacts;
  unrelated TCGA projects are not serialized against each other.
- **Cumulative Run README.** The researcher-facing Run README distinguishes what
  the latest request added from what the accepted result tree contains, so
  earlier accepted subtype systems stay discoverable from the same entry point.
  The seven-section format and the three-sentence Methods limit are preserved,
  and `08_manifest` plus the assignment records remain the machine authority.
- **Identity wording.** `canonical_core_run_id` and the current accepted
  generation are displayed as distinct facts in reuse preflight, reports, the
  Run README, logs, and result output.

### Install or upgrade

Use `SOP-GDC-001-v1.2.1.tar.gz` and its matching `.sha256` sidecar from this
Release, not GitHub's generated source archives. Verify the sidecar before
extracting and running `./SOP-GDC-001 --install`.

From installed v1.2.0 or v1.1.0, run the installed command from HOME:

```bash
SOP-GDC-001 --upgrade --from <absolute-path-to-SOP-GDC-001-v1.2.1.tar.gz>
SOP-GDC-001 --version
SOP-GDC-001 --doctor
SOP-GDC-001 --status
```

The verified predecessor is retained for rollback; project data is preserved.
Accepted v1.1.0 and v1.2.0 COMPLETE results remain compatible with local reuse.
PARTIAL results must follow their repair path before additive publication.

### Verified archive

`SOP-GDC-001-v1.2.1.tar.gz`
SHA-256: `e3a140a2aa4feacc6e32114023ca4a1ec8098740a29a2e539840eaeb286d0101`

The matching `.sha256` sidecar carries the same digest. The archive was built
deterministically from the frozen release source; two independent builds
produced byte-identical output.

### Qualification and limits

Supported profiles remain WSL2 x86_64 and native macOS arm64 (macOS >=14),
Python >=3.11, with bundle-owned DTT 2.3 and GENCODE v36. Rosetta/Intel macOS
and native Linux are unsupported.

The v1.2.1 maintenance behavior was qualified by focused tests on both supported
platforms at the accepted implementation: 123/123 on WSL2 x86_64 and 123/123 on
native macOS arm64, covering interruption recovery, per-project publication
serialization and stale-candidate refusal, the shared repair publication path,
the cumulative Run README, and core/current-generation identity wording.
Inherited v1.2.0 Stage C/D scientific, acquisition, canonical, subtype, DTT,
GENCODE, and lifecycle evidence remains applicable because those responsibilities
did not change. No expression data or published annotation was reacquired for
this release.

Recovery covers catchable interruption only: uncatchable `SIGKILL`, host power
loss, and arbitrary filesystem crash consistency are outside the claim. The
byte-identical no-op correctness contract is preserved; temporary copy/rebuild
performance optimization remains deferred.

Historical v1.2.0, v1.1.0, and v1.0.0 identities and assets remain unchanged.
v1.2.1 is the Current Formal release.
