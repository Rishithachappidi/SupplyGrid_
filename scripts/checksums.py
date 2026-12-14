"""Check integrity manifests for the files published in each research stage."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = (
    'src/backend/planning_v2/SHA256SUMS.json',
    'src/backend/forecasting_v2/SHA256SUMS.json',
    'src/backend/orchestration_v1/SHA256SUMS.json',
    'src/backend/replanning_v1/SHA256SUMS.json',
)
TEXT_SUFFIXES = {'.csv', '.json', '.jsonl', '.md', '.py', '.txt'}


def checksum(path):
    data = path.read_bytes()
    if path.suffix in TEXT_SUFFIXES:
        data = data.replace(b'\r\n', b'\n')
    return hashlib.sha256(data).hexdigest()


def check():
    verified = 0
    for relative in MANIFESTS:
        manifest = ROOT / relative
        hashes = json.loads(manifest.read_bytes())
        for name, expected in hashes.items():
            path = manifest.parent / name
            if not path.is_file() or checksum(path) != expected:
                raise ValueError(f'Stage checksum mismatch: {path.relative_to(ROOT)}')
            verified += 1
    print(f'Verified {verified} published research stage files.')


def regenerate():
    for relative in MANIFESTS:
        manifest = ROOT / relative
        directory = manifest.parent.relative_to(ROOT).as_posix()
        tracked = subprocess.check_output(['git', 'ls-files', '-z', '--', directory], cwd=ROOT)
        paths = [ROOT / name for name in tracked.decode().split('\0') if name and name != relative]
        hashes = {path.relative_to(manifest.parent).as_posix(): checksum(path) for path in paths}
        manifest.write_text(json.dumps(hashes, indent=2, sort_keys=True) + '\n',
                            encoding='utf-8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Regenerate from tracked stage files')
    if parser.parse_args().write:
        regenerate()
    check()
