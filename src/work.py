"""Small, reproducible workplace preview. Requires setup.ps1 and local Chrome."""
import argparse
from layouts import shell
from datetime import date
import html
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
from faker import Faker

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
TMP = ROOT / 'tmp'
APPS = {
    'form': ('Relay', 'New customer', 'Contacts|Accounts|Import|Exports'),
    'chat': ('Thread', 'Operations', '# onboarding|# product|# support|# releases'),
    'crm': ('Relay', 'Sales', 'Customers|Pipeline|Deals|Reports'),
    'ticket': ('Issueboard', 'Support', 'Active tickets|My queue|Resolved|Archive'),
    'terminal': ('Console', 'Shell', 'Local shell|Build log|Output|Processes'),
    'code': ('Slate', 'Project', 'config.env|main.py|README.md|settings.json'),
    'settings': ('Studio', 'Preferences', 'Profile|Security|Notifications|Appearance'),
    'document': ('Draft', 'Documents', 'Handover|Requirements|Meeting notes|Archive'),
    'sheet': ('Ledger', 'Workbook', 'Contacts|Approvals|Pending|Archived'),
    'email': ('Post', 'Mail', 'Inbox|Starred|Sent|Drafts|Archive'),
}
DEFAULT = {k:k for k in 'person email phone id secret handle company address date url repo channel'.split()}

def identity(fake):
    first, last = fake.first_name(), fake.last_name()
    handle = re.sub('[^a-z]', '', (first+'.'+last).lower())[:21] or 'contact'
    return dict(person=first+' '+last,email=handle+'@example.com',
                phone='+1 (202) 555-01'+fake.numerify('##'),id=fake.numerify('AC-######'),
                address=fake.numerify('###')+' Example Lane',company=fake.last_name()+' Demo Labs',
                secret='DEMO_ONLY_'+fake.bothify('????####????'),handle='@'+handle,
                date=str(fake.date_between(start_date=date(1996,1,1),end_date=date(2006,1,1))),
                repo='demo/'+handle,url='https://example.org/'+handle,channel='#case-'+fake.numerify('####'))

def render_body(app, people, variant):
    def t(k,n=0):
        return f'<span data-p="{k}">{html.escape(people[n][k])}</span>'
    def card(content):
        return '<div class="box">'+content+'</div>'
    a,b=t('person'),t('email')
    if app in ('form','settings'):
        data=[('Full name','person'),('Email address','email'),('Mobile','phone'),
              ('Company','company'),('Street address','address'),('Account reference','id')]
        if app=='settings':
            data[3:]=[('Username','handle'),('Date of birth','date'),('Profile link','url')]
        cells=''
        for i,(label,k) in enumerate(data):
            v=t(k)
            if variant=='blank' or (variant=='partial' and i>=2):
                v='<em>Enter '+label.lower()+'</em>'
            elif variant=='partial' and i==1:
                v='<span data-p="email">'+html.escape(people[0][k].split('@')[0][:6])+'@</span>'
            cells+=f'<div><small>{label}</small><div class="field">{v}</div></div>'
        title='Personal details' if app=='settings' else 'Contact information'
        return card(f'<h2>{title}</h2><div class="grid">{cells}</div><footer><em>Cancel</em><button>Save changes</button></footer>')
    if app in ('crm','sheet'):
        sheet=app=='sheet'
        headers=['1' if sheet else '', 'Name','Email','Phone','Reference']
        headers+=['Region','Status'] if sheet else ['Stage']
        rows=['<table>']
        if sheet:
            rows.append('<tr><td></td>'+''.join(f'<td>{c}</td>' for c in 'ABCDEF')+'</tr>')
        rows.append('<tr>'+''.join(f'<th>{h}</th>' for h in headers)+'</tr>')
        for i in range(len(people)):
            email=t('email',i)
            if i==0 and not sheet:
                email=f'<span class="clip">{email}</span>'
            cells=[i+1+int(sheet),t('person',i),email,t('phone',i),t('id',i)]
            if sheet:
                cells.extend([['East','West','North'][i%3],['Open','Paid'][i%2]])
            row='<tr>'+''.join(f'<td>{v}</td>' for v in cells)
            if not sheet:
                row+='<td class="stage">'+['Active','Review','New'][i%3]+'</td>'
            rows.append(row+'</tr>')
        if sheet:
            rows.extend(f'<tr><td>{i}</td>'+6*'<td></td>'+'</tr>' for i in range(len(people)+2,34))
        return ''.join(rows)+'</table>'
    if app=='chat':
        return (f'<div class="bubble"><b>{a}</b> &nbsp; <small>09:17</small><br>Can we move this request to {t("channel")}?</div>'
                f'<div class="bubble"><b>{t("person",1)}</b> &nbsp; <small>09:20</small><br>Yes. Here is the screenshot from support.'
                f'<canvas width="405" height="78" data-value="{people[1]["email"]}"></canvas></div>'
                f'<div class="bubble"><b>{a}</b> &nbsp; <small>09:23</small><br>Thanks, I will follow up with {t("handle",1)}.</div>'
                '<div class="field"><em>Write a message…</em></div>')
    if app=='ticket':
        return card(f'<small>OPEN &nbsp; / &nbsp; Customer support</small><h2>Missing account invitation</h2>Reported by {a}<p>Send the new invitation to <span id="anchor">{b}</span></p><p>Reference &nbsp; {t("id")}</p>')+card('<h2>Activity</h2>Assigned to the onboarding team.')+'<div id="popup"><b>Move to another queue?</b><p>Keep the customer history.</p><button>Continue</button></div>'
    if app=='terminal':
        return f"""<pre><b>workspace ~ $</b> status --local
<i>Active profile</i>   {t('handle')}
<i>Repository</i>       {t('repo')}

<b>workspace ~ $</b> run preview
[info] Reading local configuration
[info] Contact: {b}
[info] URL: {t('url')}
[info] Preview ready

<b>workspace ~ $</b> ▍</pre>"""
    if app=='code':
        return f"""<pre><small> 1   # Local preview profile</small>
 2   <b>CONTACT</b> = <i>"{b}"</i>
 3   <b>API_TOKEN</b> = <i>"{t('secret')}"</i>
 4   <b>PROJECT</b> = <i>"{t('repo')}"</i>
 5   <b>DEBUG</b> = true
 6
 7   <small># Release notifications</small>
 8   <b>CHANNEL</b> = <i>"{t('channel')}"</i></pre>"""
    if app=='document':
        return f'<div class="paper"><small>OPERATIONS &nbsp; / &nbsp; INTERNAL</small><h1>Account handover</h1><p>Prepared for {a} at {t("company")}.</p><h2>Delivery details</h2><p>Please send the welcome pack to {t("address")}. Confirm receipt by calling {t("phone")}.</p><h2>Next steps</h2><p>Verify the account and schedule the first review.</p><p class="faint">Internal reference &nbsp; {t("id")}</p></div>'
    return card(f'<small>INBOX &nbsp; / &nbsp; Today, 10:23</small><h2>Revised delivery details</h2><b>{a}</b> &nbsp; {b}<hr><p>Hi team,</p><p>Please confirm the delivery address for {t("person",1)}.</p><p>{t("address",1)}<br>{t("phone",1)}</p><p>Thanks,<br>{a}</p><button>Reply</button>')

def chrome_render(page, target, width, height):
    source=TMP/'work-preview.html'
    source.write_text(page,encoding='utf8')
    chrome=os.getenv('CHROME') or shutil.which('google-chrome') or (r'C:\Program Files\Google\Chrome\Application\chrome.exe' if os.name=='nt' else '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    proc=subprocess.run([chrome,'--headless','--disable-gpu','--disable-background-networking',
        '--disable-extensions','--no-first-run','--disable-sync','--disable-component-update',
        f'--user-data-dir={TMP/"work-profile"}',f'--disk-cache-dir={TMP/"work-cache"}',
        '--hide-scrollbars','--force-device-scale-factor=1',f'--window-size={width},{height}',
        '--dump-dom',f'--screenshot={target}',source.as_uri()],capture_output=True,timeout=45,check=True)
    if struct.unpack('>II',target.read_bytes()[16:24])!=(width,height):
        raise ValueError('Wrong screenshot size')
    return json.loads(re.search(rb'<title>(.*?)</title>',proc.stdout)[1])

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--count',type=int,default=12)
    cli.add_argument('--seed',type=int,default=26)
    cli.add_argument('--taxonomy',type=Path,help='JSON mapping from source keys to category names')
    cli.add_argument('--verify',action='store_true',help='Render matching frames with all tagged glyphs hidden')
    args=cli.parse_args()
    if args.count<1: cli.error('count must be positive')
    if os.name=='nt' and (ROOT.drive.upper()!='D:' or Path(os.environ['TEMP'])!=TMP):
        cli.error('Run setup.ps1 from D: first')
    TMP.mkdir(exist_ok=True)
    mapping=DEFAULT.copy()
    if args.taxonomy: mapping.update(json.loads(args.taxonomy.read_text(encoding='utf-8-sig')))
    if not all(isinstance(v,str) and v for v in mapping.values()): cli.error('Invalid categories')
    labels=list(dict.fromkeys(mapping.values()))
    template=(SRC/'work.html').read_text(encoding='utf-8-sig')
    out=ROOT/'samples'/f'desktop-{args.seed}-{args.count}'
    out.mkdir(parents=True,exist_ok=True)
    images,annotations,extra=[],[],[]
    for i in range(args.count):
        pos=i%12
        app='form' if pos<3 else list(APPS)[pos-2]
        variant=['blank','partial','full'][pos] if pos<3 else 'full'
        group=i-pos if pos<3 else i
        seed=args.seed+group+group//12
        rng=random.Random(seed)
        fake=Faker('en_IN' if (seed+group//3)%2==0 else 'en_US')
        fake.seed_instance(seed)
        people=[identity(fake) for _ in range(rng.randint(4,9))]
        w,h=rng.choice([(1280,800),(1440,900),(1366,768)])
        _,_,nav=APPS[app]
        links=''.join(f'<div>{n}</div>' for n in nav.split('|'))
        values=dict(THEME='dark' if app in ('terminal','code') or seed%2 else 'light',
                    APP=app,FONT=rng.choice(['Arial','Segoe UI','Calibri']),ZOOM=rng.choice([.9,1,1.1]),
                    HEIGHT=h,CONTENT=shell(app,people,render_body(app,people,variant),links))
        values['HEIGHT']=str(h/values['ZOOM'])+'px'
        values['WIDTH']=str(w/values['ZOOM'])+'px'
        page=re.sub(r'\b('+'|'.join(values)+r')\b',lambda m:str(values[m[0]]),template)
        name=f'{i+1:04d}-{app}-{variant}.png'
        meta=chrome_render(page,out/name,w,h)
        if args.verify:
            reference=page.replace('</style>','[data-p]{visibility:hidden!important}</style>').replace('ctx.fillText(v,18,57);','')
            chrome_render(reference,TMP/('reference-'+name),w,h)
        images.append(dict(id=i+1,file_name=name,width=w,height=h))
        extra.append(dict(image_id=i+1,app=app,variant=variant,seed=seed,theme=values['THEME'],
                          font=values['FONT'],zoom=values['ZOOM'],fields_xyxy=meta['fields'],layout_group=app))
        for k,x,y,bw,bh,source in meta['boxes']:
            if not (0<=x<x+bw<=w and 0<=y<y+bh<=h): raise ValueError(name)
            annotations.append(dict(id=len(annotations)+1,image_id=i+1,category_id=labels.index(mapping[k])+1,
                                    bbox=[x,y,bw,bh],area=bw*bh,iscrowd=0,source=source))
        print(name,len(meta['boxes']),flush=True)
    coco=dict(images=images,annotations=annotations,categories=[dict(id=i+1,name=v) for i,v in enumerate(labels)])
    for filename,data in [('annotations.json',coco),('metadata.json',extra)]:
        (out/filename).write_text(json.dumps(data,indent=2),encoding='utf8')
    viewer=(SRC/'review.html').read_text(encoding='utf-8-sig')
    (out/'index.html').write_text(viewer.replace('COCO_DATA',json.dumps(coco).replace('<',r'\u003c')),encoding='utf8')

if __name__=='__main__':
    main()
