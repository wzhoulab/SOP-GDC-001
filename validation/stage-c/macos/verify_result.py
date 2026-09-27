"""Reuse accepted Stage C verifiers with explicit Mac evidence locations.

Additional axis checks compare both full axes to the pinned reference and
reject unequal row counts/widths; no production matrix generator is invoked.
"""
import csv
import importlib.util
import itertools
import json
import re
from pathlib import Path
import sys

stage = Path(sys.argv[1]).resolve()
mode = sys.argv[2]
project = sys.argv[3]
home = stage / 'home-install'
tools = Path(__file__).resolve().parent.parent / 'tools'
name = 'source_spotcheck' if mode == 'spotcheck' else 'verify_project'
spec = importlib.util.spec_from_file_location(name, tools / (name + '.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.BASE = stage
module.HOME = home
module.PUBLIC = home / 'Lab_Project/Public_GDC'
module.EVIDENCE = stage / 'evidence'
module.RELEASE_ROOT = home / '.local/share/SOP-GDC-001/releases/1.1.0'
module.DTT = module.RELEASE_ROOT / 'dtt/macos-arm64/gdc-client'
if mode == 'spotcheck':
    sys.argv = [str(tools / 'source_spotcheck.py'), project]
    raise SystemExit(module.main())

result = module.verify(project)
root = module.PUBLIC / project.replace('-', '_')
reference = module.RELEASE_ROOT / 'resources/gencode_v36_gene_table.tsv'
raw = next((root/'03_expression').glob('*all_samples_all_genes_unstranded_raw_counts.tsv'))
display = next((root/'03_expression').glob('*all_samples_all_genes_log2_fpkm_uq_plus_1.tsv'))
with reference.open() as ref, raw.open() as r, display.open() as d:
    readers = [csv.reader(f, delimiter='\t') for f in [ref,r,d]]
    headers = [next(reader) for reader in readers]
    assert headers[0] == headers[1][:5] == headers[2][:5]
    n = 0
    for rr, a, b in itertools.zip_longest(*readers):
        assert rr is not None and a is not None and b is not None, 'unequal axis lengths'
        assert rr == a[:5] == b[:5], ('reference axis mismatch', n)
        assert len(a) == len(headers[1]) and len(b) == len(headers[2]), ('row width',n)
        n += 1
    assert n == 60660
result['full_reference_axis_rows_exact'] = n
result['both_matrix_lengths_and_widths_exact'] = True
links = re.findall(r'\]\(([^)]+)\)', (root/'README.md').read_text())
assert all((root/link).is_file() for link in links if '://' not in link)
result['readme_local_links_verified'] = len(links)
assert not any(p.name.startswith('.staging') for p in module.PUBLIC.iterdir())
(stage/'evidence').mkdir(exist_ok=True)
(stage/'evidence'/f'{project}-verify.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
assert not result['problems']
