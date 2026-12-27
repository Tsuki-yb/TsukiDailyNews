"""Run each test file with an isolated Qt process and a disposable profile."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tests"
BOOT = """
import runpy, sys
from pathlib import Path
root = Path.cwd()
sys.path[:0] = [str(root/'app'), str(root/'tests')]
import portable_store
assert Path(portable_store.__file__).resolve().parent == root/'app'
script = sys.argv.pop()
if Path(script).stem == 'test_words43':
    # The dictionary normally lives in the standalone Windows bundle.
    # Give the integration test a tiny, explicit data set, even on a clean clone.
    import lexicon, sqlite3, os
    lexicon.DB = Path(os.environ['DAILYNEWS_HOME']) / 'fixture.sqlite'
    db = sqlite3.connect(lexicon.DB)
    db.execute('CREATE TABLE lex(k TEXT PRIMARY KEY, zh TEXT, en TEXT, ipa TEXT, tags TEXT, rank INTEGER, src TEXT)')
    db.execute('CREATE TABLE forms(k TEXT, lemma TEXT)')
    db.executemany('INSERT INTO lex VALUES(?, ?, ?, ?, ?, ?, ?)', [
        ('lead','带领','v. guide a group','','',1,'TS'),
        ('lead team','主力队伍','n. the main team','','',2,'TS'),
        ('ceasefire','停火','n. an agreement to stop fighting','','',3,'TS'),
        ('ruled out','排除','v. decided against a possibility','','',4,'TS'),
    ])
    db.commit()
    db.close()
sys.argv = [script]
runpy.run_path(script, run_name='__main__')
"""
failed = []
for script in sorted(HERE.glob('test_*.py')):
    print(f'Running {script.name}', flush=True)
    with tempfile.TemporaryDirectory(prefix='TsukiTest-') as profile:
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen', DAILYNEWS_HOME=profile)
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', BOOT, str(script)],
                                env=env, cwd=ROOT, timeout=100)
        if result.returncode:
            failed.append(script.name)
if failed:
    sys.exit('Failed: ' + ', '.join(failed))
print('Passed all test modules.')
