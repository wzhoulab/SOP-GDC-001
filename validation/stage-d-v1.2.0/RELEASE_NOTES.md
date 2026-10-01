## SOP-GDC-001 v1.2.0

An accepted COMPLETE canonical core can now supply additional local sample-scope
and gene-type outputs through CORE_REUSE. Ordinary derived reuse does not
reacquire expression data or invoke DTT; existing identical selections are
byte-identical no-ops. The researcher-facing all-gene option is `All`.

The TCGA-BRCA subtype pilot adds two separate systems: Clinical receptor and
published PAM50. Both publish only eligible Primary Tumor columns, including
explicit Unclassified outputs. PAM50 uses the frozen published annotation
(Thennavan et al., Cell Genomics 2021, Data S1), not a recalculation from the
current canonical expression matrix. A first subtype request may fetch the
pinned annotation; later requests reuse the accepted assignment record.

### Install or upgrade

Use `SOP-GDC-001-v1.2.0.tar.gz` and its matching `.sha256` sidecar from this
Release, not GitHub's generated source archives. Verify the sidecar before
extracting and running `./SOP-GDC-001 --install`.

From installed v1.1.0, run the installed command from HOME:

```bash
SOP-GDC-001 --upgrade --from <absolute-path-to-SOP-GDC-001-v1.2.0.tar.gz>
SOP-GDC-001 --version
SOP-GDC-001 --doctor
SOP-GDC-001 --status
```

The verified v1.1.0 predecessor is retained for rollback; project data is
preserved. Accepted v1.1.0 COMPLETE results remain compatible with local reuse.
PARTIAL results must follow their repair path before additive publication.

### Qualification and limits

Supported profiles remain WSL2 x86_64 and native macOS arm64 (macOS >=14),
Python >=3.11, with bundle-owned DTT 2.3 and GENCODE v36. Rosetta/Intel macOS
and native Linux are unsupported.

Qualification inherits the untouched v1.1.0 WSL 33/33 TCGA coverage and accepted
v1.2.0 Stage C release-46 BRCA reconstruction, compatibility, real reuse,
both subtype systems' publication/reuse/no-op, and full 1106-Primary-Tumor
audit. Native macOS qualification covers install/upgrade/rollback, fresh CHOL,
COMPLETE/reuse/derived/no-op, focused tests and annotation verification.
Stage D verifies the final package and actual Release consumer route.

The product remains single-project, TCGA-only, open harmonized STAR-Counts
delivery. Subtypes are a BRCA-only pilot and not interchangeable classifications;
no new subtype inference, normalization, batch correction or downstream analysis
is provided. First acquisition requires GDC access; first subtype publication
requires the pinned annotation source. Historical v1.0.0/v1.1.0 identities and
assets remain unchanged.
