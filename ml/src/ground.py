import json,math,re,unicodedata,sys,zipfile,html,base64
from pathlib import Path
from align import score,features
# Match written numerals with a unit, preserving ranges and fractions.
units={'kg':'kilograms? |kgs?','g':'grams?|gms?|g','ml':'millilit(?:er|re)s?|ml','L':'lit(?:er|re)s?|l','tbsp':'tablespoons?|tbsps?','tsp':'teaspoons?|tsps?','cup':'cups?','min':'minutes?|mins?','s':'seconds?|secs?','h':'hours?|hrs?'}
units['kg']='kilograms?|kgs?'
num=r'(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.]\d+)?)'
measure=re.compile(r'(?<![\w./])('+num+r'(?:\s*(?:-|–|to)\s*'+num+r')?)\s*('+'|'.join(units.values())+r')\b',re.I)
def measurements(t):
    for m in measure.finditer(t):
        unit=next(k for k,v in units.items() if re.fullmatch(v,m[2],re.I))
        value=re.sub(r'\s*(?:-|–|to)\s*','–',m[1])
        yield m, value+' '+unit,unit in ('min','s','h')
def norm(t):
    t=unicodedata.normalize('NFKD',t.lower()).encode('ascii','ignore').decode()
    return [x[:-1] if len(x)>3 and x.endswith('s') and not x.endswith('ss') else x for x in re.findall('[a-z]+',t)]
def keys(t):
    words=set(norm(measure.sub(' ',t)))-set('a an the is are for and or but we your them on out into this that some with now at just to you it until in of then little bit hot up pan good over along going can want use each add let put make sandwich regular'.split())
    return words|{'#'+q for _,q,_ in measurements(t)}
def cite(text,base,speech):
    target=keys(text)
    vocab=[keys(s['text']) for s in speech]
    weights={w: (6 if w.startswith('#') else 1+math.log((len(speech)+1)/(1+sum(w in v for v in vocab)))) for w in target}
    def rank(ids):
        found=set().union(*(vocab[i] for i in ids))
        distance=min(abs(ids[0]-base[0]),10) if base else 0
        conflict=0
        if any(k.startswith('#') for k in target):
            for j in ids:
                line=speech[j]['text']
                for m,q,is_time in measurements(line):
                    after=norm(re.sub(r'^\s*of\b','',line[m.end():],flags=re.I))[:2]
                    if '#'+q not in target and (is_time or not set(after)&target):conflict+=1
        return sum(weights[w] for w in sorted(target&found))-.55*len(ids)-3.0*conflict-.18*distance
    options=[list(range(i,j+1)) for i in range(len(speech)) for j in range(i,min(i+4,len(speech))) if speech[j]['end_s']-speech[i]['start_s']<=18]
    if not options:return base
    best=max(options,key=rank)
    if not base:return best if rank(best)>1 else []
    if any(re.search(r'\b(?:been|already|previously)\b',speech[j]['text'],re.I) for j in base):return base
    if rank(best)>rank(base)+.35 and rank(best)>1:
        if set(best).isdisjoint(base) and len(target&set().union(*(vocab[i] for i in best)))/max(1,len(target))<.55:return base
        return best
    return base
def process(root):
    read=lambda k:json.loads((root/(k+'.json')).read_text())
    ev,d=read('evidence'),read('generated')
    model=json.loads((Path(__file__).resolve().parents[1]/'models'/'model.json').read_text())
    speech=ev['segments']
    ingredients=[{'name':x.strip(),'quantity':None,'mentions':[]} for x in d['ingredients'] if isinstance(x,str) and x.strip()]
    records=[]
    for i,s in enumerate(speech):
        for match,q,duration in measurements(s['text']):
            tail=re.sub(r'^\s*(?:of\s+)?','',s['text'][match.end():],flags=re.I)
            tail=norm(tail)
            candidates=[a for a in ingredients if norm(a['name']) and tail[:len(norm(a['name']))]==norm(a['name'])] if not duration else []
            a=max(candidates,key=lambda x:len(x['name'])) if candidates else None
            entry=dict(value=q,speech_id=i,kind='duration' if duration else 'amount',ingredient=a['name'] if a else None,quote=s['text'])
            records.append(entry)
            if a:a['mentions'].append(entry)
    for a in ingredients:
        name=norm(a['name'])
        hits=[i for i,s in enumerate(speech) if name and (' '+' '.join(name)+' ') in (' '+' '.join(norm(s['text']))+' ')]
        a['speech_ids']=hits
        if len(a['mentions'])==1 and not any(j<a['mentions'][0]['speech_id'] or re.search(r'\b(?:add|more|another|extra|remaining)\b',speech[j]['text'],re.I) for j in hits if j!=a['mentions'][0]['speech_id']):a['quantity']=a['mentions'][0]['value']
        if a['mentions'] and not a['quantity']:a['note']='Multiple mentions. Check separate additions. No total inferred.'
    available={p.name for p in root.glob('frame_*.jpg') if re.fullmatch(r'frame_\d+\.jpg',p.name)}
    steps=[];warnings=[]
    for n,x in enumerate(d['steps'],1):
        if not isinstance(x,dict) or not isinstance(x.get('instruction'),str):warnings.append(f'Invalid row {n}');continue
        t=x['instruction']
        raw=x.get('speech_ids',[])
        base=sorted({j for j in raw if type(j)==int and 0<=j<len(speech)}) if isinstance(raw,list) else []
        ids=cite(t,base,speech)
        if ids and ids[-1]+1<len(speech):
            j=ids[-1]+1
            if any(r['kind']=='duration' and r['speech_id']==j for r in records) and re.search(r'\bafter\b',speech[j]['text'],re.I) and len(keys(t)&keys(speech[j]['text']))>=1:ids.append(j)
        if not ids:warnings.append(f'No citation for step {n}');continue
        a,b=speech[ids[0]]['start_s'],speech[ids[-1]]['end_s']
        quote=' '.join(speech[i]['text'] for i in ids)
        supported={r['value'] for r in records if r['speech_id'] in ids}
        flags=[]
        if len(keys(t)&keys(quote)) < .4*max(1,len(keys(t))):flags.append('Check transcript alignment')
        if any(q not in supported for _,q,_ in measurements(t)):flags.append('Unconfirmed number in instruction')
        if re.search(r'\d',measure.sub('',t)):flags.append('Check unparsed number')
        if re.search(r"\b(?:been|already|previously)\b",quote,re.I):flags.append('Check whether this was already prepared')
        candidates=[]
        for f in ev['frames']:
            moment=f['timestamp_s']
            gap=min(max(0,speech[i]['start_s']-moment,moment-speech[i]['end_s']) for i in ids)
            if gap>1.5:continue
            text=f['description']
            p=score(model,features(t,text))
            # Time is a separate heuristic, not a calibrated probability.
            rank=p*.35+.65/(1+abs(moment-(a+b)/2))-.45*gap
            candidates.append(dict(**f,available=f['frame_key'] in available,score=round(p,4),rank=round(rank,4)))
        candidates.sort(key=lambda c:-c['rank'])
        top=candidates[:2]
        if not top or not top[0]['available']:flags.append('Missing primary image')
        if not top or top[0]['score']<model['threshold']:flags.append('Weak caption match')
        steps.append(dict(row=n,instruction=t,original_speech_ids=base,speech_ids=ids,start_s=a,end_s=b,quote=quote,measurements=[r['value'] for r in records if r['speech_id'] in ids],candidate_frames=top,flags=flags,needs_review=True))
    if not steps:raise ValueError('No usable steps.')
    steps.sort(key=lambda x:x['start_s'])
    missing=[f['timestamp_s'] for f in ev['frames'] if f['frame_key'] not in available]
    result=dict(clip_id=ev['clip_id'],title=str(d['title']),ingredients=ingredients,steps=steps,measurements=records,warnings=warnings,unavailable_frame_times=missing)
    (root/'recipe.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    return result
def render(root):
    d=process(root); h=html.escape
    def stamp(t):return f'{int(t)//60:02d}:{int(t)%60:02d}'
    page=['''<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Andaaz Se • Recipe review</title>
<style>*{box-sizing:border-box}body{max-width:960px;margin:auto;padding:3vw;background:#f6f3ec;color:#213834;font:16px/1.5 system-ui}header{border-bottom:1px solid #a3aba0;padding-bottom:20px}b,small{color:#a24519;font-weight:700;letter-spacing:.04em}h1,h2{font-family:Georgia,serif;line-height:1.15}h1{font-size:clamp(34px,6vw,56px);margin:16px 0}article{padding:22px;background:white;margin:18px 0;border-radius:16px;break-inside:avoid}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}figure{margin:0;padding:12px;background:#f8f6f2}img{display:block;max-width:100%;height:220px;object-fit:contain;margin:auto}figcaption,summary{font-size:14px}summary{cursor:pointer}blockquote{margin:12px 0;padding:10px;border-left:3px solid #bdc9b4}aside{padding:12px;background:#ffebce;margin:10px 0}li{margin-bottom:5px}footer{margin:2em 0}</style><header><b>ANDAAZ SE &nbsp; / &nbsp; RECIPE REVIEW</b>''',f"<h1>{h(d['title'])}</h1>","Draft from the recording. Check the quoted speech and pictures before using each step. Video timestamps are not cooking durations.</header><h2>Ingredients</h2><ul>"]
    for x in d['ingredients']:
        value=x['quantity'] or 'Amount unspecified'
        if x.get('note'):value='Separate mention · '+', '.join(m['value']+' in speech #'+str(m['speech_id']) for m in x['mentions'])+' · total unknown'
        if not x['speech_ids']:value+=' · check name against speech'
        page.append(f"<li>{h(x['name'])} — {h(value)}</li>")
    page.append('</ul><details><summary>All measurements and their sources</summary>')
    for m in d['measurements']:page.append(f"<p><b>{h(m['value'])}</b> · #{m['speech_id']} {h(m['quote'])}</p>")
    page.append('</details>')
    if d['unavailable_frame_times']:page.append(f"<aside>{len(d['unavailable_frame_times'])} source frames are absent from this archive. Missing images cannot be verified.</aside>")
    for n,s in enumerate(d['steps'],1):
        page.append(f"<article><small>STEP {n:02d} &nbsp; / &nbsp; {stamp(s['start_s'])}–{stamp(s['end_s'])}</small><h2>{h(s['instruction'])}</h2>")
        if s['measurements']:page.append('<b>In the narration · '+h(' · '.join(s['measurements']))+'</b>')
        page.append(f"<blockquote>{h(s['quote'])}</blockquote><p>Speech IDs {s['original_speech_ids']} → {s['speech_ids']}</p>")
        if s['flags']:page.append('<aside>'+h(' · '.join(s['flags']))+'</aside>')
        page.append('<div class=grid>')
        for f in s['candidate_frames']:
            img='Image unavailable'
            if f['available']:
                uri=base64.b64encode((root/f['frame_key']).read_bytes()).decode()
                img=f'<img alt="Candidate frame" src="data:image/jpeg;base64,{uri}">'
            page.append(f"<figure>{img}<figcaption><b>{stamp(f['timestamp_s'])}</b> · Unverified caption · {h(f['description'])}</figcaption></figure>")
        page.append('</div></article>')
    page.append('<footer>Review all steps. Speech references and images are heuristic suggestions. Numbers are extracted from the transcript and may contain transcription errors.</footer></html>')
    (root/'recipe.html').write_text(''.join(page),encoding='utf8')
    with zipfile.ZipFile(root/'Andaaz_V2.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in root.iterdir():
            if p.name in ['recipe.html','recipe.json','matches.json','generated.json','raw.txt','evidence.json'] or re.fullmatch('frame_[0-9]+[.]jpg',p.name):z.write(p,p.name)
    print(len(d['steps']),'steps;',len(d['measurements']),'measurements;',len(d['unavailable_frame_times']),'missing images')
if __name__=='__main__':render(Path(sys.argv[1]))
