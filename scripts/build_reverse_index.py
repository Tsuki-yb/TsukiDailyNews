from pathlib import Path
import sqlite3,re
W=Path(__file__).resolve().parents[1]/'components'/'lex'
if not (W/'moonlex.sqlite').is_file():raise SystemExit('Build the English dictionary first.')
if (W/'search.sqlite').exists():raise SystemExit('Back up the previous search database first.')
db=sqlite3.connect(W/'search.sqlite')
db.executescript('pragma synchronous=off;pragma journal_mode=off;pragma cache_size=-220000;pragma temp_store=memory;drop table if exists rev;create table rev(z text,k text,score integer,primary key(z,score,k)) without rowid;')
source=sqlite3.connect((W/'moonlex.sqlite').as_uri()+'?mode=ro',uri=True)
def terms():
 for k,zh,rank,tags,src in source.execute("select k,zh,rank,tags,src from lex where length(k)<=55 and zh<>''"):
  if not k or not k[0].isascii() or not k[0].isalpha():continue
  s=(0 if 'TS' in src else 1 if tags else 2 if rank else 3 if 'WN' in src else 5 if zh.startswith('[网络]') else 4)*100000+min(99999,rank or 50000+len(k))
  for z in set(re.findall('[一-龥]{1,20}',re.sub(r'\[[^\]]*\]|【[^】]*】','',zh[:450]))):
   if z not in ('的','了','和','在','与','或','网络','及'):yield z,k,s
db.executemany('insert or ignore into rev values(?,?,?)',terms());db.commit()
db.execute('vacuum');print(db.execute('select count(*) from rev').fetchone(),flush=True)
