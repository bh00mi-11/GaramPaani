"""Build manual Lambda and Amplify release ZIPs without changing source config."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-url', required=True, help='Public HTTPS API Gateway base URL (no credentials)')
    parser.add_argument('--out', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    url = args.api_url.rstrip('/')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        parser.error('Use the public HTTPS API base URL, without credentials, query or fragment.')
    args.out.mkdir(parents=True, exist_ok=True)
    backend, frontend = args.out / 'lambda-room.zip', args.out / 'frontend-room.zip'
    with ZipFile(backend, 'w', ZIP_DEFLATED) as z:
        for file in sorted((ROOT / 'garam_pani').glob('*.py')):
            z.write(file, file.relative_to(ROOT))
    with ZipFile(frontend, 'w', ZIP_DEFLATED) as z:
        for file in sorted((ROOT / 'web').iterdir()):
            if file.is_file() and file.name != 'config.js' and not file.name.startswith('.'):
                z.write(file, file.name)
        z.writestr('config.js', 'window.GARAM_PANI_API_URL = ' + json.dumps(url) + ';\n')
    for artifact, required in [(backend, {'garam_pani/api.py', 'garam_pani/rooms.py'}),
                               (frontend, {'index.html', 'app.js', 'style.css', 'config.js'})]:
        with ZipFile(artifact) as z:
            if z.testzip() or not required.issubset(z.namelist()):
                raise RuntimeError(f'Invalid release archive: {artifact}')
        print(f'{artifact} ({artifact.stat().st_size:,} bytes)')


if __name__ == '__main__':
    main()
