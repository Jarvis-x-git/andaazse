"""Optional Colab GPU adapter. Input is a short local cooking video."""
import json,sys,gc,subprocess,hashlib
from pathlib import Path
from align import align

def process(path,language='auto'):
    import torch,whisper
    from PIL import Image
    from transformers import Qwen2_5_VLForConditionalGeneration,AutoProcessor
    if not torch.cuda.is_available():raise RuntimeError('Select a GPU runtime and rerun setup.')
    clip=Path(path).resolve()
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(clip)]))
    if not 0 < seconds <= 900:raise ValueError("Choose a video up to 15 minutes")
    with open(clip,'rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
    target=Path('runs')/h.hexdigest()[:16]
    target.mkdir(parents=True,exist_ok=True)
    speech=whisper.load_model('small',device='cuda')
    result=speech.transcribe(str(clip),task='translate',language=None if language=='auto' else language,temperature=0,condition_on_previous_text=False)
    segments=[dict(text=x['text'].strip(),start_s=x['start'],end_s=x['end']) for x in result['segments'] if x['text'].strip()]
    del speech;gc.collect();torch.cuda.empty_cache()
    (target/'speech.json').write_text(json.dumps(segments,indent=2))
    if not segments:raise ValueError('No speech detected. Check audio and language.')
    mid='Qwen/Qwen2.5-VL-3B-Instruct'
    model=Qwen2_5_VLForConditionalGeneration.from_pretrained(mid,torch_dtype=torch.float16,attn_implementation='sdpa').to('cuda').eval()
    proc=AutoProcessor.from_pretrained(mid)
    frames=[]
    prompt='Describe the visible action and texture in one short phrase. If objects are ambiguous, name their shape and color instead of guessing ingredients. No quantities. If unclear say unclear.'
    for t in range(0,int(duration+.999),3):
        file=target/f'frame_{t:03d}.jpg'
        subprocess.run(['ffmpeg','-loglevel','error','-y','-ss',str(t),'-i',str(clip),'-frames:v','1','-vf','scale=512:-2',str(file)],check=True)
        if not file.exists():continue
        img=Image.open(file).convert('RGB')
        msg=[{'role':'user','content':[{'type':'image','image':img},{'type':'text','text':prompt}]}]
        text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        batch=proc(text=[text],images=[img],padding=True,return_tensors='pt').to('cuda')
        with torch.inference_mode():
            ids=model.generate(**batch,max_new_tokens=40,do_sample=False)
        desc=proc.batch_decode(ids[:,batch.input_ids.shape[1]:],skip_special_tokens=True)[0].strip()
        print(t,desc,flush=True)
        frames.append(dict(timestamp_s=t,frame_key=file.name,description=desc))
    evidence=dict(clip_id=target.name,segments=segments,frames=frames)
    (target/'evidence.json').write_text(json.dumps(evidence,indent=2))
    matches=align(segments,frames,json.loads((Path(__file__).resolve().parents[1]/'models'/'model.json').read_text()))
    (target/'matches.json').write_text(json.dumps(matches,indent=2))
    print('Review',target/'matches.json')
if __name__=='__main__':process(*sys.argv[1:])
