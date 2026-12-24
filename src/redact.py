"""Fuse accessibility nodes, word OCR and independent RF-DETR masks on one frame."""
import argparse,io,json,math,os,re,subprocess,sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from PIL import Image
from detect import Detector, CompactDetector, FIELDS, Hit, ROOT, RULES, replace
from ocr_worker import scaled

FIELD_LABELS={'full name','date of birth','birth date','access key','api key','api token',
              'password','private link','username','team room','company','repository',
              'organization','address','email','email address','phone','mobile','project',
              'private channel','street address','account number','contact name','personal email',
              'client secret','secret key','access token','account id','refresh token','auth token',
              'token','legal name','mailing address','telephone','server url','alert room','source path',
              'endpoint','work email','employee id','login','maintainer','contact','handle','reach out to',
              'bank account','upi id','otp','one-time passcode','one-time password','passcode','verification code',
              'security code','pin','payment address','card number'}
STRONG_LABELS={'private channel','access key','password','api token','api key','secret key',
               'access token','auth token','client secret','refresh token','private link','account number',
               'token','server url','alert room','endpoint','work email','employee id','telephone',
               'mailing address','source path','legal name','handle','reach out to','bank account',
               'upi id','otp','one-time passcode','one-time password','passcode','verification code',
               'security code','pin','payment address','card number'}

def linked_values(source,text,regions,gaps):
    """Associate standalone labels with nearby values using geometry, independent of OCR order."""
    lines=[]
    index=0
    for line in source['lines']:
        items=regions[index:index+len(line['words'])]
        index+=len(items)
        if not items: continue
        a,b=items[0][0],items[-1][1]
        xs,ys,rs,bs=zip(*(r for _,_,r in items))
        key=text[a:b].strip(' :\t').casefold()
        lines.append((a,b,key,min(xs),min(ys),max(rs),max(bs)))
    for _,_,label,x,y,r,d in lines:
        if label not in FIELD_LABELS: continue
        height=max(d-y,8)
        candidates=[]
        for a,b,value,l,t,right,bottom in lines:
            if not value or value in FIELD_LABELS or value.startswith('enter '): continue
            if abs(l-x)<=height*1.8 and d-2<=t<=d+height*2.2:
                candidates.append((t-d+abs(l-x),a,b))
            elif r<=l<=r+height*(36 if label in STRONG_LABELS else 8) and abs((t+bottom)-(y+d))<=height:
                if any(r<=other_x<l and other_y<d and other_d>y for _,_,_,other_x,other_y,_,other_d in lines):
                    continue
                candidates.append((l-r,a,b))
        if candidates:
            _,a,b=min(candidates)
            yield Hit(a,b,'PRIVATE','layout')
        elif label in STRONG_LABELS or label in {'team room','date of birth','birth date','repository'}:
            # No OCR value. Limit inspection to the open space before the next row.
            edge=min([d+height*4]+[top for _,_,_,left,top,_,_ in lines
                                   if abs(left-x)<=height*2 and top>d])
            gaps.append((x-3,d+2,x+height*25,edge-2,height))

    # A short name line immediately above a left-aligned employer in a contact card.
    for a,b,_,x,y,_,d in lines:
        if not re.fullmatch(RULES['COMPANY'],text[a:b],re.I): continue
        for start,end,_,left,_,_,bottom in lines:
            if abs(left-x)>8 or not 0<=y-bottom<=2*(d-y): continue
            words=text[start:end].split()
            if len(words) in (2,3) and all(w.isalpha() and w.istitle() for w in words):
                yield Hit(start,end,'PERSON','layout')

def missing_value(image,gap):
    """Find small high-contrast glyphs below an orphan label on a flat background."""
    import numpy as np
    left,top,right,bottom,h=gap
    left=max(left,0)
    right=min(right,image.width)
    bottom=min(bottom,image.height)
    if right-left<h*2 or bottom-top<h: return None
    patch=np.asarray(image.crop((left,top,right,bottom)).convert('L'),dtype=np.int16)
    bg=int(np.median(patch))
    ink=np.abs(patch-bg)>42
    if ink.mean()>.32: return None
    ink[ink.mean(axis=1)>.75]=False
    xs=np.flatnonzero(ink.sum(axis=0)>=2)
    if len(xs)<5 or xs[0]>h or xs[-1]-xs[0]<h: return None
    breaks=np.flatnonzero(np.diff(xs)>h*1.6)
    if breaks.size: xs=xs[:breaks[0]+1]
    if len(xs)<5: return None
    ys=np.flatnonzero(ink[:,xs].sum(axis=1)>=2)
    if len(ys)<4: return None
    return (left+int(xs[0])-2,top+int(ys[0])-2,left+int(xs[-1])+3,top+int(ys[-1])+3)

def native_ocr(image):
    if sys.platform=='win32':
        command=['powershell.exe','-NoProfile','-NonInteractive','-File',str(ROOT/'src/ocr_stream.ps1')]
    elif sys.platform=='darwin':
        command=['/usr/bin/swift',str(ROOT/'src/mac_ocr.swift')]
    else:
        raise RuntimeError('Supply OCR word boxes with --ocr on this platform')
    buf=io.BytesIO()
    image.save(buf,format='PNG')
    process=subprocess.run(command,input=buf.getvalue(),capture_output=True,timeout=90)
    if process.returncode: raise RuntimeError('Native OCR failed. Check language support and image size.')
    return json.loads(process.stdout)

def convert(box,frame,source):
    if len(box)!=4 or not all(type(n) in (int,float) and math.isfinite(n) for n in box):
        raise ValueError('Bad rectangle')
    x,y,r,b=box
    if x>=r or y>=b: raise ValueError('Inverted or empty rectangle')
    w,h=frame
    ox,oy=source.get('origin',[0,0])
    if not all(type(n) in (int,float) and math.isfinite(n) for n in (ox,oy)):
        raise ValueError('Invalid origin')
    sx,sy=w/source['width'],h/source['height']
    rect=(max(0,math.floor((x-ox)*sx)),max(0,math.floor((y-oy)*sy)),
          min(w,math.ceil((r-ox)*sx)),min(h,math.ceil((b-oy)*sy)))
    if rect[0]>=rect[2] or rect[1]>=rect[3]: raise ValueError('Offscreen or empty rectangle')
    return rect

def flatten(source,frame):
    # Every word is a mapping from a Python codepoint range to an exclusive xyxy pixel rectangle.
    if any(type(source[k]) not in (float,int) or not math.isfinite(source[k]) or source[k]<=0
           for k in ('width','height')): raise ValueError('Invalid source dimensions')
    parts,regions,forced=[],[],[]
    cursor=0
    for line in source['lines']:
        if parts:
            parts.append('\n')
            cursor+=1
        for i,word in enumerate(line['words']):
            sep=word.get('before',' ' if i else '')
            if sep not in ('',' ','\t'): raise ValueError('Invalid separator')
            value=word['text']
            if not isinstance(value,str): raise TypeError('Word text must be a string')
            if type(word.get('sensitive',False)) is not bool: raise ValueError('Invalid sensitive flag')
            parts.extend([sep,value])
            cursor+=len(sep)
            end=cursor+len(value)
            rect=convert(word['box'],frame,source)
            regions.append((cursor,end,rect))
            if word.get('sensitive') or ''.join(c for c in word.get('role','').lower() if c.isalnum()) in FIELDS:
                forced.append((Hit(cursor,end,'PRIVATE','role'),rect))
            cursor=end
    return ''.join(parts),regions,forced

def touches(a,b):
    return a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]

def dense_unread(image,regions):
    """Locate narrow lines of dense strokes where the OCR engine returned almost nothing."""
    import numpy as np
    gray=np.asarray(image.convert('L'),dtype=np.int16)
    edges=np.abs(np.diff(gray,axis=1))>46
    count=edges.sum(axis=1)
    rows=np.flatnonzero((count>=24)&(count<image.width*.4))
    if not rows.size: return
    for band in np.split(rows,np.flatnonzero(np.diff(rows)>2)+1):
        y,d=int(band[0]),int(band[-1])+1
        if not 5<=d-y<=28: continue
        xs=np.flatnonzero(edges[y:d].any(axis=0))
        if not xs.size: continue
        for run in np.split(xs,np.flatnonzero(np.diff(xs)>max(6,d-y))+1):
            x,r=int(run[0]),int(run[-1])+2
            if r-x<max(130,(d-y)*10) or len(run)<(r-x)*.38: continue
            if edges[y:d,x:r].sum(axis=1).max()<30: continue
            covered=sum(max(0,min(r,right)-max(x,left)) for _,_,(left,t,right,bottom) in regions
                        if t<d and bottom>y)
            if covered<(r-x)*.22:
                yield (max(0,x-3),max(0,y-4),min(image.width,r+3),min(image.height,d+4))

def group_bounds(image,regions,hits):
    # Extend into a missing first/last chunk only where aligned strokes continue.
    import numpy as np
    for hit in hits:
        if hit.source not in ('groups','fragments'): continue
        words=[box for a,b,box in regions if a<hit.end and hit.start<b]
        if not words: continue
        left,top,right,bottom=zip(*words)
        x,y,r,d=min(left),min(top),max(right),max(bottom)
        if d-y>44: continue
        margin=6*(d-y)
        l=max(0,x-margin)
        patch=np.asarray(image.crop((l,y,min(image.width,r+margin),d)).convert('L'),dtype=np.int16)
        cols=np.flatnonzero((np.abs(np.diff(patch,axis=1))>42).any(axis=0))+l
        for col in reversed(cols[cols<x]):
            if x-col>max(12,d-y): break
            x=int(col)
        for col in cols[cols>=r]:
            if col-r>max(12,d-y): break
            r=int(col)+1
        yield (x,y,r,d)

def credential_parts(text,regions,hits):
    """Join horizontally adjacent OCR fragments without crossing into another field."""
    seeds=[h for h in hits if h.kind=='SECRET']
    if not seeds: return
    pieces=[(a,b,box) for a,b,box in regions if re.fullmatch(r'[A-Za-z0-9_.+/=-]+',text[a:b])]
    pieces.sort(key=lambda p:p[2][0])
    for a,b,(x,y,r,d) in pieces:
        if not any(a<h.end and h.start<b for h in seeds): continue
        height=d-y
        for direction in (-1,1):
            edge=x if direction<0 else r
            for start,end,(l,t,right,bottom) in (reversed(pieces) if direction<0 else pieces):
                gap=edge-right if direction<0 else l-edge
                if gap<0 or gap>max(4,height*.42): continue
                if min(d,bottom)-max(y,t)<.55*min(height,bottom-t): continue
                if end-start>10 and text[start:end].isalpha(): break
                yield Hit(start,end,'SECRET','adjacent')
                edge=l if direction<0 else right
                if edge<x-2*height or edge>r+2*height: break

# Only exact, short interface phrases may veto an otherwise unsupported image hit.
UI_PHRASE=re.compile(
    r'(?:saved|scheduled|pending|completed|cancelled|disabled|enabled|deployment|'
    r'in progress|up to date|ready to deploy|review pending|pending review|'
    r'(?:job|build|project|sync|connection|deployment|service|system) (?:status|health|history|settings)|'
    r'(?:queue|file|batch) (?:size|length|count)|available (?:memory|storage)|'
    r'(?:average|median) (?:latency|duration)|build version|files checked|'
    r'save changes|view details|show more|cancel|refresh|settings|notifications|overview|'
    r'(?:retrying after |retry in )?\d{1,3}(?:,\d{3})*(?:\.\d+)? ?(?:seconds?|minutes?|ms|kb|mb|gb|tb|%))',re.I)

def ui_entity(hit,text,regions,height):
    """Constrain a language model only when it names standalone field captions or app chrome."""
    if hit.source!='gliner': return False
    start=text.rfind('\n',0,hit.start)+1
    end=text.find('\n',hit.end)
    line=text[start:end if end>=0 else len(text)]
    if all(s.strip(' :\t').casefold() in FIELD_LABELS for s in line.splitlines()) and line.strip():
        return True
    # Require a single application word, a desktop suffix and a standard menu bar.
    if not re.fullmatch(r'[\w-]+ Desktop(?: [I|])?',line): return False
    near_top=[(text[a:b].casefold(),box) for a,b,box in regions if box[1]<min(90,height*.14)]
    return (any(a<=hit.start<b and rect[1]<min(40,height*.06) for a,b,rect in regions)
            and {'file','edit','view'}.issubset({s for s,_ in near_top}))

def interface_only(box,regions,text):
    words=[(a,b,rect) for a,b,rect in regions if touches(rect,box)]
    if not words or len(words)>4: return False
    a,b=words[0][0],words[-1][1]
    phrase=text[a:b].strip()
    if not UI_PHRASE.fullmatch(phrase) and phrase.casefold() not in FIELD_LABELS: return False
    x,y,r,d=box
    left,top,right,bottom=zip(*(rect for _,_,rect in words))
    # Reject partial OCR, broad proposals, and multi-line matches.
    if max(top)>=min(bottom): return False
    return (abs(min(left)-x)<=10 and abs(max(right)-r)<=10 and
            abs(min(top)-y)<=12 and abs(max(bottom)-d)<=12)

def model_path(model):
    if model=='nano3': return ROOT/'models/kaggle-nano-v3/nano/best.onnx'
    return ROOT/f'models/kaggle-{model}-v2/{model}/best.onnx'

def load_vision(model):
    if model=='off': return None
    return Vision(model_path(model),threshold=.75 if model=='nano3' else .30)

class Vision:
    def __init__(self,model,provider='CPUExecutionProvider',threshold=.30):
        import onnxruntime as ort
        if provider not in ort.get_available_providers(): raise RuntimeError('Requested provider unavailable')
        if not 0<threshold<1: raise ValueError('Invalid threshold')
        self.threshold=threshold
        self.spec=json.loads(model.with_suffix('.json').read_bytes())
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=3
        opts.enable_mem_pattern=False
        opts.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        self.session=ort.InferenceSession(str(model),sess_options=opts,providers=[provider])
        if self.session.get_providers()[0]!=provider: raise RuntimeError('Unexpected provider fallback')
        self.session.disable_fallback()

    def scored(self,image):
        import numpy as np
        from spotcheck import decode
        n=self.spec['input_size']
        x=np.asarray(image.resize((n,n),Image.Resampling.BILINEAR),dtype=np.float32)/255
        x=(x-np.asarray(self.spec['mean'],np.float32))/np.asarray(self.spec['std'],np.float32)
        out=self.session.run(None,{'images':np.ascontiguousarray(x.transpose(2,0,1)[None])})
        return [(tuple(rect),score) for rect,score in decode(*out,*image.size,self.threshold,len(self.spec['labels']))]

    def boxes(self,image):
        return [rect for rect,_ in self.scored(image)]

def validate_frame(streams,frame_id):
    if 'ax' in streams or frame_id is not None:
        if not isinstance(frame_id,str) or not frame_id.strip():
            raise ValueError('A non-empty frame identifier is required')
    for source in streams.values():
        if source.get('frame_id')!=frame_id: raise ValueError('Frame identifier mismatch')

def pixel_id(image):
    """Bind a trace to the original composited crop, before any OCR scaling."""
    if image.mode != 'RGB':
        raise ValueError('Expected a composited RGB frame')
    digest = sha256(f'RGB {image.width} {image.height}\n'.encode('ascii'))
    digest.update(image.tobytes())
    return digest.hexdigest()

def check_trace(trace, image, digest):
    if trace.get('pixel_id') != digest:
        raise ValueError('Trace and pixels differ')
    w,h = trace['width'],trace['height']
    if abs(w*image.height - h*image.width) > max(image.size):
        raise ValueError('Different crop proportions')
    _,regions,_ = flatten(trace,image.size)
    if not regions: raise ValueError('Empty trace')
    ox,oy = trace.get('origin',[0,0])
    for line in trace['lines']:
        for word in line['words']:
            x,y,r,b = word['box']
            if x<ox or y<oy or r>ox+w or b>oy+h:
                raise ValueError('Host must clip nodes to the captured area')

def protected_ocr_values(source,text,regions,controls):
    """Look only at existing OCR words. Never read a password control's value."""
    for control in controls:
        left,top,right,bottom=control
        cursor=0
        for line in source['lines']:
            group=regions[cursor:cursor+len(line['words'])]
            cursor+=len(group)
            inside=[text[a:b] for a,b,(x,y,r,d) in group
                    if left <= (x+r)/2 < right and top <= (y+d)/2 < bottom]
            value=' '.join(inside).strip()
            if value and any(c.isalnum() for c in value):
                yield value

def fuse(image,streams,detector,vision=None,frame_id=None,*,painted=None,strict=False):
    if not streams: raise ValueError('Missing text sources')
    validate_frame(streams,frame_id)
    bound=[s for s in streams.values() if 'pixel_id' in s]
    if bound:
        digest=pixel_id(image)
        for source in bound: check_trace(source,image,digest)
    prepared={}
    evidence=Counter()
    masks=set()
    private_values=set()
    empty_controls=set()
    for key,source in streams.items():
        if key not in ('ocr','ax'): raise ValueError('Unknown input type')
        text,regions,forced=flatten(source,image.size)
        if not regions: raise ValueError('No OCR or AX regions. Frame withheld.')
        hits=detector.scan(text)
        if key=='ocr':
            for rect in dense_unread(image,regions):
                masks.add(rect)
                evidence['unread_line']+=1
            for rect in group_bounds(image,regions,hits):
                masks.add(rect)
                evidence['group']+=1
            if not strict:
                retained=[h for h in hits if not ui_entity(h,text,regions,image.height)]
                if len(hits)!=len(retained): evidence['ui_text_skipped']+=len(hits)-len(retained)
                hits=retained
            # Bound an incomplete US phone number by the next recognised word in the row.
            for h in hits:
                if h.kind!='PHONE_PREFIX': continue
                for a,b,(x,y,r,d) in regions:
                    if not a<h.end<=b: continue
                    edge=min([image.width,r+7*(d-y)]+[l for _,_,(l,t,_,bottom) in regions
                                                     if l>=r and t<d and bottom>y])
                    if edge>r: masks.add((r,y,edge,d))
            hits.extend(credential_parts(text,regions,hits))
            gaps=[]
            hits.extend(linked_values(source,text,regions,gaps))
            for gap in gaps:
                rect=missing_value(image,gap)
                if rect:
                    masks.add(rect)
                    evidence['unread_field']+=1
        for hit,rect in forced:
            hits.append(hit)
            masks.add(rect)
            value=text[hit.start:hit.end].strip()
            if value: private_values.add(value)
            elif key=='ax': empty_controls.add(rect)
        for hit in hits:
            evidence[hit.source]+=1
            masks.update(rect for a,b,rect in regions if a<hit.end and hit.start<b)
        prepared[key]=(text,regions,hits)
    # Copy a host's explicit sensitivity decision across disjoint nodes and streams.
    if empty_controls and 'ocr' in prepared:
        text,regions,_=prepared['ocr']
        private_values.update(protected_ocr_values(streams['ocr'],text,regions,empty_controls))
    for value in private_values:
        pattern=re.compile(r'[ \t\n]+'.join(map(re.escape,value.split())),re.I)
        for text,regions,hits in prepared.values():
            for match in pattern.finditer(text):
                a,b=match.span()
                hits.append(Hit(a,b,'PRIVATE','mirror'))
                masks.update(rect for start,end,rect in regions if start<b and a<end)
                evidence['role_occurrences']+=1
    visual=set()
    if vision and 'ocr' in prepared and hasattr(vision,'scored'):
        text,regions,_=prepared['ocr']
        for box,confidence in vision.scored(image):
            if (not strict and confidence<.96 and not any(touches(box,m) for m in masks)
                    and interface_only(box,regions,text)):
                evidence['ui_skipped']+=1
            else:
                visual.add(box)
    elif vision:
        visual=set(vision.boxes(image))
    evidence['vision']=len(visual)
    # Snap vision hits to full OCR words, without recursively expanding through AX containers.
    direct=masks|visual
    if 'ocr' in prepared:
        masks.update(rect for _,_,rect in prepared['ocr'][1] if any(touches(rect,d) for d in direct))
    # A detector may catch just the surname in a short standalone display name.
    # Limit expansion to that line, with no cascading across adjacent containers.
    seeds=masks|visual
    for key,(text,regions,_) in prepared.items():
        cursor=0
        for line in streams[key]['lines']:
            group=regions[cursor:cursor+len(line['words'])]
            cursor+=len(group)
            if len(group) not in (2,3): continue
            if not all(text[a:b].isalpha() and text[a:b].istitle() for a,b,_ in group): continue
            if any(touches(rect,m) for _,_,rect in group for m in seeds):
                masks.update(rect for _,_,rect in group)
    raw=masks|visual
    w,h=image.size
    result=Image.new('RGB',(w,h))
    result.paste(image.convert('RGB'))
    ocr_rects={rect for _,_,rect in prepared['ocr'][1]} if 'ocr' in prepared else set()
    for x,y,r,b in raw:
        if (x,y,r,b) in ocr_rects:
            px,py=8,min(14,max(8,math.ceil((b-y)*.68)))
        elif (x,y,r,b) in visual:
            px,py=9,7
        else:
            px,py=3,3
        area=(max(0,x-px),max(0,y-py),min(w,r+px),min(h,b+py))
        result.paste((0,0,0),area)
        if painted is not None: painted.append(area)
    safe={}
    for key,(text,regions,hits) in prepared.items():
        extra=[Hit(a,b,'PRIVATE','overlap') for a,b,rect in regions
               if a<b and any(touches(rect,m) for m in raw)]
        safe[key]=replace(text,hits+extra)
    return result,dict(text=safe,evidence=dict(evidence),regions=len(raw),
                       status='review_required' if raw else 'withheld',upload_allowed=False)

def open_frame(path):
    with Image.open(path) as raw:
        if raw.format!='PNG' or raw.getexif().get(274,1)!=1 or getattr(raw,'is_animated',False):
            raise ValueError('Provide a single, upright PNG screenshot')
        if 'A' in raw.getbands() or 'transparency' in raw.info:
            rgba=raw.convert('RGBA')
            frame=Image.new('RGB',raw.size,'white')
            frame.paste(rgba,mask=rgba.getchannel('A'))
            return frame
        return raw.convert('RGB')

def process_frame(image,detector,vision,strict=False,reader=native_ocr):
    ocr_image=scaled(image)
    trace=reader(ocr_image)
    if (trace['width'],trace['height'])!=ocr_image.size:
        raise ValueError('OCR dimensions changed')
    return fuse(image,{'ocr':trace},detector,vision,strict=strict)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('input',type=Path)
    p.add_argument('--out',required=True,type=Path,help='New local output directory')
    p.add_argument('--ocr',type=Path)
    p.add_argument('--ax',type=Path)
    p.add_argument('--ax-only',action='store_true')
    p.add_argument('--frame-id')
    p.add_argument('--model',choices=['small','nano','nano3','off'],default='nano3')
    p.add_argument('--no-ner',action='store_true')
    p.add_argument('--compact',action='store_true',help='Rules and checksums without GLiNER or Presidio')
    p.add_argument('--strict',action='store_true',help='Keep model hits even on apparent interface text')
    p.add_argument('--include-text',action='store_true',help='Write potentially sensitive OCR/AX drafts for local review')
    args=p.parse_args()
    if os.name=='nt' and args.out.resolve().drive.upper()!='D:': p.error('Output must be on D:')
    if args.out.exists(): p.error('Choose a new output directory')
    if args.ax_only and (not args.ax or args.ocr): p.error('--ax-only requires --ax and excludes --ocr')
    if (args.ocr or args.ax) and not (args.frame_id or '').strip(): p.error('Trace files require --frame-id')
    if args.input.suffix.lower()=='.txt':
        if args.ax or args.ocr or args.frame_id: p.error('Trace options require a PNG')
        raw=args.input.read_text(encoding='utf-8-sig')
        safe=(CompactDetector() if args.compact else Detector(not args.no_ner)).redact(raw)
        if safe==raw: p.error('No text changes. Withheld for manual review.')
        args.out.mkdir(parents=True)
        (args.out/'redacted.txt').write_text(safe,encoding='utf8')
        print('Text draft for local review only. Do not upload automatically.')
        return
    image=open_frame(args.input)
    streams={}
    if not args.ax_only:
        if args.ocr: streams['ocr']=json.loads(args.ocr.read_bytes())
        else:
            ocr_image=scaled(image)
            streams['ocr']=native_ocr(ocr_image)
            streams['ocr']['frame_id']=args.frame_id
            if (streams['ocr']['width'],streams['ocr']['height'])!=ocr_image.size: raise ValueError('OCR dimensions changed')
    if args.ax: streams['ax']=json.loads(args.ax.read_bytes())
    validate_frame(streams,args.frame_id)
    external=[streams[key] for key in ('ocr','ax') if getattr(args,key)]
    if any('pixel_id' not in source for source in external):
        p.error('External traces require pixel_id from the original capture')
    model=args.model
    vision=load_vision(model)
    detector=CompactDetector() if args.compact else Detector(not args.no_ner)
    result,report=fuse(image,streams,detector,vision,args.frame_id,strict=args.strict)
    if not report['regions'] or image.tobytes()==result.tobytes():
        p.error('No visible changes. Frame withheld for manual review.')
    if not args.include_text: report.pop('text')
    args.out.mkdir(parents=True)
    result.save(args.out/'redacted.png')
    (args.out/'redacted.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Review locally before sharing. Mask regions:',report['regions'])

if __name__=='__main__':
    try: main()
    except Exception as exc:
        raise SystemExit(f'No export confirmed ({type(exc).__name__}). Check inputs and local models.') from None
