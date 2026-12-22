"""One serial Windows OCR engine per local capture session."""
import base64,io,json,subprocess,threading
from pathlib import Path
from PIL import Image

def scaled(image):
    factor=min(1.5,4000/max(image.size))
    return image.resize(tuple(round(v*factor) for v in image.size),Image.Resampling.BICUBIC) if factor>1 else image

class WindowsOCR:
    def __init__(self):
        self.process=None
        self.lock=threading.Lock()

    def close(self):
        with self.lock:
            self._stop()

    def _stop(self):
        if self.process:
            p=self.process
            self.process=None
            if p.poll() is None: p.kill()
            p.wait(timeout=10)
            p.stdin.close()
            p.stdout.close()

    def __call__(self,image):
        with self.lock:
            if self.process is None:
                self.process=subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-File',
                    str(Path(__file__).with_name('ocr_stream.ps1')),'-Worker'],stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
            p=self.process
            timer=threading.Timer(45,p.kill)
            timer.start()
            try:
                buf=io.BytesIO()
                image.save(buf,format='PNG',compress_level=1)
                p.stdin.write(base64.b64encode(buf.getbuffer())+b'\n')
                p.stdin.flush()
                trace=json.loads(p.stdout.readline())
                if (trace['width'],trace['height'])!=image.size: raise ValueError('Stale frame')
                return trace
            except BaseException:
                self._stop()
                raise
            finally:
                timer.cancel()
