import argparse
import shutil
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('run', help='Fresh namespace, for example 20261116-my-machine-01')
args = parser.parse_args()
if not args.run or Path(args.run).name != args.run or args.run in {'.', '..'}:
    parser.error('run must be one directory name')
root = Path(__file__).resolve().parents[1]
target = root/'runs'/args.run
target.mkdir(parents=True, exist_ok=False)
for name in ['generate.py', 'run.mjs', 'analyze.py']:
    shutil.copy2(root/'tools'/name, target/name)
print(target)
