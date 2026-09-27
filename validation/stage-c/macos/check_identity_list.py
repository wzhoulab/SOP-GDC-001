"""Read-only independent bundle/installation and official list checks."""
import datetime
import hashlib
import json
from pathlib import Path
import platform
import stat
import sys
import urllib.parse
import urllib.request

stage = Path(sys.argv[1]).resolve()
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
bundle = stage/'candidate/SOP-GDC-001-v1.1.0'
archive = bundle.with_name(bundle.name+'.tar.gz')
assert sha(archive) == 'cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6'
assert archive.with_name(archive.name+'.sha256').read_text() == f'{sha(archive)}  {archive.name}\n'
manifest = json.loads((bundle/'RELEASE_MANIFEST.json').read_text())
assert manifest['manifest_format_version'] == 2 and manifest['sop_version'] == '1.1.0'
assert {e['path'] for e in manifest['files']} == {str(p.relative_to(bundle)) for p in bundle.rglob('*') if p.is_file()}
for entry in manifest['files']:
    p = bundle/entry['path']
    assert format(stat.S_IMODE(p.stat().st_mode),'04o') == entry['mode']
    if entry['sha256']:
        assert sha(p) == entry['sha256']
for line in (bundle/'SHA256SUMS').read_text().splitlines():
    digest, relative = line.split('  ',1)
    assert sha(bundle/relative) == digest
home = stage/'home-install'
installed = home/'.local/share/SOP-GDC-001/INSTALL_MANIFEST.json'
facts = json.loads(installed.read_text())
for entry in facts['files']:
    p = home/entry['path']
    assert p.is_file()
    if entry['sha256']:
        assert sha(p) == entry['sha256']
    assert format(stat.S_IMODE(p.stat().st_mode),'04o') == entry['mode']
assert facts['active_release'] == '1.1.0'
api = 'https://api.gdc.cancer.gov'
query = urllib.parse.urlencode({'filters':json.dumps({'op':'=','content':{'field':'program.name','value':'TCGA'}}),'fields':'project_id,name','size':500})
with urllib.request.urlopen(api+'/projects?'+query, timeout=120) as response:
    projects = json.load(response)['data']['hits']
with urllib.request.urlopen(api+'/status',timeout=60) as response:
    status = json.load(response)
listed = (stage/'logs/initial-list.log').read_text().splitlines()
lines = [line for line in listed if line.startswith('TCGA-')]
observed = dict(line.split(None,1) for line in lines)
expected = {p['project_id']:p['name'] for p in projects}
assert expected == observed
assert len({len(line)-len(observed[line.split()[0]]) for line in lines}) == 1
report = {'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'archive_sha256':sha(archive),'release_manifest_sha256':sha(bundle/'RELEASE_MANIFEST.json'),
          'internal_checksums_sha256':sha(bundle/'SHA256SUMS'),
          'bundle_files_verified':len(manifest['files']), 'installed_files_verified':len(facts['files']),
          'install_manifest_sha256':sha(installed),'platform':platform.platform(),'python':sys.version,
          'project_ids_names_exact':True,'list_columns_aligned':True,'project_count':len(projects),
          'status':status,'projects':sorted(projects,key=lambda p:p['project_id'])}
release = status['data_release_version']
assert f"GDC release: {release['major']}.{release['minor']}" in listed
(stage/'evidence').mkdir(exist_ok=True)
(stage/'evidence/identity-list.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS:',len(manifest['files']),'bundle files;',len(facts['files']),'installed entries;',len(projects),'official projects exactly matched')
