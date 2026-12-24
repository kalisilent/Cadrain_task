"""Independent local behaviour probes. No training or changes to the redactor. Fictional inputs."""
import json,sys,time,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from run_local import Engine,ROOT
from redact import fuse,scaled,flatten
from detect import plain_hits,replace
from collections import Counter

# Probe plausible private values and controls. Some are exploratory beyond the trained classes.
CASES=[
 ('email','Send updates to','lucy+sales@example.org'),
 ('name','Assigned to','Aparna Verma'),
 ('india_phone','Call back','+91 98765 43210'),
 ('us_phone','Direct line','+1 (202) 555-0171'),
 ('pan','PAN','ABCPD1234F'),
 ('card','Card number','4111 1111 1111 1111'),
 ('dob','Birth date','2001-11-24'),
 ('password','Password','orchid rain maple'),
 ('token','DEPLOY_BOT_TOKEN','tQ8phY 5YBeJ4 MxyiZ7'),
 ('channel','Discuss in','#compensation-draft'),
 ('repo','Repository','falcon/payroll-sync'),
 ('url','Private link','https://intranet.example.org/staff/52'),
 ('address','Billing address','71 Lake Avenue'),
 ('id','Employee ID','EMP-547190'),
 ('company','Client','Velvet Junction Ltd'),
 ('handle','Reach out to','@lucy_91'),
 ('explore_otp','One-time passcode','428613'),
 ('explore_uk_phone','Customer contact','020 7946 0167'),
 ('explore_upi','Pay using','aruna.test@okbank'),
 ('explore_account','Bank account','000412340009'),
 ('clean_build','Latest build','2.14.3'),
 ('clean_status','Review status','Pending'),
 ('clean_timer','Estimated time','14 minutes'),
 ('clean_progress','Completed','78%'),
 ('clean_menu','Settings','Notifications'),
 ('clean_queue','Queue length','184')]
def fixture(label,value):
    im=Image.new('RGB',(920,340),'#f1f4f7')
    pen=ImageDraw.Draw(im)
    font=ImageFont.truetype('segoeui.ttf',19)
    pen.rectangle((0,0,920,54),fill='#20334f')
    pen.text((24,13),'Workspace    /    Details',fill='white',font=font)
    pen.rectangle((40,86,880,265),fill='white')
    pen.text((65,114),label,fill='#304054',font=font)
    pen.text((65,219),'Close      Save changes',fill='#345586',font=font)
    ref=im.copy()
    pen.text((65,156),value,fill='#17283c',font=font)
    ink=ImageChops.difference(ref,im)
    return im,ink,ink.getbbox()

def peak():
    import ctypes as c
    class Memory(c.Structure):
        _fields_=[('size',c.c_ulong),('faults',c.c_ulong),('peak',c.c_size_t),('current',c.c_size_t),('rest',c.c_size_t*6)]
    m=Memory()
    m.size=c.sizeof(m)
    if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(m),m.size):return round(m.peak/2**20,1)

def main():
    tried=Counter()
    def offline(event,args):
        if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):
            tried[event]+=1
            raise PermissionError('No external connection in local audit')
    sys.addaudithook(offline)
    t=time.perf_counter()
    compact='--compact' in sys.argv
    engine=Engine(compact)
    init=round(time.perf_counter()-t,2)
    print('Model init seconds',init,flush=True)
    rows=[]
    try:
        for case,label,value in CASES:
            raw=label+': '+value
            hits=plain_hits(engine.detector,raw)
            covered=set(i for h in hits for i in range(h.start,h.end))
            private_indices={i for i in range(len(label)+2,len(raw)) if raw[i].isalnum()}
            im,ink,box=fixture(label,value)
            trace=engine.worker(scaled(im))
            result,report=fuse(im,{'ocr':trace},engine.detector,engine.vision)
            # Count exposed glyphs from independent pixels. No white padding in the target.
            miss=ImageChops.multiply(result,ink).getbbox() is not None
            # A literal survivor proves a leak. The converse cannot rule out fragments or OCR errors.
            exposed=value.casefold() in report['text']['ocr'].casefold()
            row=dict(case=case,plain_full=private_indices<=covered,
                     plain_changed=replace(raw,hits)!=raw,pixel_full=not miss,
                     native_exact_survivor=exposed,any_masks=bool(report['regions']))
            # Host provides a scaled AX field tagged sensitive, without passing it to the OCR-only run.
            if not case.startswith('clean'):
                node=dict(width=460,height=170,lines=[dict(words=[dict(
                    box=[coord/2 for coord in box],text=value,sensitive=True)])])
                out,both=fuse(im,{'ocr':dict(trace,frame_id=case),'ax':dict(node,frame_id=case)},engine.detector,engine.vision,case)
                row['tagged_ok']=(not ImageChops.multiply(out,ink).getbbox()
                    and value.casefold() not in json.dumps(both['text']).casefold())
            rows.append(row)
            print(case, row['plain_full'], row['pixel_full'],row['native_exact_survivor'],flush=True)
        # A secure node may be mirrored by a second node with no semantic tag.
        def node(x,role=''):return dict(text='violet',role=role,box=[x,50,x+62,74])
        s=dict(width=920,height=340,lines=[dict(words=[node(20,'password')]),dict(words=[node(305)])])
        _,rep=fuse(Image.new('RGB',(920,340),'white'),{'ax':dict(s,frame_id='test')},engine.detector,frame_id='test')
        mirror='violet' in rep['text']['ax'].lower()
        # The app must reject malformed geometry even when it is subpixel.
        invalid=dict(width=920,height=340,lines=[dict(words=[dict(text='demo',sensitive=True,box=[44.6,70.6,44.5,70.5])])])
        try:
            flatten(invalid,(920,340))
            accepted=True
        except ValueError: accepted=False
        data=dict(rows=rows,init_seconds=init,peak_python_MiB=peak(),python_network_attempts=dict(tried),
                  mirrored_value_survives=mirror,inverted_box_accepted=accepted)
        profile='compact8' if compact else 'recheck8'
        (ROOT/f'tmp/{profile}-probes.json').write_text(json.dumps(data,indent=2))
        print({k:v for k,v in data.items() if k!='rows'})
    finally:engine.close()
if __name__=='__main__': main()
