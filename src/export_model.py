"""Static batch-one export and CPU parity/latency smoke test on validation inputs."""
import sys, json, time, platform
from pathlib import Path
import torch, numpy as np, onnxruntime as ort
from fit import RFDETRNano,RFDETRSmall,Screens,MEAN,STD
ROOT=Path(__file__).resolve().parents[1]

def export(path):
    ck=torch.load(path,map_location='cpu',weights_only=True)
    arch=ck['model']
    width=ck['size']
    wrapper={'nano':RFDETRNano,'small':RFDETRSmall}[arch](device='cpu',pretrain_weights=None,num_classes=len(ck['labels']))
    model=wrapper.model.model.eval()
    model.load_state_dict(ck['state'],strict=True)
    ds=Screens(ROOT/'tmp/screens-3000-500-500/valid',width,12,100)
    assert ds.categories==ck['labels']
    sample=[ds[i][0].unsqueeze(0) for i in range(len(ds))]
    target=path.with_suffix('.onnx')
    with torch.no_grad():
        baseline=model(sample[0])
        model.export()
        boxes,logits=model(sample[0])
        assert boxes.shape==(1,300,4) and logits.shape==(1,300,len(ds.categories)+1)
        print('native/export max difference',float((baseline['pred_boxes']-boxes).abs().max()),float((baseline['pred_logits']-logits).abs().max()))
        torch.onnx.export(model,sample[0],str(target),opset_version=17,dynamo=False,
                          input_names=['images'],output_names=['boxes','logits'])
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(target),sess_options=opts,providers=['CPUExecutionProvider'])
    timings=[]
    diffs=[]
    for i,x in enumerate(sample):
        feed={'images':x.numpy()}
        t=time.perf_counter()
        outputs=session.run(None,feed)
        if i>=2: timings.append(1000*(time.perf_counter()-t))
        if not all(np.isfinite(y).all() for y in outputs): raise ValueError('Non-finite ONNX tensor')
        if i<3:
            with torch.no_grad(): expected=model(x)
            diffs.append([float(np.max(np.abs(a.numpy()-b))) for a,b in zip(expected,outputs)])
    report={'architecture':arch,'train_count':ck['train_count'],'epoch':ck['epoch'],'labels':ck['labels'],
            'input_size':width,'mean':MEAN.flatten().tolist(),'std':STD.flatten().tolist(),
            'box_format':'normalized cxcywh','activation':'sigmoid over label channels only',
            'bytes':target.stat().st_size,'platform':platform.platform(),'provider':session.get_providers(),
            'available':ort.get_available_providers(),'threads':3,'model_only_ms':timings,
            'p50_ms':float(np.median(timings)),'p95_ms':float(np.percentile(timings,95)),
            'max_abs_differences_boxes_logits':diffs}
    target.with_suffix('.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)

if __name__=='__main__':
    for file in sys.argv[1:]: export(Path(file))

