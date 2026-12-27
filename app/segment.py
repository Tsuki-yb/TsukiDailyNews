import re
weak=set('a an the my his her their this these those both some any of for in on at from by into to with about between and but or as if that than is are was were will would have has had can could should may might not very more most which who whose so its our your new'.split())
def segment(rows,native=None):
 words=[]
 for i,(a,b,t) in enumerate(rows):
  if i+1<len(rows):b=min(b,rows[i+1][0])
  parts=t.split();weights=[max(2,len(x.strip('.,!?')))**.6 for x in parts]
  for j,x in enumerate(parts):
   words.append((a+(b-a)*sum(weights[:j])/sum(weights),a+(b-a)*sum(weights[:j+1])/sum(weights),x))
 if native:
  import bisect
  stamps=[float(t) for t,_ in native]
  offset=0
  for i,(start,end,text) in enumerate(rows):
   if i+1<len(rows):end=min(end,rows[i+1][0])
   parts=text.split()
   seq=native[bisect.bisect_left(stamps,start):bisect.bisect_left(stamps,end)]
   if len(seq)==len(parts) and [v for _,v in seq]==parts and all(start<=t<end and (not j or seq[j-1][0]<t) for j,(t,_) in enumerate(seq)):
    for j,(t,word) in enumerate(seq):
     words[offset+j]=(t,seq[j+1][0] if j+1<len(seq) else end,word)
   offset+=len(parts)
 n=len(words);cost=[0]+[1e12]*n;prev=[0]*(n+1)
 for j in range(1,n+1):
  last=words[j-1][2];after=words[j][2] if j<n else ''
  stop=bool(re.search(r'[.?!]["”]*$',last)) and not re.fullmatch(r'(?:Mr|Ms|Mrs|Dr|Prof|St|[A-Z]|(?:[A-Z]\.)+[A-Z])\.',last)
  cut=0 if stop or not after or after=='>>' else 2 if last.endswith((',',':',';')) else 4 if after.lower() in 'and but which who when with where while because if as that so although'.split() else 10
  if after and not stop and last.lower() in weak:cut+=22
  if last=='>>' or (last.istitle() and after.istitle() and not stop):cut+=20
  size=0
  for i in range(j-1,max(-1,j-24),-1):
   size+=len(words[i][2])+1;duration=words[j-1][1]-words[i][0]
   if i<j-1 and (size>89 or duration>6.8 or words[i+1][0]-words[i][1]>.72 or words[i+1][2]=='>>'):break
   if i<j-1 and re.search(r'[.!?]["”]*$',words[i][2]) and not re.fullmatch(r'(?:Mr|Ms|Mrs|Dr|Prof|St|[A-Z]|(?:[A-Z]\.)+[A-Z])\.',words[i][2]):break
   score=cost[i]+cut+3+((size-59)/23)**2+max(0,1.25-duration)*8+max(0,duration-5.6)*3
   if score<cost[j]:cost[j]=score;prev[j]=i
 result=[]
 while n:
  i=prev[n];result.append([round(words[i][0],3),round(words[n-1][1],3),' '.join(x[2] for x in words[i:n])]);n=i
 result.reverse()
 assert ' '.join(x[2] for x in result)==' '.join(' '.join(x[2].split()) for x in rows)
 assert all(a<b and (not i or result[i-1][1]<=a) for i,(a,b,t) in enumerate(result))
 return result
