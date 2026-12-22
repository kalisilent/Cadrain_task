from pathlib import Path
import unittest, sys
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from detect import Hit, Detector,replace
from redact import fuse,convert,native_ocr,dense_unread

def source(*words):
    return {'width':200,'height':100,'lines':[{'words':list(words)}]}

def word(value,x,role=''):
    return {'text':value,'box':[x,10,x+25,25],'role':role}

from importlib.util import find_spec

@unittest.skipUnless(find_spec('presidio_analyzer'), 'Full profile tests require Presidio')
class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=Detector(ner=False)
        cls.frame=Image.new('RGB',(400,200),'white')
        cls.frame.info['note']='must not leave'

    def test_patterns(self):
        for value in ['+91 98765 43210','9876543210','+1 (202) 555-0102','ABCDE1234F',
                      'raji+sales@example.org','test @ example . com','AC-709826','ABCD0123456']:
            self.assertNotIn(value,self.d.redact(value))
        self.assertEqual(self.d.redact('Build 3.5.2 passed 620 tests'),'Build 3.5.2 passed 620 tests')

    def test_checksums(self):
        self.assertEqual(self.d.redact('Operations completed 1042 checks'),'Operations completed 1042 checks')
        self.assertTrue(any(h.kind=='IN_PAN' for h in self.d.scan('ABCPD1234F')))
        valid=self.d.scan('4111 1111 1111 1111')
        self.assertTrue(any(h.source=='presidio' for h in valid))
        self.assertFalse(any(h.kind=='CREDIT_CARD' for h in self.d.scan('4111 1111 1111 1112')))
        self.assertTrue(any(h.kind=='IN_AADHAAR' for h in self.d.scan('2345 6789 0124')))

    def test_workplace_fields(self):
        for token in ('1997-12-01','31 / 01 / 2000','engineering/ticket-api',
                      '7dQmp3Jx7k3Bn4V2','122 Garden Street','# client-734','AC-S451O9',
                      'devops/ api-5','Mori Systems','= kTws 5Xja 96XYm3w'):
            self.assertNotIn(token,self.d.redact(token))
        self.assertNotIn('kTws',self.d.redact('= kTws 5Xja 96XYm3w'))
        for token in ('3.14.28','245,301 MB','build passed','59/68'):
            self.assertEqual(self.d.redact(token),token)

    def test_layout_value(self):
        trace=source(word('Access key',10))
        trace['lines'].extend([dict(words=[word('Public',140)]),
            dict(words=[dict(text='opaque',box=[10,29,65,42])])])
        _,report=fuse(self.frame,{'ocr':trace},self.d)
        self.assertEqual(report['text']['ocr'],'Access key\nPublic\n[PRIVATE]')

    def test_unread_field(self):
        frame=Image.new('RGB',(200,100),'white')
        trace=source(word('API key',10))
        _,report=fuse(frame,{'ocr':trace},self.d)
        self.assertEqual(report['regions'],0)
        for x in range(12,72,6): frame.paste((54,54,54),(x,37,x+3,48))
        out,report=fuse(frame,{'ocr':trace},self.d)
        self.assertEqual(report['evidence']['unread_field'],1)
        self.assertEqual(out.getpixel((15,43)),(0,0,0))
        self.assertEqual(out.getpixel((15,20)),(255,255,255))

    @unittest.skipUnless(sys.platform=='win32','Windows OCR worker required')
    def test_worker_two_frames(self):
        from ocr_worker import WindowsOCR,scaled
        worker=WindowsOCR()
        try:
            with Image.open(Path(__file__).resolve().parents[1]/'samples/original.png') as src:
                image=scaled(src.convert('RGB'))
            trace=worker(image)
            self.assertGreater(len(trace['lines']),5)
            blank=worker(Image.new('RGB',(800,600),'white'))
            self.assertEqual(blank['width'],800)
            self.assertEqual(blank['lines'],[])
        finally: worker.close()

    def test_secret(self):
        for raw in ['api_key = "DEMO_ONLY_123456"','PASSWORD: multi word secret','Authorization: Bearer sampletoken']:
            self.assertNotIn(raw.split()[-1],self.d.redact(raw))

    def test_fragmented_text(self):
        self.assertIn(self.d.redact('https : / / files . example . org/ user/ record'), ('[URL]','[PRIVATE]'))
        self.assertEqual(self.d.redact('mZNpWa vYDkBT wxTrXd'), '[SECRET]')
        self.assertNotIn('Pul',self.d.redact('xYwA765ssa4vBgteW3 Pul'))
        self.assertEqual(self.d.redact("zSqH34 4nJd10 V2aE3f"),'[SECRET]')
        self.assertNotIn('exampleSecret',self.d.redact('Bearer exampleSecret1'))
        self.assertNotIn('sales-384',self.d.redact('*sales-384'))
        self.assertEqual(self.d.redact('Job 41 finished in 32 seconds'),'Job 41 finished in 32 seconds')

    def test_qualified_assignments(self):
        for key in ['SERVICE_TOKEN','DEPLOY_BOT_SECRET','client.auth.password','STORAGE-API-KEY','user_private_key']:
            self.assertEqual(self.d.redact(f'{key} = xyØi aZ4q 3)Mu\nReady'),f'{key} = [PRIVATE]\nReady')
        self.assertEqual(self.d.redact('TOKEN_COUNT = 48'),'TOKEN_COUNT = 48')

    def test_fragmented_ocr(self):
        data=source(word("Kb3P5fEL9x0q6R",5),word("Qwe",32),word("Run",115))
        _,report=fuse(self.frame,{'ocr':data},self.d)
        self.assertEqual(report['text']['ocr'],'[PRIVATE] [PRIVATE] Run')

    def test_dense_line(self):
        image=Image.new('RGB',(800,200),'white')
        self.assertEqual(list(dense_unread(image,[])),[])
        for x in range(100,350,4):
            image.paste((32,32,32),(x,60,x+2,73))
        self.assertEqual(len(list(dense_unread(image,[]))),1)
        self.assertEqual(list(dense_unread(image,[(0,3,(96,58,355,76))])),[])

    def test_grouped_credential(self):
        raw='XrQa7 GpqK1 xg5ØT FAsmk aTrXn'
        self.assertEqual(self.d.redact(raw),'[SECRET]')
        self.assertEqual(self.d.redact('Every report needs review'),'Every report needs review')

    def test_wide_field_gap(self):
        data=source(word("Private channel",5))
        data["lines"].append(dict(words=[word("room",160)]))
        _,report=fuse(self.frame,{'ocr':data},self.d)
        self.assertNotIn("room",report["text"]["ocr"])

    def test_ui_caption_protection(self):
        class LabelModel:
            def scan(self,text): return [Hit(0,5,'COMPANY','gliner')]
        trace=source(dict(text='Orbit',box=[5,2,30,6]),dict(text='Desktop',box=[37,2,62,6]))
        trace['lines'].append(dict(words=[dict(text=name,box=[x,9,x+22,13])
                                         for name,x in zip(('File','Edit','View'),(5,32,59))]))
        _,out=fuse(self.frame,{'ocr':trace},LabelModel())
        self.assertIn('Orbit Desktop',out['text']['ocr'])
        _,out=fuse(self.frame,{'ocr':trace},LabelModel(),strict=True)
        self.assertNotIn('Orbit',out['text']['ocr'])
        trace['lines'].pop()
        _,out=fuse(self.frame,{'ocr':trace},LabelModel())
        self.assertNotIn('Orbit',out['text']['ocr'])

    def test_line_of_secret_fragments(self):
        trace=source(word('Token',2))
        trace['lines'].append(dict(words=[word('VZhe',65),word('bdNR',91),word('Ngfy',117)]))
        _,out=fuse(self.frame,{'ocr':trace},self.d)
        self.assertEqual(out['text']['ocr'],'Token\n[PRIVATE]')

    def test_truncated_phone(self):
        trace=source(word('+1',2),word('(202)',31))
        result,r=fuse(self.frame,{'ocr':trace},self.d)
        self.assertNotIn('202',r['text']['ocr'])
        self.assertEqual(result.getpixel((180,35)),(0,0,0))
        self.assertEqual(result.getpixel((350,35)),(255,255,255))

    def test_vision_guard(self):
        class Scored:
            def __init__(self,score=.83,edge=70):
                self.score=score
                self.edge=edge
            def scored(self,image): return [((20,20,self.edge,50),self.score)]
        data=source(word('Pending',10))
        img,report=fuse(self.frame,{'ocr':data},self.d,Scored())
        self.assertEqual(report['text']['ocr'],'Pending')
        self.assertEqual(img.getpixel((22,30)),(255,255,255))
        self.assertEqual(fuse(self.frame,{'ocr':data},self.d,Scored(),strict=True)[1]['regions'],1)
        for stream,vision in [
                ({'ocr':data},Scored(.98)),
                ({'ocr':data},Scored(edge=150)),
                ({'ocr':data,'ax':source(word('Pending',10,'password'))},Scored()),
                ({'ocr':source(word('Unrecognized',10))},Scored())]:
            img,report=fuse(self.frame,{k:dict(v,frame_id='test') for k,v in stream.items()},self.d,vision,'test')
            self.assertEqual(report['text']['ocr'],'[PRIVATE]')
            self.assertEqual(img.getpixel((22,30)),(0,0,0))

    def test_overlaps(self):
        self.assertEqual(replace('abcxyz!', [Hit(0,3,'A'),Hit(2,6,'B')]),'[PRIVATE]!')

    def test_offset(self):
        self.assertEqual(convert([105,55,110,60],self.frame.size,dict(width=200,height=100,origin=[100,50])),(10,10,20,20))

    def test_split_and_role(self):
        data=source(word('Contact',0),word('sam',40),word('@',70),word('example.org',100),word('hidden',140,'password'))
        image,report=fuse(self.frame,{'ocr':data},self.d)
        self.assertEqual(report['text']['ocr'],'Contact [PRIVATE] [PRIVATE]')
        self.assertFalse(image.info)
        for x in [42,72,102,142]: self.assertEqual(image.getpixel((x*2,25)),(0,0,0))
        self.assertEqual(image.getpixel((15,25)),(255,255,255))

    def test_cross_sources(self):
        class Boxes:
            def boxes(self,image): return [(215,25,230,45)]
        streams={'ocr':source(word('misc',10),word('unknown',100)),
                 'ax':source(word('private',10,'secure text field'))}
        img,res=fuse(self.frame,{k:dict(v,frame_id='test') for k,v in streams.items()},self.d,Boxes(),'test')
        self.assertNotIn('misc',res['text']['ocr'])
        self.assertNotIn('unknown',res['text']['ocr'])
        self.assertNotIn('private',res['text']['ax'])
        self.assertEqual(img.getpixel((247,33)),(0,0,0))

    def test_reject(self):
        for data in [source(),source(word('bad',220)),dict(source(word('bad',20)),frame_id='stale')]:
            with self.assertRaises(ValueError): fuse(self.frame,{'ax':data},self.d)

    def test_partial_display_name(self):
        data=source(word('Nadia',0),word('Basu',40,'person'))
        data['lines'].append({'words':[word('Build',80),word('Status',120)]})
        image,report=fuse(self.frame,{'ocr':data},self.d)
        self.assertEqual(report['text']['ocr'],'[PRIVATE] [PRIVATE]\nBuild Status')
        self.assertEqual(image.getpixel((15,25)),(0,0,0))

    @unittest.skipUnless(sys.platform in ('win32','darwin'),'Native desktop OCR required')
    def test_native_frame(self):
        with Image.open(Path(__file__).resolve().parents[1]/'samples/original.png') as image:
            trace=native_ocr(image.convert('RGB'))
            self.assertEqual((trace['width'],trace['height']),image.size)
            self.assertGreater(len(trace['lines']),5)

    def test_empty_password_and_scaled_origin(self):
        ax=dict(source(word('',110,'secure text field')),origin=[100,0],frame_id='f')
        result,_=fuse(self.frame,{'ax':ax},self.d,frame_id='f')
        self.assertEqual(result.getpixel((25,30)),(0,0,0))
        self.assertEqual(result.getpixel((225,30)),(255,255,255))

if __name__=='__main__': unittest.main()


