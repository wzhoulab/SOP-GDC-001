"""Bounded native lifecycle checks using actual commands and identified bundles."""
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile

stage = Path(sys.argv[1]).resolve()
runner = Path(__file__).with_name('run_command.py')
bundle = stage / 'candidate/SOP-GDC-001-v1.1.0'
archive = bundle.with_name(bundle.name + '.tar.gz')
formal = stage / 'formal/SOP-GDC-001-v1.0.0'
home = stage / 'home-upgrade'
home.mkdir(exist_ok=True)
sentinel = home / 'Lab_Project/unrelated.txt'
sentinel.parent.mkdir(exist_ok=True)
assert not sentinel.exists()
sentinel.write_text('Stage C preservation sentinel\n')
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def snapshot():
    return {str(p.relative_to(home)): (digest(p), stat.S_IMODE(p.stat().st_mode))
            for p in (home / '.local').rglob('*') if p.is_file()}

def run(label, command, expected=0, input='', cwd=None):
    args = [sys.executable, str(runner), '--stage', str(stage), '--home', 'home-upgrade',
            '--label', label, '--input', input]
    if cwd:
        args += ['--cwd', str(cwd)]
    result = subprocess.run(args + ['--'] + [str(s) for s in command])
    assert result.returncode == expected, (label, result.returncode, expected)
    assert sentinel.read_text() == 'Stage C preservation sentinel\n'
    return (stage / 'logs' / (label + '.log')).read_text()

run('formal-install', [formal/'SOP-GDC-001', '--install'], cwd=formal)
run('formal-version', ['@installed','--version'])
run('first-upgrade', [bundle/'SOP-GDC-001','--upgrade'], cwd=bundle)
run('upgrade-version', ['@installed','--version'])
run('upgrade-doctor', ['@installed','--doctor'])
manifest = home / '.local/share/SOP-GDC-001/INSTALL_MANIFEST.json'
facts = json.loads(manifest.read_text())
assert facts['active_release'] == '1.1.0' and facts['previous_releases'] == ['1.0.0']
for entry in facts['files']:
    p = home / entry['path']
    assert p.is_file()
    if entry['sha256']:
        assert digest(p) == entry['sha256']
    assert format(stat.S_IMODE(p.stat().st_mode), '04o') == entry['mode']
before = snapshot()
assert 'ALREADY_CURRENT' in run('identical-archive', ['@installed','--upgrade','--from',archive])
assert snapshot() == before
assert 'older' in run('older-archive', ['@installed','--upgrade','--from',formal.with_name(formal.name+'.tar.gz')],1)
assert snapshot() == before

# A validly checksummed, same-version content conflict. Never installed or
# represented as the accepted candidate; only README bytes differ.
testdir = stage / 'test-only-conflict'
testtree = testdir / bundle.name
shutil.copytree(bundle, testtree)
with (testtree/'README.md').open('a') as f:
    f.write('\nTEST-ONLY identity-conflict fixture; not a candidate.\n')
release = json.loads((testtree/'RELEASE_MANIFEST.json').read_text())
for entry in release['files']:
    if entry['path'] == 'README.md':
        entry['sha256'] = digest(testtree/entry['path'])
(testtree/'RELEASE_MANIFEST.json').write_text(json.dumps(release, indent=2, sort_keys=True)+'\n')
members = sorted(p for p in testtree.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
(testtree/'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.relative_to(testtree)}\n' for p in members))
conflict = testdir / archive.name
with tarfile.open(conflict,'w:gz') as output:
    output.add(testtree,arcname=testtree.name)
conflict.with_name(conflict.name+'.sha256').write_text(f'{digest(conflict)}  {conflict.name}\n')
assert 'same-version candidate identity' in run('same-version-conflict', ['@installed','--upgrade','--from',conflict],1)
assert snapshot() == before
# Corrupt only the sidecar of a separate test copy, leaving accepted bytes intact.
bad = stage / 'test-only-checksum' / archive.name
bad.parent.mkdir()
shutil.copyfile(archive,bad)
bad.with_name(bad.name+'.sha256').write_text('0'*64 + '  '+bad.name+'\n')
run('checksum-refusal', ['@installed','--upgrade','--from',bad],1)
assert snapshot() == before
run('rollback', ['@installed','--rollback'])
assert json.loads(manifest.read_text())['active_release'] == '1.0.0'
run('rollback-version', ['@installed','--version'])
assert 'Reactivated:' in run('exact-reactivation', ['@installed','--upgrade','--from',archive])
assert snapshot() == before
run('uninstall-cancel', ['@installed','--uninstall'], input='N\n')
assert snapshot() == before
run('uninstall-confirm', ['@installed','--uninstall'], input='Y\n')
assert not (home/'.local/bin/SOP-GDC-001').exists()
assert not (home/'.local/share/SOP-GDC-001').exists()
print('PASS: native lifecycle, identity refusals, rollback/reactivation, uninstall and preservation')
