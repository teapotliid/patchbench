"""Extract one captured text artifact without unpacking arbitrary archive paths."""
import argparse
import json
from pathlib import Path
import tarfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('archive')
parser.add_argument('output')
parser.add_argument('--artifact', default='/root/workspace/solution.py')
args = parser.parse_args()
with tarfile.open(args.archive) as archive:
    found = []
    for member in archive.getmembers():
        if 'outputs-' not in member.name or not member.name.endswith('.jsonl'):
            continue
        for line in archive.extractfile(member):
            row = json.loads(line)
            if row.get('source') == 'artifact' and row.get('path') == args.artifact and row.get('captured'):
                found.append(row['text'])
    if not found:
        raise SystemExit('No captured source found')
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(found[-1])
    print('Extracted captured source:', output)
