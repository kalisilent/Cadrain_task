"""Single-group RF-DETR fine-tuning. Only train and valid are opened."""
import argparse, json, os, random, time, sys, subprocess
from pathlib import Path
from collections import defaultdict

KAGGLE=Path('/kaggle/working').exists()
if KAGGLE:
    subprocess.run([sys.executable,'-m','pip','install','-q','rfdetr==1.13.2','onnx>=1.16,<2','onnxruntime'],check=True)
    os.environ['RF_HOME']='/kaggle/temp/weights'

import numpy as np
import torch
from torch.utils.data import DataLoader,Dataset
from PIL import Image
from rfdetr import RFDETRNano, RFDETRSmall
from rfdetr.config import TrainConfig
from rfdetr.models.lwdetr import build_criterion_from_config

SIZES={'nano':384,'small':512}
MEAN=torch.tensor([.485,.456,.406])[:,None,None]
STD=torch.tensor([.229,.224,.225])[:,None,None]

class Screens(Dataset):
    def __init__(self,root,size,limit,seed):
        self.root=root
        self.size=size
        coco=json.loads((root/'annotations.json').read_bytes())
        self.categories=[c['name'] for c in sorted(coco['categories'],key=lambda x:x['id'])]
        ids={c['id']:self.categories.index(c['name']) for c in coco['categories']}
        self.images=coco['images']
        random.Random(seed).shuffle(self.images)
        if limit: self.images=self.images[:limit]
        self.labels=defaultdict(list)
        for a in coco['annotations']:
            self.labels[a['image_id']].append((ids[a['category_id']],a['bbox']))

    def __len__(self): return len(self.images)

    def __getitem__(self,i):
        im=self.images[i]
        w,h=im['width'],im['height']
        with Image.open(self.root/im['file_name']) as raw:
            arr=np.array(raw.convert('RGB').resize((self.size,self.size),Image.Resampling.BILINEAR))
        x=(torch.from_numpy(arr).permute(2,0,1).float()/255-MEAN)/STD
        cats,boxes=[],[]
        for cat,(l,t,bw,bh) in self.labels[im['id']]:
            cats.append(cat)
            boxes.append([(l+bw/2)/w,(t+bh/2)/h,bw/w,bh/h])
        return x,dict(labels=torch.tensor(cats,dtype=torch.long),boxes=torch.tensor(boxes,dtype=torch.float32).reshape(-1,4))

def collate(samples):
    images,targets=zip(*samples)
    return torch.stack(images),targets

class HostAssignment(torch.nn.Module):
    """Only matching runs on SciPy. Keep differentiable losses and network on GPU."""
    def __init__(self,matcher):
        super().__init__()
        self.matcher=matcher.cpu()

    @torch.no_grad()
    def forward(self,predictions,targets,**kwargs):
        def host(row):
            return {k:v.detach().cpu() for k,v in row.items() if torch.is_tensor(v)}
        return self.matcher(host(predictions),[host(t) for t in targets],**kwargs)

def run(args):
    random.seed(42)
    torch.manual_seed(42)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    if KAGGLE and device!='cuda': raise RuntimeError('A GPU was requested but none is available')
    torch.set_num_threads(2 if device=='cuda' else 3)
    print('Device',device,torch.cuda.get_device_name() if device=='cuda' else torch.get_num_threads(),flush=True)
    size=SIZES[args.model]
    output=args.out/args.model
    output.mkdir(exist_ok=True,parents=True)
    tr=Screens(args.data/'train',size,args.limit,42)
    va=Screens(args.data/'valid',size,args.val_limit,100)
    assert tr.categories==va.categories and len(tr.categories)==12
    print('Samples',len(tr),len(va),flush=True)
    def loader(ds,shuffle):
        return DataLoader(ds,batch_size=args.batch,shuffle=shuffle,num_workers=2 if device=='cuda' else 0,
                          pin_memory=device=='cuda',collate_fn=collate)
    wrapper={'nano':RFDETRNano,'small':RFDETRSmall}[args.model](num_classes=len(tr.categories),device=device)
    model=wrapper.model.model.to(device)
    assert model.class_embed.out_features==len(tr.categories)+1
    # In eval mode RF-DETR uses one query group. Gradients remain enabled in the optimizer loop.
    model.eval()
    model.backbone.requires_grad_(args.encoder_lr>0)
    criterion,_=build_criterion_from_config(wrapper.model_config,TrainConfig(dataset_dir=str(args.data),output_dir=str(output)))
    criterion.to(device).eval()
    criterion.matcher=HostAssignment(criterion.matcher)
    encoder=list(model.backbone.parameters())
    backbone_ids={id(p) for p in encoder}
    groups=[dict(params=[p for p in model.parameters() if p.requires_grad and id(p) not in backbone_ids])]
    if args.encoder_lr>0:
        groups.append(dict(params=encoder,lr=args.encoder_lr))
    opt=torch.optim.AdamW(groups,lr=args.lr,weight_decay=1e-4)
    def step(x,targets):
        y=[{k:v.to(device) for k,v in t.items()} for t in targets]
        pred=model(x.to(device))
        metrics=criterion(pred,y)
        loss=sum(v*criterion.weight_dict[k] for k,v in metrics.items() if k in criterion.weight_dict)
        if not torch.isfinite(loss): raise ValueError('Nonfinite training loss')
        return loss
    best=float('inf')
    logs=[]
    for epoch in range(args.epochs):
        start=time.monotonic()
        total=0.
        for j,(x,y) in enumerate(loader(tr,True)):
            opt.zero_grad(set_to_none=True)
            loss=step(x,y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),.1,error_if_nonfinite=True)
            opt.step()
            total+=loss.item()*len(x)
            if j%100==0: print(args.model,epoch,j,loss.item(),flush=True)
        with torch.no_grad():
            val=sum(step(x,y).item()*len(x) for x,y in loader(va,False))/len(va)
        logs.append(dict(epoch=epoch+1,train=total/len(tr),validation=val,seconds=time.monotonic()-start))
        print(logs[-1],flush=True)
        (output/'loss.json').write_text(json.dumps(logs,indent=2))
        if val<best:
            best=val
            torch.save({'state':model.state_dict(),'labels':tr.categories,'size':size,'model':args.model,
                        'train_count':len(tr),'valid_count':len(va),'epoch':epoch+1},output/'best.pt')
    print('Finished',args.model,flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--model',choices=SIZES,default='nano')
    cli.add_argument('--epochs',type=int,default=1)
    cli.add_argument('--batch',type=int,default=2)
    cli.add_argument('--limit',type=int,default=8)
    cli.add_argument('--val-limit',type=int,default=4)
    cli.add_argument('--lr',type=float,default=2e-4)
    cli.add_argument('--encoder-lr',type=float,default=0.)
    cli.add_argument('--data',type=Path,default=Path('tmp/screens-3000-500-500'))
    cli.add_argument('--out',type=Path,default=Path('models/smoke'))
    args=cli.parse_args([] if KAGGLE else None)
    if KAGGLE:
        dirs=[p.parent.parent for p in Path('/kaggle/input').rglob('train/annotations.json')]
        if not dirs:
            import zipfile
            with zipfile.ZipFile(next(Path('/kaggle/input').rglob('synthetic.zip'))) as z:
                z.extractall('/kaggle/temp/screens')
            dirs=[Path('/kaggle/temp/screens')]
        args.data=dirs[0]
        args.out=Path('/kaggle/working')
        args.model='nano'  # GPU_MODEL
        args.epochs=8
        args.encoder_lr=1e-5
        args.batch=8
        args.limit=0
        args.val_limit=0
    run(args)

