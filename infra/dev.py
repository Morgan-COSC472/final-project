"""Start the three Flask services and Vite; stop all children on Ctrl+C."""
import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'infra'))


def main():
    def stop(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true', help='Synthetic fixtures and local non-AI summary (no OpenAI billing)')
    parser.add_argument('--real', action='store_true',
                        help="The team's real models trained from data/mammographic_masses.data, with their real test scores")
    parser.add_argument('--no-frontend', action='store_true')
    args = parser.parse_args()
    startup_timeout = float(os.environ.get('MLAA_STARTUP_TIMEOUT_SECONDS', '120'))
    if not 1 <= startup_timeout <= 600:
        parser.error('MLAA_STARTUP_TIMEOUT_SECONDS must be between 1 and 600')
    if args.demo and args.real:
        parser.error('Choose --demo or --real, not both')
    env = os.environ.copy()
    ports = {name: int(env.get(name.upper() + '_PORT', default))
             for name, default in [('registry', 5001), ('monitoring', 5002), ('insights', 5003), ('frontend', 5173)]}
    if len(set(ports.values())) != len(ports):
        parser.error('Service ports must be distinct')
    for name in ('registry', 'monitoring', 'insights'):
        env[name.upper() + '_URL'] = f'http://127.0.0.1:{ports[name]}'
    # Real and demo models use different model IDs so their versions and metrics never mix.
    env.update(VITE_USE_MOCKS='false',
               VITE_MODEL_ID=env.get('VITE_MODEL_ID', 'mammographic-masses' if args.real else 'mammographic-demo'),
               VITE_DEMO_MODE='true' if args.demo else 'false')
    env['INSIGHTS_MODE'] = 'demo' if args.demo else env.get('INSIGHTS_MODE', 'openai')
    if args.real and env['INSIGHTS_MODE'] == 'openai' and not env.get('OPENAI_API_KEY'):
        print('No OPENAI_API_KEY set: the assistant will give a local summary of the real metrics instead.', flush=True)
        env['INSIGHTS_MODE'] = 'demo'
    if args.demo and env.get('REGISTRY_API_TOKEN'):
        parser.error('Local browser demo expects token-free loopback services; use gateway authentication for external hosting')
    # Darwin can strip DYLD variables from console-script shell wrappers. Invoke Python modules directly.
    if sys.platform == 'darwin':
        import sklearn
        dylibs = str(Path(sklearn.__file__).parent / '.dylibs')
        env['DYLD_FALLBACK_LIBRARY_PATH'] = dylibs + ':' + env.get('DYLD_FALLBACK_LIBRARY_PATH', '')
    children = []
    try:
        for name in ('registry', 'monitoring', 'insights'):
            try:
                with urlopen(env[name.upper() + '_URL'] + '/health', timeout=0.3):
                    raise RuntimeError(f'Port {ports[name]} already has a service. Stop it or select another port.')
            except OSError:
                pass
            app = 'registry_service:create_app' if name == 'registry' else 'app:create_app'
            children.append(subprocess.Popen([sys.executable, '-m', 'flask', '--app', app, 'run',
                                             '--host', '127.0.0.1', '--port', str(ports[name])],
                                            cwd=ROOT / 'services' / name, env=env))
        for name in ('registry', 'monitoring', 'insights'):
            deadline = time.monotonic() + startup_timeout
            while True:
                if any(child.poll() is not None for child in children):
                    raise RuntimeError('A service exited during startup')
                try:
                    with urlopen(env[name.upper() + '_URL'] + '/health', timeout=1) as response:
                        if response.status == 200: break
                except OSError:
                    pass
                if time.monotonic() >= deadline: raise RuntimeError(f'{name} failed health check')
                time.sleep(0.2)
        if args.demo:
            subprocess.run([sys.executable, str(ROOT / 'infra/seed_demo.py')], env=env, check=True)
        if args.real:
            subprocess.run([sys.executable, str(ROOT / 'infra/seed_real.py')], env=env, check=True)
        if not args.no_frontend:
            # On Windows npm is a npm.cmd script, which subprocess cannot find under the bare name.
            npm = env.get('NPM_EXECUTABLE', 'npm.cmd' if os.name == 'nt' else 'npm')
            # NPM_CLI is useful in environments with a separately bundled Node runtime.
            command = [env.get('NODE_EXECUTABLE', 'node'), env['NPM_CLI']] if env.get('NPM_CLI') else [npm]
            children.append(subprocess.Popen(command + ['run', 'dev', '--', '--host', '127.0.0.1',
                                                         '--port', str(ports['frontend']), '--strictPort'],
                                              cwd=ROOT / 'frontend', env=env))
        print(f"MLAA ready at http://127.0.0.1:{ports['frontend']} (Ctrl+C stops all services)", flush=True)
        while all(child.poll() is None for child in children): time.sleep(0.5)
        raise RuntimeError('A process exited; stopping the stack')
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None: child.terminate()
        for child in children:
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired: child.kill(); child.wait()


if __name__ == '__main__':
    main()
