"""Preserve native word offsets when an available auto-caption track provides JSON3."""
import html,re
from types import SimpleNamespace

def parse(data):
    rows=[];words=[]
    for event in data['events']:
        segs=event.get('segs') or []
        text=' '.join(''.join(str(s.get('utf8','')) for s in segs).split())
        if not text or 'tStartMs' not in event:continue
        start=int(event['tStartMs'])
        if start<0:continue
        duration=max(0,int(event.get('dDurationMs',0)))
        rows.append(SimpleNamespace(start=start/1000,duration=duration/1000,text=text))
        if not any('tOffsetMs' in s for s in segs):continue
        for seg in segs:
            token=html.unescape(str(seg.get('utf8',''))).strip()
            if not token or len(token.split())!=1:continue
            pos=(start+int(seg.get('tOffsetMs',0)))/1000
            if pos>=0 and (not words or pos>words[-1][0]):words.append([pos,token])
    if not rows:raise ValueError('字幕为空')
    for i,row in enumerate(rows):
        if i+1<len(rows) and rows[i+1].start>row.start:
            gap=rows[i+1].start-row.start
            row.duration=min(gap,row.duration or gap)
        elif not row.duration:row.duration=2.0
    return rows,words

def fetch(tr):
    url=getattr(tr,'_url','')
    if not tr.is_generated or not url or '&exp=xpe' in url or not hasattr(tr,'_http_client') or 'fmt=' in url:
        return tr.fetch(),[]
    from youtube_transcript_api._transcripts import _raise_http_errors
    response=tr._http_client.get(url,params={'fmt':'json3'},timeout=18)
    _raise_http_errors(response,tr.video_id)
    try:return parse(response.json())
    except (ValueError,KeyError,TypeError,AttributeError):
        # The track may not support JSON3. Use the standard caption reader.
        return tr.fetch(),[]
