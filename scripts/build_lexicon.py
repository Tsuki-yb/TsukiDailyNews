import sqlite3,csv,re,zipfile,json,collections
from pathlib import Path
P=Path(__file__).resolve().parent
W=P.parent/'components'/'lex'
if not (W/'stardict.csv').is_file():raise SystemExit('Missing components/lex/stardict.csv')
if (W/'moonlex.sqlite').exists():raise SystemExit('Use a clean output directory or back up the previous dictionary first.')
db=sqlite3.connect(W/'moonlex.sqlite')
db.executescript('pragma journal_mode=off;pragma synchronous=off;pragma temp_store=memory;pragma cache_size=-200000;drop table if exists lex;drop table if exists forms;create table lex(k text primary key,zh text,en text,ipa text,tags text,rank int,src text) without rowid;create table forms(k text,lemma text,primary key(k,lemma)) without rowid;')
def norm(w):return ' '.join(w.lower().replace('’',"'").split())
def insert(k,zh,en,ipa,tags,rank,src):
 db.execute("insert into lex values(?,?,?,?,?,?,?) on conflict(k) do update set zh=trim(zh||char(10)||excluded.zh),en=trim(en||char(10)||excluded.en),src=case when instr(src,excluded.src) then src else src||'+'||excluded.src end",(k,zh,en,ipa,tags,rank,src))
tags=collections.Counter()
with (W/'stardict.csv').open(encoding='utf-8-sig',newline='') as f:
 for row in csv.DictReader(f):
  k=norm(row['word'])
  if not k:continue
  zh=row['translation'].replace('\\n','\n');en=row['definition'].replace('\\n','\n')
  tags.update(row['tag'].split())
  if zh or en:insert(k,zh,en,row['phonetic'],row['tag'],int(row['frq'] or row['bnc'] or 0),'EC')
  for x in row['exchange'].split('/'):
   t,_,val=x.partition(':');val=norm(val)
   if val and val!=k and t in ('p','d','i','3','s','r','t','0'):
    db.execute('insert or ignore into forms values(?,?)',(k,val) if t=='0' else (val,k))
db.commit();print(tags,flush=True)
if (W/'wn.zip').exists():
 z=zipfile.ZipFile(W/'wn.zip')
 (W/'wordnet-license.txt').write_bytes(z.read('wordnet/LICENSE'))
 for typ in ('noun','verb','adj','adv'):
  for raw in z.open('wordnet/data.'+typ):
   if not raw[:1].isdigit():continue
   head,_,desc=raw.decode('utf8').partition('|');a=head.split()
   for x in a[4:4+2*int(a[3],16):2]:
    k=norm(re.sub(r'\((?:a|p|ip)\)$','',x.replace('_',' ')))
    insert(k,'',typ+'. '+desc.strip(),'','',0,'WN')
  for raw in z.open('wordnet/'+typ+'.exc'):
   a=raw.decode().replace('_',' ').split()
   for x in a[1:]:db.execute('insert or ignore into forms values(?,?)',(a[0],x))
for line in (P/'webterms.txt').read_text('utf-8-sig').splitlines():
 if not line.strip():continue
 term,zh=line.rsplit(' ',1);insert(norm(term),'[补充] '+zh,'','','',0,'TS')
db.commit()
stats=dict(db.execute('select src,count(*) from lex group by src'))
for k,q in [('total','1'),('multi',"k like '% %'"),('zh',"zh glob '*[一-龥]*'"),('tag',"tags<>''"),('rank','rank>0'),('web',"zh like '%[网络]%'")]:
 stats[k]=db.execute('select count(*) from lex where '+q).fetchone()[0]
stats['forms']=db.execute('select count(distinct k) from forms').fetchone()[0]
print(stats);(W/'stats.json').write_text(json.dumps(stats))
db.execute('vacuum');db.close()
