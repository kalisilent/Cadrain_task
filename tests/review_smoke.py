"""Exercise real Tk widgets offscreen with the installed local models. Fictional data only."""
import sys,time,tkinter as tk,tempfile,hashlib
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageChops
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from run_local import Engine,export,ROOT
from review_ui import Review,SAMPLES

def main():
    root=tk.Tk()
    root.withdraw()
    errors=[]
    root.report_callback_exception=lambda *error:errors.append(error)
    def wait():
        deadline=time.monotonic()+180
        while app.busy:
            root.update()
            if errors: raise errors[0][1]
            if app.title['text']=='Startup failed' or time.monotonic()>deadline: raise RuntimeError(app.title['text'])
            time.sleep(.025)
        root.update()
        assert app.base is not None,app.status['text']
        print(app.name,app.stats['text'],flush=True)
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp') as d:
        save=Path(d)/'out.png'
        app=Review(root,lambda:Engine(compact='--compact' in sys.argv),lambda im:export(im,save))
        root.geometry('1120x630+6000+5000')
        root.deiconify()
        try:
            wait()
            assert app.base.size==(1280,800)
            assert app.save_btn.winfo_ismapped()
            assert app.undo_btn.winfo_y()+app.undo_btn.winfo_height()<app.save_btn.winfo_y()
            assert not app.reveal
            app.peek.event_generate('<ButtonPress-1>',x=5,y=5)
            root.update()
            assert app.reveal
            app.save()
            assert not save.exists()
            app.peek.event_generate('<ButtonRelease-1>',x=5,y=5)
            root.update()
            assert not app.reveal
            for item in list(SAMPLES)[1:]:
                app.sample.set(item)
                app.sample.event_generate('<<ComboboxSelected>>')
                wait()
            original=SAMPLES[app.name]
            digest=hashlib.sha256(original.read_bytes()).digest()
            target=(588,240,656,259)
            assert app.base.crop(target).getbbox()
            masked=app.base
            app.base=app.original
            app.save()
            assert not save.exists()
            app.base=masked
            def mask():
                c=app.canvas
                c.xview_moveto(.22)
                c.yview_moveto(.14)
                root.update()
                def event(kind,x,y):
                    c.event_generate(kind,x=round(app.x0+x*app.sx-c.canvasx(0)),
                                    y=round(app.y0+y*app.sy-c.canvasy(0)))
                    root.update()
                event('<ButtonPress-1>',660,265)
                event('<B1-Motion>',585,235)
                event('<ButtonRelease-1>',585,235)
                assert len(app.edits)==1,app.edits
            app.magnify(2)
            mask()
            app.undo_btn.invoke()
            assert not app.edits and app.base.crop(target).getbbox()
            app.magnify(1)
            mask()
            with patch('review_ui.messagebox.showinfo'):
                app.save_btn.invoke()
            with Image.open(save) as out:
                assert out.crop(target).getbbox() is None
                assert out.size==app.original.size and out.mode=='RGB' and not out.info
                assert ImageChops.difference(out,app.base).getbbox()==(585,235,660,265)
            assert hashlib.sha256(original.read_bytes()).digest()==digest
            app.clear_btn.invoke()
            assert app.base is None and app.original is None and app.photo is None and not app.edits
            assert not errors,errors
        finally:
            app.dirty=False
            app.close()
            app.thread.join(timeout=10)
        assert not app.thread.is_alive()
        print('Review smoke passed')
if __name__=='__main__':main()
