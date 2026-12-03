"""Build and publish only static preview assets to a separate public GitHub Pages repo."""
import argparse
import base64
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', default='Morgan-COSC472/mlaa-preview', help='Public preview owner/name (not the private source repo)')
    parser.add_argument('--publish', action='store_true', help='Create/update the public preview repo and enable Pages; otherwise build only')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', args.repository):
        parser.error('Use owner/repository')
    owner, name = args.repository.split('/')
    if args.repository.lower() == 'morgan-cosc472/final-project':
        parser.error('Keep the source repository private; choose a separate preview repository')
    env = {**os.environ, 'VITE_BASE_PATH': f'/{name}/', 'VITE_PAGES_PREVIEW': 'true',
           'VITE_USE_MOCKS': 'true', 'VITE_MODEL_ID': 'preview-model'}
    command = [env.get('NODE_EXECUTABLE', 'node'), env['NPM_CLI']] if env.get('NPM_CLI') else ['npm.cmd' if os.name == 'nt' else 'npm']
    subprocess.run(command+['run', 'build'], cwd=ROOT/'frontend', env=env, check=True)
    files = {}
    for path in (ROOT/'frontend/dist').rglob('*'):
        if not path.is_file(): continue
        if path.is_symlink() or path.suffix in ('.map', '.env'):
            raise RuntimeError('Unexpected private/source artifact in the preview build')
        data = path.read_bytes()
        if re.search(rb'sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{40,}', data):
            raise RuntimeError('Potential credential found in preview build; refusing publication')
        files[path.relative_to(ROOT/'frontend/dist').as_posix()] = data
    files['.nojekyll'] = b''
    files['README.md'] = b'# MLAA frontend preview\n\nCompiled static UI only. Releases, charts and assistant output are simulated. Real training, inference and OpenAI require the private project\x27s Python services.\n'
    print(f'Built {len(files)} preview files for https://{owner.lower()}.github.io/{name}/', flush=True)
    if not args.publish:
        return
    credentials = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\npath=Morgan-COSC472/final-project.git\n\n',
                                 text=True, capture_output=True, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'}, check=True)
    fields = dict(line.split('=', 1) for line in credentials.stdout.splitlines() if '=' in line)
    token = fields.get('password')
    if not token:
        raise RuntimeError('GitHub API authentication is unavailable; use GitHub CLI or a configured Git credential helper')
    def api(path, payload=None, method=None):
        request = Request('https://api.github.com'+path, method=method,
                          data=json.dumps(payload).encode() if payload is not None else None,
                          headers={'Authorization': 'Bearer '+token, 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'})
        with urlopen(request, timeout=30) as response:
            content = response.read()
            return json.loads(content) if content else {}
    prefix = '/repos/'+args.repository
    try:
        repo = api(prefix)
    except HTTPError as exc:
        if exc.code != 404: raise
        actor = api('/user')['login']
        target = '/user/repos' if owner.lower() == actor.lower() else '/orgs/'+owner+'/repos'
        repo = api(target, {'name': name, 'private': False, 'auto_init': True,
                            'description': 'Static MLAA UI preview; no backend, training or live OpenAI'})
    if repo['private']:
        raise RuntimeError('Preview repository is private. This script never changes repository visibility.')
    branch = repo['default_branch']
    parent = api(prefix+'/git/ref/heads/'+branch)['object']['sha']
    tree = []
    for path, content in files.items():
        blob = api(prefix+'/git/blobs', {'content': base64.b64encode(content).decode(), 'encoding': 'base64'})
        tree.append({'path': path, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
    # A fresh tree publishes only these reviewed build files, never a source checkout or secrets.
    created = api(prefix+'/git/trees', {'tree': tree})
    source = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, text=True).strip()
    commit = api(prefix+'/git/commits', {'message': 'Publish MLAA static preview from '+source,
                                       'tree': created['sha'], 'parents': [parent]})
    api(prefix+'/git/refs/heads/'+branch, {'sha': commit['sha'], 'force': False}, 'PATCH')
    source_config = {'source': {'branch': branch, 'path': '/'}, 'build_type': 'legacy'}
    try:
        pages = api(prefix+'/pages')
        api(prefix+'/pages', source_config, 'PUT')
    except HTTPError as exc:
        if exc.code != 404: raise
        pages = api(prefix+'/pages', source_config)
    print(json.dumps({'repository': repo['html_url'], 'url': pages['html_url'], 'commit': commit['sha']}))


if __name__ == '__main__':
    try:
        main()
    except HTTPError as exc:
        try: message = json.load(exc).get('message', '')
        except Exception: message = ''
        raise SystemExit(f'GitHub HTTP {exc.code}: {message}')
