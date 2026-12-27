"""Local searchable, rebuildable index and persistent job history."""
import sqlite3,json,re,datetime,os,contextlib,time
from pathlib import Path
import portable_store as store

def root():
    p=store.home()/'data'
    p.mkdir(exist_ok=True,parents=True)
    return p

@contextlib.contextmanager
def db():
    conn=sqlite3.connect(root()/'moon.db',timeout=8)
    try:
        conn.row_factory=sqlite3.Row
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, args TEXT NOT NULL, day TEXT, state TEXT, changed TEXT, code INTEGER, pid INTEGER);
        CREATE TABLE IF NOT EXISTS articles(day TEXT,v TEXT,source TEXT,title TEXT,seconds INTEGER,stamp TEXT,PRIMARY KEY(day,v));
        CREATE TABLE IF NOT EXISTS cues(day TEXT,v TEXT,n INTEGER,t REAL,en TEXT,zh TEXT,PRIMARY KEY(day,v,n));
        CREATE TABLE IF NOT EXISTS prefs(k TEXT PRIMARY KEY,val TEXT);
        CREATE TABLE IF NOT EXISTS feed_archive(day TEXT,v TEXT,record TEXT,PRIMARY KEY(day,v));
        PRAGMA user_version=2;
        """)
        with conn: yield conn
    finally: conn.close()

def pref(k,default=''):
    with db() as c:
        row=c.execute('SELECT val FROM prefs WHERE k=?',(k,)).fetchone()
        return row[0] if row else default

def setpref(k,val):
    with db() as c:c.execute('INSERT OR REPLACE INTO prefs VALUES(?,?)',(k,str(val)))

def now():return datetime.datetime.now().isoformat(' ',timespec='seconds')
def today():return now()[:10]

def submit(args,state='执行中'):
    day=args[1] if args[0] in ('--gloss','--history','--cache','--hot','--cold') else today()
    with db() as c:
        return c.execute('INSERT INTO jobs(args,day,state,changed,pid) VALUES(?,?,?,?,?)',
                        (json.dumps(args),day,state,now(),os.getpid())).lastrowid

def finish(i,state,code=None):
    with db() as c:c.execute('UPDATE jobs SET state=?,code=?,changed=? WHERE id=?',(state,code,now(),i))

def interrupted():
    # Called only under portable.lock, after any previous worker has exited.
    with db() as c:c.execute("UPDATE jobs SET state='已中断' WHERE state='执行中'")

def jobs():
    with db() as c:return c.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 200').fetchall()

def retry_args(row):
    args=json.loads(row['args'])
    if args[0]=='--daily' and row['day']!=today():return ['--cache',row['day']]
    return args

def backup():
    path=root()/('moon-'+today()+'.backup')
    tmp=path.with_suffix('.'+str(os.getpid())+'.tmp')
    with db() as c,contextlib.closing(sqlite3.connect(tmp)) as out:
        c.backup(out)
        if out.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('备份未通过校验')
    tmp.replace(path)
    return path

def rebuild(cfg,force=False):
    library=Path(cfg['library'])
    if not library.is_dir():raise OSError('新闻库离线')
    count=errors=0
    for p in sorted(library.glob('????-??-??/news.json'),reverse=True):
        day=p.parent.name
        try:
            datetime.date.fromisoformat(day)
            items=json.loads(p.read_text(encoding='utf-8-sig'))
            if not isinstance(items,list):raise ValueError()
        except (OSError,ValueError):errors+=1;continue
        with db() as c:
            seen=set()
            for a in items:
                try:
                    v=a['v']
                    if not re.fullmatch('[A-Za-z0-9_-]{11}',v):raise ValueError()
                    seen.add(v)
                    sub=p.parent/(v+'.json')
                    stamp=str((str(p),sub.stat().st_mtime_ns,p.stat().st_mtime_ns))
                    if not force and c.execute('SELECT 1 FROM articles WHERE day=? AND v=? AND stamp=?',(day,v,stamp)).fetchone():continue
                    rows=json.loads(sub.read_text(encoding='utf-8-sig'))
                    cues=[(day,v,n,float(t),str(en),str(zh)) for n,(t,e,en,zh) in enumerate(rows)]
                    c.execute('INSERT OR REPLACE INTO articles VALUES(?,?,?,?,?,?)',(day,v,str(a['source']),str(a['title']),int(a['seconds']),stamp))
                    c.execute('DELETE FROM cues WHERE day=? AND v=?',(day,v))
                    c.executemany('INSERT INTO cues VALUES(?,?,?,?,?,?)',cues)
                    count+=1
                except (OSError,ValueError,TypeError,KeyError):errors+=1
            for (v,) in c.execute('SELECT v FROM articles WHERE day=?',(day,)).fetchall():
                if v not in seen:
                    for table in ('articles','cues'):c.execute('DELETE FROM '+table+' WHERE day=? AND v=?',(day,v))
    return count,errors

def search(term):
    with db() as c:
        if not term:return c.execute("SELECT *,0 n,'' en,'' zh FROM articles ORDER BY day DESC LIMIT 200").fetchall()
        return c.execute("""SELECT a.*,q.n,q.en,q.zh FROM articles a JOIN cues q USING(day,v)
        WHERE instr(lower(q.en),lower(?)) OR instr(q.zh,?) OR
        (q.n=0 AND (instr(lower(a.title),lower(?)) OR instr(lower(a.source),lower(?))))
        ORDER BY a.day DESC,a.v,q.n LIMIT 200""",(term,)*4).fetchall()


def startup(cfg):
    import msvcrt,threading,shutil
    # A worker owns this byte for the whole job, including scheduled runs.
    with (Path(cfg['work'])/'portable.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return
        try:
            with db() as c:
                if c.execute('pragma quick_check').fetchone()[0]!='ok':raise sqlite3.DatabaseError('damaged index')
        except sqlite3.OperationalError:raise
        except sqlite3.DatabaseError:
            dbfile=root()/'moon.db'
            suffix='.damaged-'+str(time.time_ns())
            for name in ('moon.db','moon.db-journal','moon.db-wal','moon.db-shm'):
                file=root()/name
                if file.exists():file.rename(file.with_name(name+suffix))
            for f in sorted(root().glob('moon-????-??-??.backup'),reverse=True):
                try:
                    with contextlib.closing(sqlite3.connect(f.as_uri()+'?mode=ro',uri=True)) as c:
                        if c.execute('pragma quick_check').fetchone()[0]!='ok':continue
                    shutil.copy2(f,dbfile);break
                except (OSError,sqlite3.DatabaseError):continue
        interrupted()
        if not cfg.get('_volumes') and all(store.online(cfg,k) for k in store.ROOTS):
            store.save(cfg)
    def update():
        try:
            rebuild(cfg)
            if not (root()/('moon-'+today()+'.backup')).exists():backup()
        except Exception as ex:print('索引维护失败',type(ex).__name__)
    threading.Thread(target=update,daemon=True).start()


def cancel_queued(jid):
    """A stale selection must never cancel an already claimed job."""
    with db() as c:
        return bool(c.execute("UPDATE jobs SET state='已取消',changed=?,code=10 WHERE id=? AND state='排队中'",(now(),jid)).rowcount)

def claim_queued():
    # Serialize dequeue and cancellation across UI and worker processes.
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        item=c.execute("SELECT * FROM jobs WHERE state='排队中' ORDER BY id LIMIT 1").fetchone()
        if item is None:return None
        updated=c.execute("UPDATE jobs SET state='执行中',changed=?,pid=? WHERE id=? AND state='排队中'",(now(),os.getpid(),item['id']))
        return item if updated.rowcount==1 else None
