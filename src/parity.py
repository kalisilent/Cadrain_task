"""Check whether per-index ONNX drift is just a permutation of the object queries."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
import torch,onnxruntime as ort
from fit import RFDETRNano,RFDETRSmall,Screens
from spotcheck import decode

def compare(a,b):
    def features(pred):
        return np.column_stack((pred[0][0],expit(pred[1][0,:,:12])))
    x,y=features(a),features(b)
    row,col=linear_sum_assignment(cdist(x,y,'cityblock'))
    delta=abs(x[row]-y[col])
    high=(np.maximum(x[row,4:].max(1),y[col,4:].max(1))>=.30)
    return dict(moved=int((row!=col).sum()),max_box=float(delta[:,:4].max()),max_score=float(delta[:,4:].max()),
                accepted=int(high.sum()),max_accepted=float(delta[high].max(initial=0)),
                count_change=int((y[:,4:].max(1)>=.30).sum()-(x[:,4:].max(1)>=.30).sum()))

def audit(path):
    ck=torch.load(path,map_location='cpu',weights_only=True)
    cls=RFDETRNano if ck['model']=='nano' else RFDETRSmall
    model=cls(device='cpu',pretrain_weights=None,num_classes=12).model.model.eval()
    model.load_state_dict(ck['state'])
    ds=Screens(Path('tmp/screens-3000-500-500/valid'),ck['size'],12,100)
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    sess=ort.InferenceSession(str(path.with_suffix('.onnx')),sess_options=opt,providers=['CPUExecutionProvider'])
    results=[]
    with torch.no_grad():
        for i in range(len(ds)):
            x=ds[i][0][None]
            p=model(x)
            original=[p[k].numpy() for k in ['pred_boxes','pred_logits']]
            exported=sess.run(None,{'images':x.numpy()})
            row=compare(original,exported)
            # Keep the original 0.30 comparison. Also check the actual Nano v3
            # decoder at 0.75, including integer rounding on the original canvas.
            if ck['model']=='nano':
                im=ds.images[i]
                def masks(outputs):
                    return sorted(box for box,_ in decode(*outputs,im['width'],im['height'],.75,12))
                a,b=masks(original),masks(exported)
                row.update(nano3_count=len(a),nano3_count_change=len(b)-len(a),
                           nano3_different_pixels=int(a!=b))
            results.append(row)
    path.with_suffix('.parity.json').write_text(json.dumps(results,indent=2))
    print(path,{k:max(abs(r[k]) for r in results) for k in results[0]},flush=True)
if __name__=='__main__':
    for name in sys.argv[1:]: audit(Path(name))

