"""Run with an explicitly installed ONNX Runtime provider. Never time a silent fallback."""
import argparse,json,time,platform
from pathlib import Path
import numpy as np
import onnxruntime as ort
from PIL import Image

def benchmark(model,provider,images):
    spec=json.loads(model.with_suffix('.json').read_bytes())
    width=spec['input_size']
    if provider not in ort.get_available_providers(): raise RuntimeError(ort.get_available_providers())
    so=ort.SessionOptions()
    so.intra_op_num_threads=3
    so.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
    so.enable_mem_pattern=False
    session=ort.InferenceSession(str(model),so,providers=[provider])
    if session.get_providers()[0]!=provider: raise RuntimeError('Provider unavailable')
    session.disable_fallback()
    times=[]
    for i,path in enumerate(images):
        with Image.open(path) as img:
            x=np.array(img.convert('RGB').resize((width,width),Image.Resampling.BILINEAR),np.float32)
        x=(x/255.-np.array(spec['mean'],np.float32))/np.array(spec['std'],np.float32)
        feed={'images':np.ascontiguousarray(x.transpose(2,0,1)[None])}
        start=time.perf_counter()
        boxes,logits=session.run(None,feed)
        elapsed=(time.perf_counter()-start)*1000
        if not (np.isfinite(boxes).all() and np.isfinite(logits).all()): raise ValueError('nonfinite')
        if i>=2: times.append(elapsed)
    if not times: raise ValueError('Need at least 3 validation images')
    result=dict(platform=platform.platform(),onnxruntime=ort.__version__,providers=session.get_providers(),
                architecture=spec['architecture'],samples=len(times),p50_ms=float(np.median(times)),
                p95_ms=float(np.percentile(times,95)),model_only_ms=times)
    model.with_suffix('.'+provider+'.json').write_text(json.dumps(result,indent=2))
    print(model,provider,result['p50_ms'],result['p95_ms'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('provider',choices=['DmlExecutionProvider','CoreMLExecutionProvider','CPUExecutionProvider'])
    p.add_argument('models',nargs='+',type=Path)
    p.add_argument('--images',type=Path,default=Path('tmp/screens-3000-500-500/valid'))
    args=p.parse_args()
    for model in args.models:
        benchmark(model,args.provider,sorted(args.images.glob('*.png'))[:12])

