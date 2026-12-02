"""Run each service's unit tests in isolation (their Flask modules share a name)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
env = os.environ.copy()
env.pop('INSIGHTS_MODE', None)
env.pop('MONITORING_URL', None)
if sys.platform == 'darwin':
    import sklearn
    env['DYLD_FALLBACK_LIBRARY_PATH'] = str(Path(sklearn.__file__).parent / '.dylibs')
for service in ['registry', 'monitoring', 'insights']:
    subprocess.run([sys.executable, '-m', 'pytest', 'tests', '-q'], cwd=ROOT / 'services' / service,
                   env=env, check=True)
subprocess.run([sys.executable, '-m', 'pytest', 'tests/integration', '-q'], cwd=ROOT, env=env, check=True)
