"""Portable speech-to-step scorer. No third-party inference dependencies."""
import math, re, json
from pathlib import Path
from collections import Counter
from functools import lru_cache
STOP=set("a an the this that these those to in on of with and or as from i you it we they he she is are was at for into then now just so here there our your my its going gonna all some little bit let really very do be have can will up out about until want like nice when them what more".split())
GROUPS=['add pour put daal daalo dalo डाल डालो','stir mix combine hilao milao मिलाओ','carrot carrots gajar गाजर','milk doodh dudh दूध','sugar cheeni chini चीनी','cardamom elaichi इलायची','ghee घी','roast bhuno भूनो','oil tel तेल','salt namak नमक','chop cut slice kaato','heat warm garam','almond badam','water pani paani पानी']
MAP={w:g.split()[0] for g in GROUPS for w in g.split()}
def norm(w):
    if w in MAP:return MAP[w]
    if w.isascii():
        for suffix in ('ing','ed','s'):
            if w.endswith(suffix) and len(w)>len(suffix)+3:
                w=w[:-len(suffix)]
                if suffix!='s' and w[-1]==w[-2]:w=w[:-1]
                break
    return MAP.get(w,w)
@lru_cache(maxsize=4096)
def tokens(s):
    return tuple(norm(w) for w in re.findall('[a-z]+|[ऀ-ॿ]+',s.lower()) if w not in STOP)
def grams(words):
    return Counter(w[i:i+3] for w in words for i in range(len(w)-2))
def cosine(a,b):
    return sum(a[k]*b[k] for k in a.keys() & b.keys())/max(1,math.sqrt(sum(x*x for x in a.values())*sum(x*x for x in b.values())))
names=['word_cos','char_cos','step_coverage','speech_coverage','jaccard','shared_log','adjacent_overlap','first_step_word','max_word_length','speech_log','step_log']
def features(text,desc):
    x,y=tokens(text),tokens(desc)
    a,b=set(x),set(y)
    shared=a&b
    n=len(shared)
    return [cosine(Counter(x),Counter(y)),cosine(grams(x),grams(y)),n/max(1,len(b)),n/max(1,len(a)),n/max(1,len(a|b)),math.log1p(n),len(set(zip(x,x[1:])) & set(zip(y,y[1:]))),int(bool(y) and y[0] in a),max(map(len,shared),default=0),math.log1p(len(x)),math.log1p(len(y))]
def score(model,x):
    assert model['features']==names
    z=model['bias']+sum(w*v for w,v in zip(model['weights'],x))
    return 1/(1+math.exp(-max(-60,min(60,z))))
def align(segments,frames,model,window=8):
    results=[]
    for i,s in enumerate(segments):
        a,b=s['start_s'],s['end_s']
        if not 0<=a<=b: raise ValueError('Invalid transcript timestamps')
        candidates=[]
        for f in frames:
            t=f['timestamp_s']
            if t<0:raise ValueError('Negative frame timestamp')
            if a-window<=t<=b+window and tokens(f['description']) and tokens(s['text']):
                candidates.append((score(model,features(s['text'],f['description'])),-abs(t-(a+b)/2),f))
        candidates.sort(key=lambda x:x[:2],reverse=True)
        best=candidates[0][0] if candidates else None
        ok=best is not None and best>=model['threshold']
        results.append(dict(**s,segment_id=i,frame=candidates[0][2] if ok else None,
            score=best,quantity=None,needs_review=True,
            status='candidate' if ok else 'unmatched'))
    return results
if __name__=='__main__':
    import sys
    data=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
    model=json.loads(Path(sys.argv[2] if len(sys.argv)>2 else Path(__file__).resolve().parents[1]/'models'/'model.json').read_text())
    print(json.dumps(align(data['segments'],data['frames'],model),indent=2,ensure_ascii=False))
