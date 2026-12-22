"""Build a small layout-disjoint COCO pilot from the approved preview and new scenes."""
import html
import json
import os
import re
import shutil
from pathlib import Path
from work import ROOT, SRC, TMP, Faker, chrome_render, identity
from layouts import bar

BASE=ROOT/'samples/desktop-26-12'
OUT=ROOT/'data/pilot'
CSS="""
.banner{background:#125451;color:white;padding:15px 30px;display:flex;justify-content:space-between}
.desk{max-width:1120px;margin:30px auto;padding:0 24px}
.frame{background:var(--paper);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.pad{padding:24px 32px}.columns{display:grid;grid-template-columns:1fr 1fr;gap:22px}
.stack{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}
.folders{display:grid;grid-template-columns:250px auto;min-height:490px}
.rail{background:var(--tint);padding:24px;line-height:2.5}
.frame p{margin:14px 0}.frame h2{margin:10px 0}.frame .bar{padding:12px 22px}
pre{font-size:15px;line-height:1.8}
.term{background:#111b2a;color:#e6edf8;padding:24px 30px;min-height:300px}
.frame label{display:inline-block;color:var(--muted);width:175px}
.hint{border-left:4px solid #4f98bd;padding:12px 20px;background:var(--tint)}
"""
NEGATIVES={
    'inventory': ('Stock overview','Warehouse balances',[
        ('Packaging rolls','10,240','645','9,595'),('Desk lamps','2,100','380','1,720'),
        ('Storage bins','3,806','95','3,711'),('Mailers','15,000','2,300','12,700')]),
    'build': ('Run details','Build output',None),
    'performance': ('System monitor','Resource usage',[
        ('File indexer','2.3%','42 MB','240 MB'),('Renderer','6.7%','512 MB','1,024 MB'),
        ('Audio service','0.1%','28 MB','100 MB'),('Sync service','1.5%','64 MB','128 MB')]),
    'help': ('Help center','Troubleshoot a failed upload',None)
}

def negative(app):
    title, sub, rows=NEGATIVES[app]
    if rows:
        fields=['Item','On hand','Reserved','Available'] if app=='inventory' else ['Process','CPU','Memory','Limit']
        body='<table><tr>'+''.join(f'<th>{s}</th>' for s in fields)+'</tr>'
        body+=''.join('<tr>'+''.join(f'<td>{v}</td>' for v in row)+'</tr>' for row in rows)+'</table>'
        if app=='performance':
            body=bar('Overview　　 Processes　　 Storage','Refresh every 5 seconds')+body
        else:
            body=bar('All items　　 Low stock　　 Archived','Export table')+body
    elif app=='build':
        body='<pre class="term">[10:05:21] Starting release 4.12.0\n[10:05:22] Fetching dependencies\n[10:05:30] Compiled 12,094 modules\n[10:05:35] 148 tests passed in 4.6s\n[10:05:36] Bundle size 2,097,152 bytes\n[10:05:37] <b>Success</b></pre>'
    else:
        body='<div class="folders"><div class="rail">Getting started<br>Uploading files<br>Network settings<br>Known issues</div><div class="pad"><h2>Error 413</h2><p>Uploads are limited to 52,428,800 bytes per file.</p><div class="hint">Resize large images to 1920 × 1080 and retry.</div><h2>Error 429</h2><p>Wait 60 seconds before the next attempt. Up to 120 requests per minute are allowed.</p></div></div>'
    return title,f'<h1>{sub}</h1><div class="frame">{body}</div>'

def alternate(app, people, variant):
    def t(k,i=0):
        v=people[i][k]
        if app=='form':
            if variant=='blank' or (variant=='partial' and k not in ('person','email')):
                return '<em>Optional</em>'
            if variant=='partial' and k=='email':
                v=v.split('@')[0][:5]+'@'
        return f'<span data-p="{k}">{html.escape(v)}</span>'
    def pane(s):
        return '<div class="frame pad">'+s+'</div>'
    def fields(keys):
        return ''.join(f'<p><label>{k.title()}</label>{t(k)}</p>' for k in keys)
    if app=='form':
        cells=''.join(f'<div><small>{label}</small><div class="field">{t(k)}</div></div>' for label,k in
                      [('Name','person'),('Team email','email'),('Phone','phone'),('Billing address','address')])
        return 'Billing portal', '<div class="columns">'+pane('<small>CHECKOUT　 /　 STEP 2 OF 3</small><h1>Billing details</h1>'+cells+'<footer>Back<button>Continue</button></footer>')+pane('<h2>Subscription summary</h2>'+bar('Team subscription','₹2,400')+bar('Seat count','8')+bar('Monthly total','₹19,200')+'<p>Taxes calculated at checkout.</p>')+'</div>'
    if app=='crm':
        cards=''.join(pane(f'<small>{t("id",i)}</small><h2>{t("person",i)}</h2>{t("company",i)}<p>{t("email",i)}</p><em>Follow up tomorrow</em>') for i in range(6))
        return 'Pipeline','<h1>Open opportunities</h1><div class="stack">'+cards+'</div>'
    if app=='email':
        return 'Outbox',pane('<h1>New message</h1>'+bar('To　　 '+t('email'),'Cc　　 Bcc')+bar('Subject　　 Change of address')+f'<p>Hi {t("person")},</p><p>We updated the mailing address to {t("address")}. Please confirm before dispatch.</p><p>Regards,<br>{t("person",1)}</p><footer><button>Send now</button>Attach　　 Format　　 Discard</footer>')
    if app=='chat':
        return 'Team room',bar('Discussion　 /　 '+t('channel'),'3 members')+''.join(pane(f'<small>10:0{i}　　 {t("handle",i)}</small><p>{line}</p>') for i,line in enumerate(['Can someone confirm the callback number?',t('phone')+' is the new number.','Thanks, I will notify '+t('person',2)+'.']))
    if app=='ticket':
        return 'Service requests','<h1>Follow-up queue</h1>'+''.join(bar(f'<b>{t("id",i)}</b>　　 {title}',t('person',i)+'　　　 Open') for i,title in enumerate(['Update delivery route','Refund requested','Change billing address','Review invoice']))+pane('Selected request　 /　 '+t('email')+'<p>Customer prefers an email reply.</p>')
    if app=='terminal':
        return 'Task runner','<h1>Job output</h1><div class="columns"><pre class="term">Output stream\n\nProfile　'+t('handle')+'\nProject　'+t('repo')+'\n\n<b>Build complete</b></pre><pre class="term">Event log\n\nPublished to\n'+t('url')+'\n\nNotify '+t('email')+'</pre></div>'
    if app=='code':
        return 'Review changes', '<h1>Configuration update</h1>'+bar('Files changed　 1','+ 3　　 − 1')+pane('<pre>  environment.conf\n\n− MODE = local\n+ MODE = preview\n+ KEY = '+t('secret')+'\n+ OWNER = '+t('handle')+'</pre>')+bar('Reviewer　　 '+t('person'),'<button>Approve</button>')
    if app=='settings':
        return 'Member directory','<h1>Account summary</h1><div class="columns">'+pane('<h2>Identity</h2>'+fields(['person','handle','date']))+pane('<h2>Contact</h2>'+fields(['phone','email','url']))+'</div>'
    if app=='document':
        return 'Print preview','<div class="columns">'+pane('<h1>Dispatch note</h1><p>Prepared for '+t('company')+'</p><hr><p>Attention　'+t('person')+'</p><p>'+t('address')+'</p><p>Delivery on the next working day.</p>')+pane('<h2>Print settings</h2>'+bar('Destination','Save as PDF')+bar('Paper size','A4')+bar('Orientation','Portrait')+'<footer>Cancel<button>Save</button></footer>')+'</div>'
    if app=='sheet':
        head='<tr><th>Field</th><th>Primary</th><th>Secondary</th><th>Backup</th></tr>'
        rows=''.join('<tr><td>'+k.title()+'</td>'+''.join('<td>'+t(k,i)+'</td>' for i in range(3))+'</tr>' for k in ['person','phone','id','address'])
        return 'Import review','<h1>Check column mapping</h1><table>'+head+rows+'</table>'+bar('3 records ready','<button>Import</button>')
    raise ValueError(app)

def build(split):
    out=OUT/split
    out.mkdir(parents=True,exist_ok=True)
    orig=json.loads((BASE/'annotations.json').read_text(encoding='utf8'))
    cats=orig['categories']
    lookup={c['name']:c['id'] for c in cats}
    data={'categories':cats,'images':[],'annotations':[]}
    metadata=[]
    if split=='train':
        data=orig
        metadata=json.loads((BASE/'metadata.json').read_text(encoding='utf8'))
        for image in data['images']:
            shutil.copyfile(BASE/image['file_name'],out/image['file_name'])
        scenes=['inventory','build']
    else:
        scenes=['form','form','form','crm','chat','ticket','terminal','code','settings','document','sheet','email','performance','help']
    template=(SRC/'work.html').read_text(encoding='utf8').replace('</style>',CSS+'</style>')
    for i,app in enumerate(scenes):
        idx=len(data['images'])+1
        seed=(2300 if split=='train' else 4200)+(0 if app=='form' else i)
        fake=Faker('en_IN' if seed%2 else 'en_US')
        fake.seed_instance(seed)
        people=[identity(fake) for _ in range(6)]
        variant=('blank','partial','full')[i] if app=='form' else ('clean' if app in NEGATIVES else 'full')
        title,content=negative(app) if app in NEGATIVES else alternate(app,people,variant)
        w,h=(1366,768) if seed%2 else (1440,900)
        theme='dark' if seed%3==1 else 'light'
        values=dict(THEME=theme,APP='pilot',FONT='Segoe UI',ZOOM='1',WIDTH=f'{w}px',HEIGHT=f'{h}px',
                    CONTENT=bar('<b>'+title+'</b>','Overview　　 History　　 Help','banner')+'<div class="desk">'+content+'</div>')
        page=re.sub(r'\b('+'|'.join(values)+r')\b',lambda m:values[m[0]],template)
        name=f'{split}-{idx:02d}-{app}-{variant}.png'
        print(name,flush=True)
        meta=chrome_render(page,out/name,w,h)
        ref=page.replace('</style>','[data-p]{visibility:hidden!important}</style>')
        chrome_render(ref,TMP/('reference-'+name),w,h)
        data['images'].append(dict(id=idx,file_name=name,width=w,height=h))
        metadata.append(dict(image_id=idx,app=app,variant=variant,seed=seed,theme=theme,font='Segoe UI',zoom=1,
                             fields_xyxy=meta['fields'],layout_group='alternate-'+app))
        for k,x,y,bw,bh,source in meta['boxes']:
            data['annotations'].append(dict(id=len(data['annotations'])+1,image_id=idx,category_id=lookup[k],
                bbox=[x,y,bw,bh],area=bw*bh,iscrowd=0,source=source))
    for filename,obj in [('annotations.json',data),('metadata.json',metadata)]:
        (out/filename).write_text(json.dumps(obj,indent=2),encoding='utf8')
    viewer=(SRC/'review.html').read_text(encoding='utf-8-sig').replace('Workplace samples',split.title()+' pilot')
    (out/'index.html').write_text(viewer.replace('COCO_DATA',json.dumps(data)),encoding='utf8')

if __name__=='__main__':
    if os.name=='nt' and (ROOT.drive.upper()!='D:' or Path(os.environ['TEMP'])!=TMP):
        raise SystemExit('Run setup.ps1 from D: first')
    build('train')
    build('valid')

