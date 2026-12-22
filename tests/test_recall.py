"""Synthetic boundary tests, runnable with the compact environment."""
import io,json,sys,unittest,tempfile
from contextlib import redirect_stderr,redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from detect import CompactDetector,ROOT
from recall import pixel_id,review_capture,review_text
from redact import fuse,convert
import redact,run_local


class Boundary(unittest.TestCase):
    def setUp(self):
        self.image=Image.new('RGB',(300,100),'white')
        self.engine=SimpleNamespace(vision=SimpleNamespace(boxes=lambda _:[]),
                                    detector=CompactDetector(),worker=None)
        self.trace=dict(width=300,height=100,frame_id='a',pixel_id=pixel_id(self.image),
                        lines=[dict(words=[dict(text='Example',box=[10,20,120,60])])])
        self.secure=dict(self.trace,lines=[dict(words=[dict(text='',role='password',box=[10,20,120,60])])])
        self.calls=[]

    def run_case(self,ax,ocr):
        decision=review_capture(self.engine,self.image,'a',ax=ax,ocr=ocr,
                                local_review=lambda *items:self.calls.append(items))
        self.assertFalse(decision.upload_allowed)
        self.assertNotIn('Example',repr(decision))
        return decision.status

    def test_independent_status(self):
        self.assertEqual(self.run_case(self.secure,self.trace),'review_required')
        image,text=self.calls.pop()
        self.assertIsNone(image.crop((10,20,120,60)).getbbox())
        self.assertNotIn('Example',str(text))
        self.assertTrue(self.image.getpixel((12,21))[0])

    def test_ignored_frame(self):
        self.assertEqual(self.run_case(None,self.trace),'withheld')
        self.assertEqual(self.run_case(self.secure,dict(self.trace,lines=[])),'invalid_frame')
        self.assertEqual(self.calls,[])

    def test_crop_frame_origin(self):
        for key,value in [('frame_id','b'),('frame_id',None),('pixel_id','old'),('height',240),
                          ('origin',[50,50]),('origin',[False,0]),('origin',[0,float('inf')])]:
            self.assertEqual(self.run_case(dict(self.secure,**{key:value}),self.trace),'invalid_frame')
        self.image.putpixel((299,99),(3,4,5))
        self.assertEqual(self.run_case(self.secure,self.trace),'invalid_frame')
        self.assertFalse(self.calls)

    def test_fractional_order(self):
        for box in ([1.9,2,1.1,3],[1,1.5,4,1.5],[True,1,4,5]):
            with self.assertRaises(ValueError): convert(box,self.image.size,self.trace)

    def test_low_level_ax_requires_id(self):
        for identity in [None,False,'',' ']:
            with self.assertRaises(ValueError):
                fuse(self.image,{'ax':dict(self.secure,frame_id=identity)},self.engine.detector,frame_id=identity)

    def test_copies(self):
        ax=dict(self.secure,lines=[dict(words=[dict(text='blue violet',role='password',box=[3,3,50,15])]),
                                   dict(words=[dict(text='blue violet',box=[191,10,250,22])])])
        ocr=dict(self.trace,lines=[dict(words=[dict(text='Blue',box=[10,50,45,64]),
                                                dict(text='Violet',box=[50,50,89,64])])])
        self.assertEqual(self.run_case(ax,ocr),'review_required')
        image,text=self.calls.pop()
        self.assertNotIn('violet',str(text).lower())
        for rect in [(3,3,50,15),(191,10,250,22),(50,50,89,64)]: self.assertFalse(image.crop(rect).getbbox())

    def test_exceptions(self):
        def broken(*args): raise RuntimeError('Example')
        self.engine.worker=broken
        self.assertEqual(self.run_case(self.secure,None),'processing_failed')
        self.engine.vision=None
        self.assertEqual(self.run_case(self.secure,self.trace),'model_failed')
        self.assertFalse(self.calls)

    def test_text_and_false_positives(self):
        detector=self.engine.detector
        for field,value in [('OTP is','432 100'),('UPI','pay.team@okbank'),('Security code','1359'),
                            ('Bank account','001234000567'),('Customer','4111 1111 1111 1111'),
                            ('Call','020 7946 0167')]:
            decision=review_text(self.engine,field+' '+value,local_review=self.calls.append)
            self.assertFalse(decision.upload_allowed)
            self.assertNotIn(value,self.calls.pop())
        for value in ['Release 1.2.3','Test run 123456','Build #12345','PIN settings','Status pending']:
            self.assertEqual(detector.redact(value),value)

    def test_wrapper_no_change(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as d:
            path=Path(d)/'frame.png'
            out=Path(d)/'result.png'
            self.image.save(path)
            for count in [0,2]:
                with patch('run_local.Engine') as engine,patch.object(sys,'argv',['run',str(path),'--out',str(out)]),redirect_stderr(io.StringIO()):
                    engine.return_value.run.return_value=(self.image,count,.2)
                    self.assertEqual(run_local.main(),3)
                    self.assertFalse(out.exists())
                    engine.return_value.close.assert_called_once()

    def test_cli_sidecars(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as d:
            path=Path(d)/'input.png'
            self.image.save(path)
            for i,trace in enumerate([self.trace,self.secure,self.secure]):
                out=Path(d)/str(i)
                source=Path(d)/'ax.json'
                source.write_text(json.dumps(trace))
                args=['run',str(path),'--ax-only','--ax',str(source),'--out',str(out),
                      '--frame-id','a','--model','off','--compact']
                if i==2: args.append('--include-text')
                with patch.object(sys,'argv',args),redirect_stderr(io.StringIO()),redirect_stdout(io.StringIO()):
                    if not i:
                        with self.assertRaises(SystemExit): redact.main()
                        self.assertFalse(out.exists())
                    else:
                        redact.main()
                        report=json.loads((out/'redacted.json').read_bytes())
                        self.assertFalse(report['upload_allowed'])
                        self.assertEqual('text' in report,i==2)

if __name__=='__main__': unittest.main()
