import sys,unittest,json,hashlib,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from score import measure,score,summarize,matches,truth_rect,rate
from redact import fuse,ROOT
import numpy as np
from PIL import Image

def row(target,boxes):
    return dict(measure(target,boxes,10,10),labels=['name']*len(target),ms=10,input_ms=4)
class Metrics(unittest.TestCase):
    def test_boundary(self):
        r=row([(0,0,10,10)],[(0,0,3,10)])
        self.assertEqual(r['matched'],[True])
        self.assertEqual(r['covered'],[False])
        self.assertEqual(r['visible'],70)

    def test_untouched(self):
        r=summarize([row([(0,0,2,2),(3,3,6,6)],[(2,2,4,4)])])
        self.assertEqual(r['untouched_regions'],rate(1,2))
        self.assertEqual(r['screens_with_untouched'],rate(1,1))

    def test_union(self):
        r=row([(0,0,10,10)],[(0,0,6,10),(4,0,10,10)])
        self.assertEqual(r['covered'],[True])
        self.assertEqual(r['visible'],0)
        self.assertEqual(r['extra'],0)

    def test_one_to_one(self):
        rects=[(0,0,5,10),(5,0,10,10)]
        self.assertEqual(len(matches(rects,[(0,0,10,10)])),1)
        self.assertEqual(len(matches(rects,[(0,0,10,10),(0,0,2,10)])),2)

    def test_oversmash(self):
        r=summarize([row([],[(0,0,10,10)]),row([],[]),row([(0,0,2,2)],[(0,0,10,10)])])
        self.assertEqual(r['oversmash_clean'],rate(1,2))
        self.assertEqual(r['oversmash_pixels'],rate(196,296))
        self.assertEqual(r['full_zero_leak'],rate(1,1))
        self.assertEqual(r['iou30_zero_leak'],rate(0,1))

    def test_withheld(self):
        report=summarize([dict(labels=['account'],error='RuntimeError'),row([],[])])
        self.assertEqual(report['positive_withheld'],1)
        self.assertIsNone(report['full_zero_leak']['percent'])
        self.assertEqual(report['oversmash_clean'],rate(0,1))

    def test_reference(self):
        ink=np.eye(5,dtype=bool)
        r=measure([(0,0,5,5)],[(i,i,i+1,i+1) for i in range(5)],5,5,ink)
        self.assertEqual(r['exposed'],0)
        self.assertEqual(r['covered'],[False])
        with self.assertRaises(ValueError): measure([],[],5,5,ink)

    def test_rect(self):
        self.assertEqual(truth_rect([1.5,1,2,3],5,5),(1,1,4,4))
        for box in ([1,1,0,3],[-1,1,3,4],[1,1,6,2]):
            with self.assertRaises(ValueError): truth_rect(box,5,5)

    def test_rendered_geometry(self):
        class Stub:
            def scan(self,text): return []
        trace={'width':10,'height':10,'lines':[{'words':[dict(text='',role='password',box=[1,2,4,5])]}]}
        boxes=[]
        result,_=fuse(Image.new('RGB',(10,10),'white'),{'ax':dict(trace,frame_id='test')},Stub(),frame_id='test',painted=boxes)
        self.assertEqual(boxes,[(0,0,7,8)])
        self.assertEqual(np.all(np.asarray(result)==0,axis=2).sum(),56)

    def test_complete_only(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as d:
            base=Path(d)
            blob=json.dumps(dict(images=[dict(id=1,width=20,height=20)],categories=[],annotations=[])).encode()
            (base/'annotations.json').write_bytes(blob)
            (base/'run.json').write_text(json.dumps(dict(index_sha256=hashlib.sha256(blob).hexdigest(),frames=1)))
            f=base/'masks.jsonl'
            f.write_text('')
            with self.assertRaises(ValueError): score(base,base)
            f.write_text(json.dumps(dict(id=1,boxes=[],ms=4,input_ms=2)))
            self.assertEqual(score(base,base)[1]['oversmash_clean'],rate(0,1))
if __name__=='__main__': unittest.main()
