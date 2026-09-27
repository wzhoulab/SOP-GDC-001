"""Record a real installed/bundle command in a persistent isolated Mac Home.

Stage-only evidence helper; no product overrides or platform simulation.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--stage', type=Path, required=True)
parser.add_argument('--home', required=True)
parser.add_argument('--label', required=True)
parser.add_argument('--cwd', type=Path)
parser.add_argument('--input', default='')
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
stage = args.stage.resolve()
home = stage / args.home
home.mkdir(parents=True, exist_ok=True)
logs = stage / 'logs'
logs.mkdir(exist_ok=True)
record = logs / (args.label + '.json')
transcript = logs / (args.label + '.log')
assert not record.exists() and not transcript.exists(), 'Preserve prior evidence; choose a new label'
command = args.command[1:] if args.command[:1] == ['--'] else args.command
command = [str(home / '.local/bin/SOP-GDC-001') if s == '@installed' else s for s in command]
start = datetime.datetime.now(datetime.timezone.utc).isoformat()
clock = time.monotonic()
with transcript.open('x') as output:
    process = subprocess.Popen(command, cwd=args.cwd or home,
                               env={**os.environ, 'HOME': str(home)},
                               stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT,
                               text=True)
    print('PID', process.pid, 'transcript', transcript, flush=True)
    process.communicate(args.input)
result = {'command': command, 'cwd': str(args.cwd or home), 'home': str(home),
          'input': args.input, 'started_at': start,
          'ended_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'duration_seconds': time.monotonic() - clock, 'exit_code': process.returncode}
record.write_text(json.dumps(result, indent=2) + '\n')
print(transcript.read_text(), end='')
print('EXIT', process.returncode)
raise SystemExit(process.returncode)
