"""Produce a local JSONL of mask geometry and timings. No text or screenshots exported."""
import argparse,json,os,time,hashlib
from pathlib import Path
from PIL import Image
from redact import Detector,native_ocr,fuse,load_vision
from ocr_worker import scaled,WindowsOCR
from detect import CompactDetector
import atexit

def local(base,name):
    path=(base/name).resolve()
    if not path.is_relative_to(base.resolve()): raise ValueError('Path outside input directory')
    return path

def predict(item,base,detector,vision,traces,reader=native_ocr,strict=False):
    with Image.open(local(base,item['file_name'])) as raw:
        if raw.format!='PNG' or raw.getexif().get(274,1)!=1 or getattr(raw,'is_animated',False):
            raise ValueError('Expected a single upright PNG')
        image=raw.convert('RGB')
    if image.size!=(item['width'],item['height']): raise ValueError('Bad image size')
    streams={}
    frame=None
    start=time.perf_counter()
    if traces:
        frame=str(item['id'])
        for key in ('ocr','ax'):
            path=local(traces,frame+'.'+key+'.json')
            if path.exists(): streams[key]=json.loads(path.read_bytes())
    if 'ocr' not in streams:
        ocr_image=scaled(image)
        trace=reader(ocr_image)
        if (trace['width'],trace['height'])!=ocr_image.size: raise ValueError('OCR size mismatch')
        trace['frame_id']=frame
        streams['ocr']=trace
    middle=time.perf_counter()
    boxes=[]
    fuse(image,streams,detector,vision,frame,painted=boxes,strict=strict)
    end=time.perf_counter()
    return dict(boxes=sorted(set(boxes)),ms=round(1000*(end-start),3),
                input_ms=round(1000*(middle-start),3),sources=sorted(streams))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('dataset',type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--traces',type=Path)
    p.add_argument('--strict',action='store_true')
    p.add_argument('--compact',action='store_true')
    p.add_argument('--model',choices=['nano','small','nano3','off'],default='nano3')
    args=p.parse_args()
    if os.name=='nt' and args.out.resolve().drive.upper()!='D:': p.error('Output must be on D:')
    blob=(args.dataset/'annotations.json').read_bytes()
    images=json.loads(blob)['images']
    if not images or any(type(i['id'])!=int for i in images) or len(set(i['id'] for i in images))!=len(images):
        raise ValueError('Expected unique integer IDs')
    args.out.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    detector=CompactDetector() if args.compact else Detector()
    model=args.model
    vision=load_vision(model)
    reader=native_ocr
    if os.name=='nt':
        reader=WindowsOCR()
        atexit.register(reader.close)
    meta=dict(index_sha256=hashlib.sha256(blob).hexdigest(),model=model,strict=args.strict,compact=args.compact,init_s=time.perf_counter()-start,
              frames=len(images),traces_enabled=bool(args.traces),threshold=vision.threshold if vision else None)
    (args.out/'run.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    with (args.out/'masks.jsonl').open('x',encoding='utf8') as f:
        for n,item in enumerate(images,1):
            try:
                row=predict(item,args.dataset,detector,vision,args.traces,reader,args.strict)
            except Exception as exc:
                row={'error':type(exc).__name__}
                print('Withheld',n,row['error'],flush=True)
            f.write(json.dumps(dict(id=item['id'],**row))+'\n')
            f.flush()
            if n==1 or n%10==0: print(n,len(images),round(time.perf_counter()-start,1),flush=True)
if __name__=='__main__': main()
