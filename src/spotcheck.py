"""Visual sanity check of ONNX exports on a fixed validation slice, never the test set."""
import json,math,sys
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
import onnxruntime as ort

def decode(boxes,logits,w,h,threshold,classes):
    if boxes.shape!=(1,300,4) or logits.shape!=(1,300,classes+1):
        raise ValueError('Unexpected tensor shape')
    if not np.isfinite(boxes).all() or not np.isfinite(logits).all():
        raise ValueError('Nonfinite model output')
    scores=1/(1+np.exp(-np.clip(logits[0,:,:classes],-60,60)))
    for i in np.flatnonzero(scores.max(1)>=threshold):
        cx,cy,bw,bh=boxes[0,i]
        x1=max(0,math.floor(w*(cx-bw/2)))
        y1=max(0,math.floor(h*(cy-bh/2)))
        x2=min(w,math.ceil(w*(cx+bw/2)))
        y2=min(h,math.ceil(h*(cy+bh/2)))
        if x1<x2 and y1<y2:
            yield [x1,y1,x2,y2],float(scores[i].max())

def check(model):
    folder=Path('tmp/screens-3000-500-500/valid')
    spec=json.loads(model.with_suffix('.json').read_bytes())
    go=ort.SessionOptions()
    go.intra_op_num_threads=3
    sess=ort.InferenceSession(str(model),sess_options=go,providers=['CPUExecutionProvider'])
    samples=[]
    dest=model.parent/'spotcheck'
    dest.mkdir(exist_ok=True)
    ds=json.loads((folder/'annotations.json').read_bytes())
    for im in ds['images'][:20]:
        filename=im['file_name']
        with Image.open(folder/filename) as image:
            image=image.convert('RGB')
        s=spec['input_size']
        x=np.asarray(image.resize((s,s),Image.Resampling.BILINEAR),np.float32)/255
        x=(x-np.array(spec['mean'],np.float32))/np.array(spec['std'],np.float32)
        boxes,logits=sess.run(None,{'images':np.ascontiguousarray(x.transpose(2,0,1)[None])})
        pred=list(decode(boxes,logits,*image.size,.30,len(spec['labels'])))
        truth=[a['bbox'] for a in ds['annotations'] if a['image_id']==im['id']]
        mask=np.zeros((image.height,image.width),dtype=bool)
        for (x1,y1,x2,y2),_ in pred:
            mask[y1:y2,x1:x2]=True
        padded=np.zeros_like(mask)
        for (x1,y1,x2,y2),_ in pred:
            padded[max(0,y1-5):y2+5,max(0,x1-8):x2+8]=True
        padded_count=sum(bool(padded[t:t+h,l:l+w].all()) for l,t,w,h in truth)
        covered=sum(bool(mask[t:t+h,l:l+w].all()) for l,t,w,h in truth)
        draw=ImageDraw.Draw(image)
        for l,t,w,h in truth: draw.rectangle((l,t,l+w-1,t+h-1),outline='#257dd8',width=2)
        for (x1,y1,x2,y2),score in pred: draw.rectangle((x1,y1,x2-1,y2-1),outline='#ff385d',width=2)
        image.save(dest/filename)
        samples.append(dict(file=filename,fully_covered=covered,padded_covered=padded_count,pixels=int(mask.sum()),padded_pixels=int(padded.sum()),labels=len(truth),predictions=len(pred),max_confidence=float(1/(1+np.exp(-logits[0,:,:-1].max())))))
    (dest/'samples.json').write_text(json.dumps(samples,indent=2))
    page='<meta charset="utf-8"><style>body{font:16px Segoe UI;margin:32px;background:#ecf1f8}img{max-width:100%}header{position:sticky;top:0;background:white;padding:16px}</style>'
    page+='<header>'+spec['architecture']+' · validation only · <b style="color:#257dd8">Blue labels</b> · <b style="color:#dc1648">Red predictions ≥ 0.30</b> · no filtering by class</header>'
    page+=''.join('<p>{file} · {labels} labelled regions · {predictions} predictions</p><img loading="lazy" src="{file}">'.format(**item) for item in samples)
    (dest/'index.html').write_text(page,encoding='utf8')
    print(spec['architecture'],sum(i['labels']>0 and i['predictions']==0 for i in samples),'PII screens with no predictions, out of',sum(i['labels']>0 for i in samples))

if __name__=='__main__':
    for arg in sys.argv[1:]: check(Path(arg))

