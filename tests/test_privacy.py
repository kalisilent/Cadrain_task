"""Fictional regression cases. Run with Pillow and NumPy, no model weights."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import redact
from detect import CompactDetector, ROOT
from evaluate import predict
from recall import pixel_id, review_text
from redact import fuse, open_frame


class Privacy(unittest.TestCase):
    def setUp(self):
        self.detector = CompactDetector()
        self.image = Image.new('RGB', (400, 100), 'white')
        self.base = dict(width=400, height=100, frame_id='sample', pixel_id=pixel_id(self.image))

    def trace(self, *rows):
        return dict(self.base, lines=[dict(words=row) for row in rows])

    def test_mirrored_value_from_empty_control(self):
        # The AX node carries no password. Only OCR sees the original and the copy.
        ax = self.trace([dict(role='password', text='', box=[5,5,130,38])])
        ocr = self.trace([dict(text='blue', box=[10,10,51,30]),
                          dict(text='violet', box=[55,10,115,30])],
                         [dict(text='Blue violet', box=[240,10,355,30])],
                         [dict(text='Continue', box=[10,60,85,85])])
        for streams in ({'ax':ax, 'ocr':ocr}, {'ocr':ocr, 'ax':ax}):
            out,report = fuse(self.image, streams, self.detector, frame_id='sample')
            self.assertNotIn('violet', str(report['text']).lower())
            self.assertIn('Continue', report['text']['ocr'])
            self.assertFalse(out.crop((240,10,355,30)).getbbox())
            self.assertTrue(out.crop((10,60,85,85)).getbbox())

    def test_multiline_assignment_and_copy(self):
        for name in ('Password', 'API key', 'service.auth_token', 'pass\u200bword'):
            text = name + ':\r\n  "cerulean"\nMirror: CERULEAN\nFinished'
            shown = []
            decision = review_text(SimpleNamespace(detector=self.detector), text, local_review=shown.append)
            self.assertFalse(decision.upload_allowed)
            self.assertEqual(decision.regions, 2)
            self.assertEqual(shown, [self.detector.redact(text)])
            self.assertNotIn('cerulean', shown[0].lower())
            self.assertTrue(shown[0].endswith('Finished'))
        self.assertEqual(self.detector.redact('Token count:\n1394'), 'Token count:\n1394')
        raw='Authorization:\nBearer cerulean\nCopy CERU\ufeffLEAN'
        self.assertEqual(self.detector.redact(raw), 'Authorization:\n[PRIVATE]\nCopy [PRIVATE]')

    def test_invisible_breaks_keep_original_offsets(self):
        for gap in ('\u200b', '\ufeff', '\u2060', '\u00ad'):
            value = f'aria{gap}@example.org'
            text = f'Info {value} done'
            hit = next(h for h in self.detector.scan(text) if h.kind == 'EMAIL')
            self.assertEqual(text[hit.start:hit.end], value)
            self.assertNotIn('aria', self.detector.redact(text))

    def test_same_id_changed_image_rejected_by_file_command(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as folder:
            p = Path(folder)
            frame = self.image.copy()
            frame.putpixel((1,1), (0,0,0))
            frame.save(p/'frame.png')
            record = self.trace([dict(role='password',text='',box=[5,5,130,38])])
            (p/'field.json').write_text(json.dumps(record))
            args = ['redact', str(p/'frame.png'), '--ax-only', '--ax', str(p/'field.json'),
                    '--frame-id', 'sample', '--model', 'off', '--compact', '--out', str(p/'draft')]
            with patch.object(sys,'argv',args), self.assertRaisesRegex(ValueError,'pixels differ'):
                redact.main()
            self.assertFalse((p/'draft').exists())
            del record['pixel_id']
            (p/'field.json').write_text(json.dumps(record))
            with patch.object(sys,'argv',args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                redact.main()
            self.assertFalse((p/'draft').exists())

    def test_transparent_png_evaluated_as_displayed(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as folder:
            path=Path(folder)/'hidden.png'
            Image.new('RGBA', (40,20), (255,0,0,0)).save(path)
            seen=[]
            def read(image):
                seen.append(image.getpixel((10,10)))
                return dict(width=image.width,height=image.height,
                            lines=[dict(words=[dict(text='Public',box=[1,1,10,10])])])
            predict(dict(width=40,height=20,file_name=path.name), path.parent,
                    self.detector, None, None, reader=read)
            self.assertEqual(seen, [(255,255,255)])

    def test_readme_form(self):
        base=ROOT/'samples/traces'
        image=open_frame(ROOT/'docs/images/form.png')
        streams={'ocr':json.loads((base/'form-ocr.json').read_bytes())}
        for name in ('ocr','combined'):
            if name=='combined':
                streams['ax']=json.loads((base/'form-ax.json').read_bytes())
            out,report=fuse(image,streams,self.detector,frame_id='form-demo-1')
            expected=open_frame(ROOT/f'docs/images/{name}.png')
            self.assertEqual(pixel_id(out),pixel_id(expected))
            self.assertFalse(report['upload_allowed'])
            for text in report['text'].values():
                self.assertEqual('mulberry' in text.lower(),name=='ocr')
                self.assertNotIn('sam@example.org',text)
                self.assertIn('Compact',text)

    def test_public_trace_demo(self):
        base=ROOT/'samples/traces'
        image=open_frame(base/'sample.png')
        for name in ('masked-field.json','ocr.json'):
            self.assertEqual(json.loads((base/name).read_bytes())['pixel_id'], pixel_id(image))
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as folder:
            out=Path(folder)/'result'
            args=['redact',str(base/'sample.png'),'--ocr',str(base/'ocr.json'),'--ax',
                  str(base/'masked-field.json'),'--frame-id','demo-1','--include-text',
                  '--compact','--model','off','--out',str(out)]
            with patch.object(sys,'argv',args), redirect_stdout(io.StringIO()):
                redact.main()
            report=json.loads((out/'redacted.json').read_bytes())
            self.assertFalse(report['upload_allowed'])
            self.assertNotIn('428613',str(report))
            self.assertIsNone(open_frame(out/'redacted.png').crop((60,152,144,189)).getbbox())


if __name__=='__main__':
    unittest.main()
