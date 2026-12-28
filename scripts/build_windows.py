"""Assemble an isolated Windows x64 bundle from locally prepared components."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--components', type=Path, default=ROOT / 'components')
parser.add_argument('--lex', type=Path, help='Directory holding the dictionary, metadata and licenses')
parser.add_argument('--output', type=Path, default=ROOT / 'dist' / 'TsukiDailyNews')
opts = parser.parse_args()
source = opts.components.resolve()
lex = (opts.lex or source / 'lex').resolve()
output = opts.output.resolve()
app = output / 'app'
compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
if output.exists():
    raise SystemExit('Use an empty, new output path. Existing builds may contain local user data.')
if output.is_relative_to(source) or output.is_relative_to(lex):
    raise SystemExit('Choose an output directory outside the components directory.')
for rel in ('runtime/python.exe', 'runtime/pythonw.exe', 'runtime/python313._pth',
            'tools/ffmpeg.exe', 'tools/ffprobe.exe', 'tools/node.exe'):
    if not (source / rel).is_file():
        raise SystemExit('Missing component: ' + rel)
if not (source / 'licenses').is_dir() or not compiler.is_file():
    raise SystemExit('Supply the third-party notices and the .NET Framework compiler.')
lexfiles = {'moonlex.sqlite':'moonlex.sqlite', 'search.sqlite':'search.sqlite',
            'LICENSE.txt':'ECDICT-LICENSE.txt', 'stats.json':'lex-stats.json'}
if (lex / 'wordnet-license.txt').is_file():
    lexfiles['wordnet-license.txt'] = 'WordNet-LICENSE.txt'
if (lex / 'wn.zip').exists() and 'wordnet-license.txt' not in lexfiles:
    raise SystemExit('Missing WordNet license. Rebuild the dictionary.')
for name in lexfiles:
    if not (lex / name).is_file():
        raise SystemExit('Missing dictionary file: ' + name)
app.mkdir(parents=True)
for sub in ('runtime', 'licenses'):
    shutil.copytree(source / sub, output / sub, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
(output / 'tools').mkdir()
for name in ('ffmpeg.exe', 'ffprobe.exe', 'node.exe'):
    shutil.copy2(source / 'tools' / name, output / 'tools' / name)
for file in (ROOT / 'app').glob('*.py'):
    compile(file.read_bytes(), file.name, 'exec')
    shutil.copy2(file, app / file.name)
for name in ('moon.png', 'daily.ico', 'taste-down.svg', 'taste-up.svg'):
    shutil.copy2(ROOT / 'app' / name, app / name)
shutil.copy2(app / 'daily.ico', app / 'TsukiMoon30.ico')
for original, name in lexfiles.items():
    shutil.copy2(lex / original, app / name)
shutil.copy2(ROOT / 'LICENSE', output / 'LICENSE.txt')
shutil.copy2(ROOT / 'THIRD_PARTY_NOTICES.md', output / 'THIRD_PARTY_NOTICES.md')
subprocess.run([str(compiler), '/nologo', '/target:winexe', '/out:'+str(output/'TsukiDailyNews.exe'),
                '/win32icon:'+str(app/'daily.ico'), '/reference:System.Windows.Forms.dll',
                str(ROOT / 'packaging' / 'Start.cs')], check=True)
manifest = {}
for sub in ('app', 'runtime', 'tools'):
    for file in sorted((output/sub).rglob('*')):
        if file.is_file():
            with file.open('rb') as f:
                manifest[file.relative_to(output).as_posix()] = hashlib.file_digest(f, 'sha256').hexdigest()
(app/'components.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(f'{len(manifest)} files verified and indexed in {output}')
