"""Actual installed command cancellations, Home boundaries and no-clobber."""
import hashlib
from pathlib import Path
import subprocess
import sys

stage = Path(sys.argv[1]).resolve()
runner = Path(__file__).with_name('run_command.py')
home = stage/'home-install'
root = home/'Lab_Project/Public_GDC/TCGA_CHOL'
snapshot = lambda: {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in root.rglob('*') if p.is_file()}
before = snapshot()

def run(label, command, expected, inputs='', outside=False):
    args = [sys.executable,str(runner),'--stage',str(stage),'--home','home-install',
            '--label',label,'--input',inputs]
    if outside:
        args += ['--cwd',str(stage)]
    result = subprocess.run(args+['--','@installed']+command)
    assert result.returncode == expected,(label,result.returncode)
    return (stage/'logs'/f'{label}.log').read_text()

run('help-home',['--help'],0)
for mode in ['help','version','doctor']:
    assert 'HOME_ONLY_REFUSE' in run(f'nonhome-{mode}',['--'+mode],2,outside=True)
for label,inputs in [('scope-Q','Q\n'),('gene-EOF','1\n'),('confirm-invalid-Q','1\n1\nx\nQ\n')]:
    output = run(label,['TCGA-DLBC'],3,inputs)
    assert 'Cancelled:' in output and '[FAIL]' not in output
    assert 'No expression data were downloaded.' in output
output = run('complete-refusal',['TCGA-CHOL'],3)
assert 'COMPLETE_REFUSE' in output
assert snapshot() == before
assert not (home/'Lab_Project/Public_GDC/TCGA_DLBC').exists()
print('PASS: Home boundaries, Q/EOF/invalid confirmation, cancellation and COMPLETE protection')
