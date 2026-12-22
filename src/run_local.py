"""Local image-only entry point. No HTTP server, clipboard or text sidecar."""
import argparse,io,os,sys,time,uuid
from pathlib import Path
from redact import ROOT,Detector,load_vision,open_frame,process_frame
from detect import CompactDetector

def destination(path=None):
    if path is None:
        name=time.strftime('redacted-%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]+'.png'
        path=ROOT/'outputs'/name
    path=Path(path).absolute()
    if os.name=='nt' and (path.drive.upper()!='D:' or path.resolve().drive.upper()!='D:' or ':' in str(path)[2:]):
        raise ValueError('Choose a local PNG location on D:')
    if path.suffix.lower()!='.png': raise ValueError('Output must end in .png')
    if path.exists() or path.is_symlink(): raise FileExistsError('Choose a new output filename')
    return path

def export(image,path=None):
    from PIL import Image
    path=destination(path)
    clean=Image.new('RGB',image.size)
    clean.paste(image)
    buf=io.BytesIO()
    clean.save(buf,format='PNG')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:
        f.write(buf.getbuffer())
    return path

class Engine:
    def __init__(self,compact=False):
        self.vision=load_vision('nano3')
        self.detector=CompactDetector() if compact else Detector()
        self.worker=None
        if sys.platform=='win32':
            from ocr_worker import WindowsOCR
            self.worker=WindowsOCR()

    def run(self,image,strict=False):
        start=time.perf_counter()
        opts=dict(reader=self.worker) if self.worker else {}
        result,report=process_frame(image,self.detector,self.vision,strict,**opts)
        return result,report['regions'],time.perf_counter()-start

    def close(self):
        if self.worker: self.worker.close()

def main():
    parser=argparse.ArgumentParser(description='Redact a single upright PNG on this device.')
    parser.add_argument('screenshot',type=Path,nargs='?')
    parser.add_argument('--demo',action='store_true')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--strict',action='store_true')
    parser.add_argument('--compact',action='store_true',help='Skip GLiNER and Presidio. Reduced text coverage.')
    args=parser.parse_args()
    if args.compact: print('Compact CPU profile. Contextual names may be missed.',file=sys.stderr)
    if args.demo:
        if args.screenshot or args.out: parser.error('Use --demo alone or with --strict')
        from review_ui import launch
        launch(lambda:Engine(args.compact),export,args.strict)
        return
    if not args.screenshot: parser.error('Provide a PNG or use --demo')
    try:
        target=destination(args.out)
        image=open_frame(args.screenshot)
    except (OSError,ValueError) as exc:
        parser.error('Output already exists. Choose a new filename.' if isinstance(exc,FileExistsError)
                     else 'Check the input PNG and output location. Windows output must be on D:.')
    print('Loading local models on CPU...',file=sys.stderr,flush=True)
    engine=None
    try:
        engine=Engine(args.compact)
        result,count,elapsed=engine.run(image,args.strict)
        if not count or image.tobytes()==result.tobytes():
            print('WITHHELD. No visible changes. Use the review window to add masks.',file=sys.stderr)
            return 3
        saved=export(result,target)
    except Exception as exc:
        print(f'Export unconfirmed ({type(exc).__name__}). Check model files, OCR support and visible text.',file=sys.stderr)
        return 1
    finally:
        if engine: engine.close()
    print(f'{count} mask regions in {elapsed:.2f} s after setup. Local draft only. Manual review required.',file=sys.stderr)
    print(saved)
    return 0

if __name__=='__main__': raise SystemExit(main())
