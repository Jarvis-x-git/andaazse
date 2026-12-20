import json, sys
from pathlib import Path
import numpy as np,subprocess,io,re,os
from PIL import Image,ImageOps
from scipy import ndimage as nd
def boxes(im):
    r,g,b=np.asarray(im.convert('RGB'),dtype=float).transpose(2,0,1)
    mask=(r>163)&(g>150)&(b<202)&(g-b>39)&(abs(r-g)<52)
    blobs,n=nd.label(nd.binary_closing(mask,np.ones((3,7))))
    for y,x in nd.find_objects(blobs):
        h,w=y.stop-y.start,x.stop-x.start
        if h>=10 and w>60 and w>3*h and mask[y,x].mean()>.42:
            yield im.crop((x.start,y.start,x.stop,y.stop))
def read(im):
    buf=io.BytesIO()
    ImageOps.expand(im,border=20,fill=255).save(buf,format='PNG')
    return subprocess.check_output(['tesseract','stdin','stdout','--psm','7','-l','eng'],input=buf.getvalue(),stderr=subprocess.DEVNULL,env=dict(os.environ,OMP_THREAD_LIMIT='1')).decode().strip()
def ocr(im):
    for crop in boxes(im):
        crop=crop.convert('L').resize((crop.width*4,crop.height*4),Image.Resampling.LANCZOS)
        yield [read(crop.point(lambda v: 255 if v>level else 0)) for level in (145,180,200)]
from collections import Counter
def scan(im):
    found=[]; uncertain=0
    for options in ocr(im):
        lines=[re.sub(r'\s*,\s*',', ',x.strip(' |,.:;')) for x in options]
        votes=Counter(x for x in lines if re.search(r'\d\s*(?:cups?|tbsp|tsp|kg|ml|g|l)\b',x,re.I))
        if votes and votes.most_common(1)[0][1]>=2:found.append(votes.most_common(1)[0][0])
        else: uncertain+=1
    return found,uncertain


def audit_folder(root):
    root=Path(root)
    recipe=json.loads((root/'recipe.json').read_text(encoding='utf8'))
    results=[]
    for path in sorted(root.glob('frame_*.jpg')):
        key=path.name
        if not re.fullmatch(r'frame_[0-9]+[.]jpg',key):continue
        with Image.open(path) as im:
            text,weak=scan(im.convert('RGB'))
        if text or weak:
            results.append(dict(frame=key,seconds=int(key[6:-4]),candidates=text,unreadable_regions=weak))
    # Keep spoken and visual measurements separate. Mark possible mismatches for a person.
    pattern=r'(\d+/\d+|\d+(?:\.\d+)?)\s*(cups?|tbsp|tsp|kg|ml|g|l)\s+([a-zA-Z ]+)'
    checks=[]
    for row in results:
        for label in row['candidates']:
            for value,unit,name in re.findall(pattern,label,re.I):
                key=name.strip().lower()
                q=value+' '+unit.lower().rstrip('s')
                match=next((x for x in recipe['ingredients'] if key and (x['name'].lower()==key or x['name'].lower().endswith(' '+key))),None)
                old=match.get('quantity') if match else None
                status='missing ingredient' if match is None else 'no prior amount' if old is None else 'same text' if old.lower()==q else 'possible conflict'
                checks.append(dict(seconds=row['seconds'],ingredient=key,screen=q,generated=old,status=status))
                print(key,q,'| previous',old,'|',status)
    audit=dict(clip_id=recipe['clip_id'],labels=results,checks=checks,notes='Unverified OCR. Yellow labels only. Amounts are compared as text. Review uncertain regions and any unit differences.')

    (root/'checks.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
    return audit

if __name__=='__main__':
    audit_folder(sys.argv[1])
