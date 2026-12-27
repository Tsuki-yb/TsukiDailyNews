import json,re
def check(d,items):
 flags=[];count=0
 for a in items:
  v=a['v'];prev=0
  for i,(s,e,en,zh) in enumerate(json.loads((d/(v+'.json')).read_text(encoding='utf8'))):
   count+=1
   if not (prev<=s<e and en.strip() and zh.strip()):flags.append(f'{v} {i+1} 时间轴或空行')
   prev=e
   nums=lambda t:re.findall(r'\d+(?:\.\d+)?',t.replace(',',''))
   if nums(en)!=nums(zh) or not re.search('[一-鿿]',zh):flags.append(f'{v} {i+1} {en} / {zh}')
 result=f'{len(items)} 条新闻，{sum(a["seconds"] for a in items)} 秒，{count} 段，{len(flags)} 处待核对（含数字换算及专名）'
 (d/'review.txt').write_text('\n'.join([result]+flags),encoding='utf8')
 print(result)
