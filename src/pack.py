"""Validate rendered samples and write per-split COCO indexes and a dataset manifest."""
import collections,hashlib,json,struct,sys
from pathlib import Path
from work import DEFAULT,ROOT,SRC,TMP
import re
if not __debug__: raise SystemExit('Validation requires Python assertions')
if not re.fullmatch(r'screens-\d+-\d+-\d+',sys.argv[1]): raise ValueError('Unexpected dataset folder')
base=ROOT/'tmp'/sys.argv[1]
sizes=list(map(int,base.name.split('-')[1:]))
seen,groups,seeds,recipes=set(),set(),set(),set()
cats=[dict(id=i,name=k,supercategory='sensitive') for i,k in enumerate(DEFAULT,1)]
ids={c['name']:c['id'] for c in cats}
summary={}
for split,size in zip(('train','valid','test'),sizes,strict=True):
    path=base/split
    images,annotations,manifest=[],[],[]
    counts=collections.Counter()
    layouts=set()
    clean=0
    for i in range(size):
        name=f'{split}-{i:05d}.png'
        m=json.loads((path/(name+'.json')).read_bytes())
        recipes.add(m.get('recipe','legacy'))
        if len(recipes)>1: raise ValueError('Do not mix generation recipes')
        blob=(path/name).read_bytes()
        digest=hashlib.sha256(blob).hexdigest()
        assert digest not in seen and m['seed'] not in seeds,(name,digest)
        seen.add(digest)
        seeds.add(m['seed'])
        layouts.add(m['layout_group'])
        w,h=struct.unpack('>II',blob[16:24])
        assert (w,h)==(m['width'],m['height']) and blob[-8:-4]==b'IEND',name
        images.append(dict(id=i+1,file_name=name,width=w,height=h,reference=m['reference']))
        boxes=m.pop('boxes')
        assert bool(boxes)==(m['variant']!='clean'),name
        if not boxes: clean+=1
        for k,x,y,bw,bh,src in boxes:
            assert 0<=x<x+bw<=w and 0<=y<y+bh<=h,name
            annotations.append(dict(id=len(annotations)+1,image_id=i+1,category_id=ids[k],
                                    bbox=[x,y,bw,bh],area=bw*bh,iscrowd=0,source=src))
            counts[k]+=1
        manifest.append(dict(**m,file_name=name,sha256=digest))
    assert not groups.intersection(layouts)
    groups.update(layouts)
    data=dict(images=images,annotations=annotations,categories=cats)
    (path/'annotations.json').write_text(json.dumps(data),encoding='utf8')
    (path/'metadata.json').write_text(json.dumps(manifest),encoding='utf8')
    if split!='test':
        sample=dict(data,images=images[:20],annotations=[a for a in annotations if a['image_id']<=20])
        viewer=(SRC/'review.html').read_text(encoding='utf-8-sig').replace('Workplace samples',split.title()+' sample')
        (path/'index.html').write_text(viewer.replace('COCO_DATA',json.dumps(sample)),encoding='utf8')
    summary[split]=dict(images=size,boxes=len(annotations),clean=clean,counts=counts,
                        pixel_checks=sum(im['reference'] for im in images))
    print(split,summary[split],flush=True)
(base/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')

