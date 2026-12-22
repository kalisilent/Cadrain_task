"""Run the Windows field experiment on synthetic controls. Offline HTML is a recording."""
import argparse,base64,html,io,json,subprocess,sys
from pathlib import Path
from PIL import Image
from run_local import Engine, ROOT, open_frame
from recall import pixel_id, review_capture
from redact import convert, scaled


def picture(image):
    buf=io.BytesIO()
    image.save(buf,'PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode('ascii')


def capture():
    command=['powershell.exe','-NoProfile','-NonInteractive','-File',str(ROOT/'src/windows_fields.ps1')]
    result=subprocess.run(command,capture_output=True,check=True,timeout=30)
    data=json.loads(result.stdout)
    image=open_frame(io.BytesIO(base64.b64decode(data['png'])))
    ax=data['ax']
    ax['pixel_id']=pixel_id(image)
    return image,ax


def experiment(engine):
    image,ax=capture()
    words=[line['words'][0] for line in ax['lines']]
    if words[2]['role']!='password' or words[2]['text'] or not words[1]['sensitive']:
        raise RuntimeError('Missing protected control')
    frame=ax['frame_id']
    source=scaled(image)
    ocr=dict(engine.worker(source),pixel_id=ax['pixel_id'],frame_id=frame)
    if source.size!=(ocr['width'],ocr['height']): raise RuntimeError('Stale OCR')
    if not any('mulberry' in w['text'].lower() for l in ocr['lines'] for w in l['words']):
        raise RuntimeError('OCR did not read the example reference')
    cases=[]
    for trace in (None,ax):
        decision=review_capture(engine,image,frame,ax=trace,ocr=ocr,
                                local_review=lambda draft,text:cases.append((draft,text)))
        if decision.status!='review_required' or decision.upload_allowed:
            raise RuntimeError('Unexpected review state')
    before,after=cases
    ref=convert(words[1]['box'],image.size,ax)
    secure=convert(words[2]['box'],image.size,ax)
    if after[0].crop(ref).getbbox() or after[0].crop(secure).getbbox():
        raise RuntimeError('Control was partially exposed')
    if any(v in str(after[1]).lower() for v in ('mulberry','sam@example.org','fictional-only')):
        raise RuntimeError('Unexpected field in text')
    if 'compact' not in after[1]['ax'].lower(): raise RuntimeError('Lost display mode')
    # A stale trace must not invoke the local reviewer, even when dimensions match.
    stale=image.copy()
    stale.putpixel((1,1),(255,0,0))
    check=review_capture(engine,stale,frame,ax=ax,ocr=ocr,local_review=lambda *_:cases.append(None))
    if check.status!='invalid_frame' or len(cases)!=2: raise RuntimeError('Accepted stale trace')
    return image,before,after


def render(image,before,after,compact):
    mode='Compact' if compact else 'Full'
    remains='mulberry' in before[1]['ocr'].lower()
    caption=('The OCR text still contains “mulberry”. This ordinary word identifies a customer in this app.'
             if remains else 'The detector already covered the customer reference in this run.')
    rows=[('Original fixture',image,'Fictional Windows controls. The password value never enters the trace.'),
          ('OCR and vision',before[0],caption),
          ('With accessibility data',after[0],'The app marks customer references private. Windows supplies the protected state and control positions.')]
    blocks=''.join(f'<section><small>0{n} / {title}</small><p>{detail}</p><img alt="{title}" src="{picture(im)}"></section>'
                   for n,(title,im,detail) in enumerate(rows,1))
    content=''.join('<div><strong>'+title+'</strong><pre>'+html.escape(text)+'</pre></div>' for title,text in [
        ('OCR alone',before[1]['ocr']),('OCR with control data',after[1]['ocr']),('Accessibility text',after[1]['ax'])])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Recall | Local field experiment</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#edf3f6;color:#142f44;font:16px/1.5 system-ui}}
main{{margin:3rem auto;max-width:920px;width:94%}}small{{font-weight:750;letter-spacing:.07em;color:#06695d;text-transform:uppercase}}
h1{{font-size:clamp(28px,5vw,44px);line-height:1.15;margin:.6em 0}}img{{display:block;width:100%;border:1px solid #ccdbe5}}
section{{padding:clamp(14px,3vw,28px);background:white;margin:1rem 0;border-radius:12px}}
article{{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:1rem}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 monospace}}footer{{border-left:4px solid #be6a14;padding-left:1em}}</style>
<main><small>Cadrian Recall · Windows CPU · {mode} · Recorded example</small>
<h1>When an ordinary word is private</h1><p>One fictional form, one OCR result and two local runs. The second run adds Windows accessibility information and an app-specific rule.</p>
{blocks}<section><h2>What remains in the text?</h2><article>{content}</article></section>
<footer>The prototype also rejected a changed frame paired with the old trace. Every result still requires local review.
This is an offscreen test with rendered fields, independent of Cadrian’s app. It measures one example and does not establish real-world accuracy.</footer></main></html>"""


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--compact',action='store_true')
    args=parser.parse_args()
    if sys.platform!='win32': parser.error('Windows desktop controls required for this fixture')
    engine=Engine(args.compact)
    try: data=experiment(engine)
    finally: engine.close()
    out=ROOT/'release'/('Recall-controls-compact.html' if args.compact else 'Recall-controls.html')
    if out.resolve().drive.upper()!='D:': raise ValueError('D: only')
    out.parent.mkdir(exist_ok=True)
    out.write_text(render(*data,args.compact),encoding='utf8')
    print('Checked sensitive controls, companion text and stale frame rejection.')
    print(out)

if __name__=='__main__': main()
