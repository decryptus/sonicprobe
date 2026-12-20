"""Validate metadata and package completeness before release (Python 3)."""
from pathlib import Path
from email.parser import Parser
import hashlib
import tarfile
import zipfile
import yaml

root = Path(__file__).resolve().parents[2]
config = yaml.safe_load((root / 'setup.yml').read_text())
name, version = config['name'], config['version']
notes = root / 'docs' / ('release-' + version + '.md')
assert notes.is_file() and notes.read_text().strip(), 'Missing versioned release notes'
assert version == config['release'] == (root/'VERSION').read_text().strip() == (root/'RELEASE').read_text().strip()
assert len(list((root/'dist').iterdir())) == 2
wheel, = (root/'dist').glob('*.whl')
sdist, = (root/'dist').glob('*.tar.gz')
for package in (wheel, sdist):
    print('SHA256', package.name, hashlib.sha256(package.read_bytes()).hexdigest())
# Fingerprint the installed implementation independently of release metadata.
payload = hashlib.sha256()
with zipfile.ZipFile(str(wheel)) as archive:
    metadata, = [p for p in archive.namelist() if p.endswith('.dist-info/METADATA')]
    parsed = Parser().parsestr(archive.read(metadata).decode())
    assert parsed['Name'] == name and parsed['Version'] == version
    assert '>=2.7' in parsed['Requires-Python']
    files = sorted((root/name).rglob('*.py'))
    assert files
    assert {p for p in archive.namelist() if p.endswith('.py')} == {
        p.relative_to(root).as_posix() for p in files}
    for path in files:
        relative = path.relative_to(root).as_posix()
        assert archive.read(relative) == path.read_bytes(), relative
        payload.update(relative.encode('utf-8') + b'\0' + hashlib.sha256(path.read_bytes()).digest())
with tarfile.open(str(sdist)) as archive:
    paths = set(member.name.split('/', 1)[-1] for member in archive.getmembers())
    assert {'setup.py', 'setup.yml', 'requirements.txt', 'README.md', 'VERSION', 'RELEASE', 'pyproject.toml'} <= paths
    for path in files:
        relative = path.relative_to(root).as_posix()
        assert archive.extractfile(name + '-' + version + '/' + relative).read() == path.read_bytes(), relative
print('Python payload SHA256', payload.hexdigest())
print('Validated', name, version)
