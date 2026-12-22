"""Score final painted masks against COCO rectangles and optional paired renders."""
import argparse,hashlib,json,math,os
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image
from evaluate import local

def truth_rect(box,w,h):
    x,y,a,b=box
    if not all(type(v) in (int,float) and math.isfinite(v) for v in box):
        raise ValueError('Invalid COCO coordinates')
    if not (0<=x<x+a<=w and 0<=y<y+b<=h): raise ValueError('COCO box outside image')
    return math.floor(x),math.floor(y),math.ceil(x+a),math.ceil(y+b)

def raster(rects,w,h):
    mask=np.zeros((h,w),dtype=bool)
    for x,y,r,b in rects:
        if not (0<=x<r<=w and 0<=y<b<=h): raise ValueError('Invalid painted rectangle')
        mask[y:b,x:r]=True
    return mask

def iou(a,b):
    x,y,r,d=a
    u,v,s,t=b
    cross=max(0,min(r,s)-max(x,u))*max(0,min(d,t)-max(y,v))
    return cross/((r-x)*(d-y)+(s-u)*(t-v)-cross)

def matches(truth,boxes):
    # Maximum cardinality at fixed threshold. A prediction cannot count twice.
    edges=[]
    for rect in truth:
        scores=sorted(((iou(rect,b),j) for j,b in enumerate(boxes)),reverse=True)
        edges.append([j for score,j in scores if score>=.30])
    assigned={}
    def augment(i,seen):
        for j in edges[i]:
            if j in seen: continue
            seen.add(j)
            if j not in assigned or augment(assigned[j],seen):
                assigned[j]=i
                return True
        return False
    for i in range(len(truth)): augment(i,set())
    return set(assigned.values())

def measure(rects,boxes,w,h,changed=None):
    target=raster(rects,w,h)
    mask=raster(boxes,w,h)
    overlap=matches(rects,boxes)
    covered=[bool(mask[y:b,x:r].all()) for x,y,r,b in rects]
    data=dict(covered=covered,untouched=[not mask[y:b,x:r].any() for x,y,r,b in rects],
              matched=[i in overlap for i in range(len(rects))],
              extra=int((mask & ~target).sum()),safe=int((~target).sum()),
              private=int(target.sum()),visible=int((target & ~mask).sum()))
    if changed is not None:
        if changed.shape!=mask.shape or (changed & ~target).any():
            raise ValueError('Invalid reference or missing annotation')
        if rects and not changed.any(): raise ValueError('Empty reference difference')
        data.update(ink=int(changed.sum()),exposed=int((changed & ~mask).sum()))
    return data

def rate(a,b):
    return dict(count=a,total=b,percent=round(100*a/b,4) if b else None)

def stats(values):
    if not values: return None
    return dict(n=len(values),**{k:round(float(np.percentile(values,q)),2)
                                 for k,q in [('p50',50),('p95',95),('p99',99)]})

def summarize(rows):
    good=[r for r in rows if 'error' not in r]
    pii=[r for r in good if r['labels']]
    clean=[r for r in good if not r['labels']]
    refs=[r for r in pii if 'ink' in r]
    def totals(num,den,subset):
        return rate(sum(r[num] for r in subset),sum(r[den] for r in subset))
    counters=defaultdict(lambda:[0,0,0,0,0,0])
    for r in pii:
        for label in set(r['labels']):
            c=counters[label]
            idx=[i for i,l in enumerate(r['labels']) if l==label]
            c[0]+=len(idx)
            c[1]+=sum(r['covered'][i] for i in idx)
            c[2]+=sum(r['matched'][i] for i in idx)
            c[3]+=1
            c[4]+=all(r['covered'][i] for i in idx)
            c[5]+=sum(r['untouched'][i] for i in idx)
    n=sum(len(r['labels']) for r in pii)
    times=[r for r in rows[1:] if 'error' not in r]
    return dict(frames=len(rows),withheld=len(rows)-len(good),
        positive_withheld=sum('error' in r and bool(r['labels']) for r in rows),
        iou30_zero_leak=rate(sum(all(r['matched']) for r in pii),len(pii)),
        full_zero_leak=rate(sum(all(r['covered']) for r in pii),len(pii)),
        full_regions=rate(sum(sum(r['covered']) for r in pii),n),
        untouched_regions=rate(sum(sum(r['untouched']) for r in pii),n),
        screens_with_untouched=rate(sum(any(r['untouched']) for r in pii),len(pii)),
        matched_regions=rate(sum(sum(r['matched']) for r in pii),n),
        oversmash_clean=rate(sum(r['extra']>0 for r in clean),len(clean)),
        oversmash_pixels=totals('extra','safe',good),
        visible_target_pixels=totals('visible','private',pii),
        reference_zero_leak=rate(sum(r['exposed']==0 for r in refs),len(refs)),
        reference_visible=totals('exposed','ink',refs),
        first_ms=rows[0].get('ms'),warm_ms=stats([r['ms'] for r in times]),
        warm_input_ms=stats([r['input_ms'] for r in times]),
        warm_fusion_ms=stats([r['ms']-r['input_ms'] for r in times]),
        classes={k:dict(full=rate(b,a),matched=rate(c,a),full_screens=rate(e,d),untouched=rate(f,a))
                 for k,(a,b,c,d,e,f) in sorted(counters.items())})

def score(base,out,refs=None):
    blob=(base/'annotations.json').read_bytes()
    run=json.loads((out/'run.json').read_bytes())
    if run['index_sha256']!=hashlib.sha256(blob).hexdigest(): raise ValueError('Changed annotations')
    data=json.loads(blob)
    labels={c['id']:c['name'] for c in data['categories']}
    if len(labels)!=len(data['categories']) or len(set(labels.values()))!=len(labels):
        raise ValueError('Ambiguous categories')
    annotations={i['id']:[] for i in data['images']}
    for a in data['annotations']:
        if a.get('iscrowd') or a.get('ignore'): raise ValueError('Resolve ignored or crowd annotations first')
        annotations[a['image_id']].append(a)
    rows=[]
    with (out/'masks.jsonl').open(encoding='utf8') as stream:
        for item,line in zip(data['images'],stream,strict=True):
            pred=json.loads(line)
            key=item['id']
            if key!=pred['id']: raise ValueError('Image order mismatch')
            w,h=item['width'],item['height']
            rects=[truth_rect(a['bbox'],w,h) for a in annotations[key]]
            row=dict(id=key,labels=[labels[a['category_id']] for a in annotations[key]])
            if 'error' in pred:
                row.update(error=pred['error'])
            else:
                changed=None
                if refs and item.get('reference',False):
                    with Image.open(local(base,item['file_name'])) as a, Image.open(local(refs,'reference-'+item['file_name'])) as b:
                        if a.size!=b.size: raise ValueError('Reference dimensions differ')
                        changed=np.any(np.asarray(a.convert('RGB'))!=np.asarray(b.convert('RGB')),axis=2)
                row.update(measure(rects,pred['boxes'],w,h,changed))
                row.update(ms=pred['ms'],input_ms=pred['input_ms'])
            rows.append(row)
    if len(rows)!=run['frames'] or not rows: raise ValueError('Incomplete run')
    return rows,summarize(rows)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dataset',type=Path)
    p.add_argument('run',type=Path)
    p.add_argument('--refs',type=Path)
    args=p.parse_args()
    if os.name=='nt' and args.run.resolve().drive.upper()!='D:': p.error('Use D: for reports')
    rows,report=score(args.dataset,args.run,args.refs)
    (args.run/'details.json').write_text(json.dumps(rows),encoding='utf8')
    (args.run/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Scored',len(rows),'frames. Withheld',report['withheld'])
    if report['withheld']: raise SystemExit(2)
