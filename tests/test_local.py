import io,os,sys,tempfile,unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from run_local import ROOT,destination,export,open_frame,process_frame

class Local(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as d:
            img=Image.new('RGB',(13,11),'red')
            img.info['private']='example'
            p=export(img,Path(d)/'new file.png')
            with Image.open(p) as check:
                self.assertEqual(check.tobytes(),img.tobytes())
                self.assertEqual(check.info,{})
            with self.assertRaises(FileExistsError): export(img,p)
            self.assertEqual(len(list(Path(d).iterdir())),1)

    def test_outputs(self):
        self.assertNotEqual(destination(),destination())
        self.assertEqual(destination().parent,ROOT/'outputs')
        with self.assertRaises(ValueError): destination(ROOT/'tmp/not.png.jpg')
        if os.name=='nt':
            with self.assertRaises(ValueError): destination('C:/invalid.png')

    def test_hidden_pixels(self):
        buf=io.BytesIO()
        Image.new('RGBA',(16,16),(127,5,90,0)).save(buf,format='PNG')
        frame=open_frame(buf)
        self.assertEqual(frame.getpixel((0,0)),(255,255,255))

    def test_no_text(self):
        def empty(frame): return dict(width=frame.width,height=frame.height,lines=[])
        class Stub:
            def scan(self,text): return []
        with self.assertRaisesRegex(ValueError,'No OCR'):
            process_frame(Image.new('RGB',(16,16)),Stub(),None,reader=empty)
if __name__=='__main__':unittest.main()
