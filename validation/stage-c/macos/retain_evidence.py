"""Retain bounded, path-normalized Mac evidence; leave result authority in place."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

stage = Path(sys.argv[1]).resolve()
out = Path(__file__).resolve().parent
repo = out.parents[2]
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def retain(name, text):
    text = text.replace(str(stage), '<MAC_STAGE_ROOT>').replace(str(repo), '<STAGE_SOURCE>')
    text = re.sub(r'/var/folders/[^\s\"\']+', '<TEMP_PATH>', text)
    target = out/name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)

for p in sorted((stage/'logs').glob('*')):
    retain('commands/'+p.name, p.read_text())
for p in sorted((stage/'evidence').rglob('*.json')):
    retain('results/'+str(p.relative_to(stage/'evidence')),p.read_text())
for name in ['offline-tests.log','offline-tests-no-bytecode.log','offline-tests-fixed.log']:
    text = (stage/name).read_text()
    # Keep failure diagnostics (first attempt) and exact suite conclusions,
    # not all routine fixture chatter.
    marker = text.find('======================================================================')
    if marker >= 0:
        text = text[marker:]
    else:
        text = '\n'.join(text.splitlines()[-12:])+'\n'
    retain('tests/'+name,text)
result = stage/'home-install/Lab_Project/Public_GDC/TCGA_CHOL'
retain('results/Run_README.txt',(result/'README.md').read_text())
retain('results/validation_checks.tsv',(result/'08_manifest/validation_checks.tsv').read_text())
retain('results/product-run.log',(result/'07_logs/TCGA_CHOL_run.log').read_text())
paths = [stage/'candidate/SOP-GDC-001-v1.1.0.tar.gz',stage/'candidate/SOP-GDC-001-v1.1.0.tar.gz.sha256',
         stage/'formal/SOP-GDC-001-v1.0.0.tar.gz',stage/'formal/SOP-GDC-001-v1.0.0.tar.gz.sha256',
         stage/'inputs/macos.zip',stage/'inputs/wsl.zip',
         stage/'inputs/macos/gdc-client_2.3_OSX_x64.zip',stage/'inputs/wsl/gdc-client_2.3_Ubuntu_x64.zip',
         stage/'inputs/macos/gdc-client',stage/'inputs/wsl/gdc-client',
         stage/'build-source/resources/gencode_v36_gene_table.tsv',stage/'build-source/resources/gencode_v36_provenance.json']
record = {'build_source':subprocess.check_output(['git','rev-parse','HEAD'],cwd=stage/'build-source',text=True).strip(),
          'host':subprocess.check_output(['uname','-sm'],text=True).strip(),
          'macos':subprocess.check_output(['sw_vers'],text=True).strip(),
          'files':{str(p.relative_to(stage)):{'sha256':digest(p),'bytes':p.stat().st_size} for p in paths}}
retain('results/build-inputs.json',json.dumps(record,indent=2)+'\n')
command = json.loads((stage/'logs/CHOL-all.json').read_text())
verified = json.loads((stage/'evidence/TCGA-CHOL-verify.json').read_text())
fields = ['project_id','platform','archive_sha256','gdc_release','sample_scope','gene_type','planned_samples',
          'delivered_samples','outcome','exit_code','started_at','ended_at','result_root','run_manifest_sha256','inventory_sha256']
values = ['TCGA-CHOL','macos-arm64',digest(paths[0]),verified['gdc_release'],'All samples','ALL','44','44',
          verified['status'],str(command['exit_code']),command['started_at'],command['ended_at'],str(result),
          verified['run_manifest_sha256'],verified['inventory_sha256']]
retain('coverage.tsv','\t'.join(fields)+'\n'+'\t'.join(values)+'\n')
print('Evidence retained without moving or altering the authoritative result tree.')
