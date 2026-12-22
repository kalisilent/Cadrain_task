"""Prepare synthetic screen data locally. Run from the project root after setup.ps1."""
import argparse, collections, hashlib, html, json, os, random, re, struct, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from work import ROOT, SRC, TMP, APPS, DEFAULT, identity, Faker, render_body, shell
from pilot import alternate, negative, CSS, bar

TEMPLATE=(SRC/'work.html').read_text(encoding='utf-8-sig').replace(
    '<link rel="stylesheet" href="../src/layouts.css">',
    '<style>'+(SRC/'layouts.css').read_text(encoding='utf-8-sig')+CSS+'</style>'
).replace('<script>','<script>(()=>{').replace('</script>','})();</script>')
TEMPLATE=TEMPLATE.replace('r.left-1,r.top-1,r.right+1,r.bottom+1','r.left-2,r.top-2,r.right+2,r.bottom+2').replace('x-2,y-z*m.actualBoundingBoxAscent-2,x+z*m.width+2,y+z*m.actualBoundingBoxDescent+2','x-3,y-z*m.actualBoundingBoxAscent-3,x+z*m.width+3,y+z*m.actualBoundingBoxDescent+3')
KINDS=list(DEFAULT)
CAPTIONS=dict(zip(KINDS,['Contact','Email','Phone','Reference','Access key','Username','Organization','Address','Birth date','Private link','Project','Team room']))
POLICIES=[
    ('Access permissions',['secret','handle','repo','channel','url']),
    ('Partner directory',['company','address','date','phone','id']),
    ('Team connections',['channel','repo','url','handle','secret']),
    ('Member profile',['date','company','address','person','email']),
    ('Service credentials',['repo','secret','url','channel']),
    ('Benefits enrollment',['date','address','company','id']),
    ('Integration settings',['secret','handle','channel','repo','url']),
    ('Staff information',['date','address','company','phone'])]
SCENES=list(APPS)+list(range(8))+['clean','clean']
BASES={'train':100000,'valid':200000,'test':300000}

def value(k,p):
    return f'<span data-p="{k}">{html.escape(p[k])}</span>'

def directory(split,policy,people,rng):
    title,keys=POLICIES[policy]
    keys=rng.sample(keys,len(keys))
    n=rng.randint(2,4)
    people=people[:n]
    if split=='train':
        if rng.random()<.5:
            blocks=[]
            for p in people:
                lines=''.join(f'<div><small>{CAPTIONS[k]}</small><br>{value(k,p)}</div>' for k in keys)
                blocks.append('<div class="box"><div class="grid">'+lines+'</div></div>')
            return bar('Workspace　　 /　　 '+title,'Filter　　 Sort　⌄','brand')+'<div class="desk columns">'+''.join(blocks)+'</div>'
        rows=''.join('<tr><td>'+CAPTIONS[k]+'</td>'+''.join('<td>'+value(k,p)+'</td>' for p in people[:3])+'</tr>' for k in keys)
        return '<main><aside><strong>Administration</strong><div>Directory</div><div>Groups</div><div>Permissions</div></aside><section><h1>'+title+'</h1>'+bar('Overview　　　 Records','Export')+'<table>'+rows+'</table></section></main>'
    if split=='valid':
        rows=''.join('<div class="frame pad">'+''.join(f'<small>{CAPTIONS[k]}</small><p>{value(k,p)}</p>' for k in keys)+'</div>' for p in people[:3])
        return '<div class="desk"><h1>'+title+'</h1><div class="stack">'+rows+'</div></div>'
    return review_panel(title,keys,people[:2])

def review_panel(title,keys,people):
    rows=''
    for i,p in enumerate(people):
        for k in keys:
            rows+=f'<tr><td>{i+1}</td><td>{CAPTIONS[k]}</td><td>{value(k,p)}</td><td>Pending</td></tr>'
    return bar('◆　 Record review','Audit history　　 Preferences','brand')+'<div class="desk"><h1>'+title+'</h1><div class="folders"><div class="rail">Inbox<br>To review<br>Approved<br>Returned</div><table style="font-size:14px"><tr><th>Row</th><th>Attribute</th><th>Submitted value</th><th>State</th></tr>'+rows+'</table></div></div>'

def unseen(app,people,rng):
    keys={'form':'person email address phone','settings':'date handle url','chat':'channel handle email',
          'terminal':'repo secret url','code':'secret repo handle','crm':'company address id',
          'sheet':'company date id','email':'person email phone','document':'company address date',
          'ticket':'id handle channel'}[app].split()
    rng.shuffle(keys)
    # A separate print-style handoff and an activity timeline, reserved for the test split.
    title=APPS[app][1]
    if rng.random()<.5:
        records=''.join('<h2>Update '+str(i+1)+'</h2><p>'+'　　 /　　 '.join(value(k,p) for k in keys)+'</p><hr>' for i,p in enumerate(people[:3]))
        return '<div class="paper"><small>OPERATIONS　　 /　　 INTERNAL COPY</small><h1>'+title+' summary</h1>'+records+'<small>Page 1 of 1</small></div>'
    logs=''.join(bar(f'◷　 10:{i+11}　　 {CAPTIONS[k]} updated',value(k,p)) for i,p in enumerate(people[:3]) for k in keys)
    return '<div class="desk"><h1>'+title+' activity</h1><div class="frame">'+logs+'</div></div>'

def make(split,i,fakes):
    seed=BASES[split]+i
    rng=random.Random(seed)
    fake=fakes[rng.randrange(2)]
    fake.seed_instance(seed)
    people=[identity(fake) for _ in range(6)]
    for p in people:
        p['secret']=rng.choice(['sample_','test-','EXAMPLE.','mock_',''])+fake.bothify(rng.choice(['????####????####','##???-???#-????','????_##??##??','??##??##??##??##']))
        p['repo']=fake.word()+'/'+fake.word()+'-'+str(rng.randrange(90))
        p['channel']='#'+fake.word()+'-'+str(rng.randrange(100,999))
        p['url']='https://'+rng.choice(['team','docs','projects'])+'.example.org/'+fake.word()+'/'+str(rng.randrange(9999))
        p['company']=fake.last_name()+' '+rng.choice(['Systems','Analytics','Studio','Works','Group'])
        p['address']=fake.numerify('###')+' '+fake.last_name()+' '+rng.choice(['Road','Lane','Avenue','Way'])
        p['date']=rng.choice([p['date'],'/'.join(p['date'].split('-')[::-1])])
    w,h=rng.choice([(1280,800),(1366,768),(1440,900),(1536,864)])
    zoom=rng.choice([.85,.9,1,1.05])
    theme=rng.choice(['light','dark'])
    font=rng.choice(['Arial','Segoe UI','Calibri'])
    item=SCENES[i%20]
    variant='full'
    style='batch'
    if item=='clean':
        variant='clean'
        app={'train':['inventory','build'],'valid':['performance','help'],'test':['storage','network']}[split][i%2]
        if split=='test':
            rows=''.join(bar(f'Worker {j+1}',f'{rng.randrange(10000,99000):,} bytes　　 {rng.randrange(5,97)}%') for j in range(8))
            content='<div class="desk"><h1>'+app.title()+' statistics</h1>'+rows+'</div>'
        else:
            title,body=negative(app)
            body=re.sub(r'\d[\d,]{2,}',lambda m:f'{rng.randrange(1000,999999):,}',body)
            content=bar(title,'Live metrics','brand')+'<div class="desk">'+body+'</div>'
        group=app
    elif isinstance(item,int):
        app='directory'
        group=split+'-directory'
        content=directory(split,item,people,rng)
    else:
        app=item
        group=split+'-'+app
        if app=='form' and split!='test' and (i//20)%3==0: variant='partial'
        if split=='train':
            style=app
            if app in ('terminal','code'): theme='dark'
            people=people[:rng.randint(3,5)]
            links=''.join('<div>'+n+'</div>' for n in APPS[app][2].split('|'))
            content=shell(app,people,render_body(app,people,variant),links)
        elif split=='valid':
            title,body=alternate(app,people,variant)
            content=bar(title,'Overview　　 History　　 Help','banner')+'<div class="desk">'+body+'</div>'
        else:
            content=unseen(app,people,rng)
            group='test-activity'
    css=f'<style>body{{--accent:{rng.choice(["#397198","#ad5463","#247a65"])};}}.desk{{max-width:{rng.choice([1050,1120,1190])}px}}.batch td,.batch th{{padding:8px 10px}}.batch{{font-size:{rng.choice([14,15,16])}px}}</style>'
    params=dict(THEME=theme,APP=style,FONT=font,ZOOM=str(zoom),HEIGHT=f'{h/zoom}px',WIDTH=f'{w/zoom}px',CONTENT=css+content)
    page=re.sub(r'\b('+'|'.join(params)+r')\b',lambda m:params[m[0]],TEMPLATE)
    return page,dict(seed=seed,app=app,layout_group=group,variant=variant,width=w,height=h,theme=theme,font=font,zoom=zoom)

def worker(slot,work,out):
    fakes=[Faker('en_IN'),Faker('en_US')]
    proc=subprocess.Popen(['node',str(SRC/'render.mjs'),str(slot)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf8')
    try:
        for split,i in work:
            dest=out/split
            name=f'{split}-{i:05d}.png'
            record=dest/(name+'.json')
            if record.is_file() and (dest/name).is_file() and not REFRESH:
                previous=json.loads(record.read_bytes())
                if previous.get('recipe')!=RECIPE:
                    raise RuntimeError(f'{record}: different or untracked recipe. Use --refresh to regenerate, or preserve the existing set.')
                if not previous['reference'] or (out/'references'/('reference-'+name)).is_file():
                    continue
            page,meta=make(split,i,fakes)
            reference=str(out/'references'/('reference-'+name)) if i%100<20 and (i<20 or i%100==i//100%20) else None
            request=dict(width=meta['width'],height=meta['height'],html=page,path=str(dest/name),reference=reference)
            proc.stdin.write(json.dumps(request)+'\n')
            proc.stdin.flush()
            result=json.loads(proc.stdout.readline())
            if (not result['boxes'])!=(meta['variant']=='clean'): raise ValueError(name)
            record.write_text(json.dumps(dict(**meta,**result,reference=bool(reference),recipe=RECIPE)),encoding='utf8')
            if i%250==0: print(split,i,round(time.monotonic()-START,1),'sec',flush=True)
    finally:
        proc.stdin.close()
        proc.wait(timeout=15)

if __name__=='__main__':
    import importlib.metadata
    digest=hashlib.sha256(importlib.metadata.version("Faker").encode())
    for source in ('batch.py','work.py','work.html','layouts.py','layouts.css','pilot.py','render.mjs'):
        digest.update((SRC/source).read_bytes())
    RECIPE=digest.hexdigest()
    START=time.monotonic()
    parser=argparse.ArgumentParser()
    parser.add_argument('--sizes',nargs=3,type=int,default=[20,20,20])
    parser.add_argument('--workers',type=int,default=3)
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    REFRESH=args.refresh
    if min(args.sizes)<1 or max(args.sizes)>100000 or not 1<=args.workers<=8:
        parser.error("Use positive counts up to 100000 per split and 1 to 8 workers")
    if os.name=='nt' and (ROOT.drive.upper()!='D:' or Path(os.environ['TEMP'])!=TMP): parser.error('Run setup.ps1 first')
    out=ROOT/'tmp'/('screens-'+'-'.join(map(str,args.sizes)))
    (out/'references').mkdir(exist_ok=True,parents=True)
    jobs=[]
    for split,size in zip(BASES,args.sizes):
        (out/split).mkdir(parents=True,exist_ok=True)
        jobs.extend((split,i) for i in range(size))
    with ThreadPoolExecutor(args.workers) as pool:
        tasks=[pool.submit(worker,j,jobs[j::args.workers],out) for j in range(args.workers)]
        for task in tasks: task.result()
    print('Rendered in',round(time.monotonic()-START,1),'seconds')


