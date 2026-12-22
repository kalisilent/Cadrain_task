"""Local review of one image at a time. Tk owns all UI objects on the main thread."""
import math,queue,threading,tkinter as tk
from tkinter import filedialog,messagebox,ttk
from PIL import Image,ImageTk
from redact import ROOT,open_frame

NAVY='#14263b'
GREEN='#086758'
MUTED='#465e73'
PAPER='#f4f7fa'
WHITE='#ffffff'
SAMPLES={
    'Mail · handover':ROOT/'samples/original.png',
    'Chat · support':ROOT/'samples/desktop-26-12/0004-chat-full.png',
    'Code · repaired key':ROOT/'data/holdout66/configuration-21.png',
    'Table · missed channel':ROOT/'data/screens-3000-500-500/test/test-00010.png'
}

def compose(base,edits):
    image=base.copy()
    for box in edits: image.paste((0,0,0),box)
    return image

def label(parent,text,size=10,color=NAVY,bold=False,**kw):
    return tk.Label(parent,text=text,font=('Segoe UI',size,'bold' if bold else 'normal'),
                    fg=color,bg=parent['bg'],anchor='w',justify='left',**kw)

def button(parent,text,cmd,bg='#e6edf3',fg=NAVY):
    return tk.Button(parent,text=text,command=cmd,relief='flat',bd=0,highlightthickness=0,
                     bg=bg,fg=fg,font=('Segoe UI',10,'bold'),padx=12,pady=7,cursor='hand2',
                     disabledforeground='#8597a6',activebackground='#b9e9dd',activeforeground=NAVY)

class Review:
    def __init__(self,root,engine_factory,export,strict=False):
        self.root=root
        self.export=export
        self.strict=strict
        self.jobs=queue.Queue()
        self.events=queue.Queue()
        self.original=self.base=self.drag=None
        self.edits=[]
        self.dirty=self.reveal=False
        self.zoom=0
        self.busy=True
        root.title('Cadrian Recall   /   Local redaction review')
        root.geometry(f'{min(1190,root.winfo_screenwidth()-40)}x{min(740,root.winfo_screenheight()-98)}')
        root.minsize(880,560)
        root.configure(bg=PAPER)
        top=tk.Frame(root,bg=NAVY,padx=21,pady=11)
        top.pack(fill='x')
        label(top,'Recall',16,WHITE,True).pack(side='left')
        label(top,'   /   Screenshot review',12,'#bcd2e3').pack(side='left')
        label(top,'●   LOCAL CPU   '+('·   STRICT' if strict else ''),9,'#82e1c8',True).pack(side='right')

        foot=tk.Frame(root,bg=PAPER,padx=18,pady=7)
        foot.pack(side='bottom',fill='x')
        self.status=label(foot,'Starting local models. The first run can take a minute.',10,MUTED)
        self.status.pack(side='left')
        self.clear_btn=button(foot,'Clear image',self.clear)
        self.clear_btn.pack(side='right')

        side=tk.Frame(root,width=286,bg=WHITE)
        side.pack(side='right',fill='y')
        side.pack_propagate(False)
        panel=tk.Frame(side,bg=WHITE,padx=18,pady=14)
        panel.pack(fill='both',expand=True)
        label(panel,'01   SOURCE',9,GREEN,True).pack(fill='x')
        self.open_btn=button(panel,'Open PNG…',self.pick)
        self.open_btn.pack(fill='x',pady=7)
        self.sample=ttk.Combobox(panel,values=list(SAMPLES),state='readonly',font=('Segoe UI',10))
        self.sample.current(0)
        self.sample.pack(fill='x',ipady=3)
        self.sample.bind('<<ComboboxSelected>>',lambda _:self.load(SAMPLES[self.sample.get()],self.sample.get()))
        label(panel,'Fictional examples',9,MUTED).pack(fill='x',pady=(2,10))
        label(panel,'02   REVIEW',9,GREEN,True).pack(fill='x')
        self.stats=label(panel,'Waiting for image',10,NAVY,True)
        self.stats.pack(fill='x',pady=5)
        self.peek=button(panel,'Hold to see original',None)
        self.peek.pack(fill='x')
        self.peek.bind('<ButtonPress-1>',lambda _:self.preview(True))
        self.peek.bind('<ButtonRelease-1>',lambda _:self.preview(False))
        self.peek.bind('<Leave>',lambda _:self.preview(False))
        root.bind('<FocusOut>',lambda _:self.preview(False))
        root.bind('<Escape>',lambda _:self.cancel())
        label(panel,'Drag over missed text to add a black mask. Automatic masks stay in place.',
              10,MUTED,wraplength=243).pack(fill='x',pady=7)
        self.undo_btn=button(panel,'Undo last mask',self.undo)
        self.undo_btn.pack(fill='x')
        root.bind('<Control-z>',lambda _:self.undo())
        self.save_btn=button(panel,'Save reviewed PNG',self.save,GREEN,WHITE)
        self.save_btn.pack(side='bottom',fill='x')
        label(panel,'Check for visible private text before sharing.',10,'#874311',True,
              wraplength=245).pack(side='bottom',fill='x',pady=9)

        work=tk.Frame(root,bg=PAPER,padx=16)
        work.pack(fill='both',expand=True)
        bar=tk.Frame(work,bg=PAPER,pady=10)
        bar.pack(fill='x')
        self.title=label(bar,'Loading…',11,NAVY,True)
        self.title.pack(side='left')
        for text,z in [('200%',2),('100%',1),('Fit',0)]:
            button(bar,text,lambda v=z:self.magnify(v)).pack(side='right',padx=2)
        stage=tk.Frame(work,bg='#dce5eb')
        stage.pack(fill='both',expand=True)
        stage.columnconfigure(0,weight=1)
        stage.rowconfigure(0,weight=1)
        self.canvas=c=tk.Canvas(stage,bg=stage['bg'],highlightthickness=0,cursor='crosshair')
        c.grid(row=0,column=0,sticky='nsew')
        sy=ttk.Scrollbar(stage,orient='vertical',command=c.yview)
        sx=ttk.Scrollbar(stage,orient='horizontal',command=c.xview)
        sy.grid(row=0,column=1,sticky='ns')
        sx.grid(row=1,column=0,sticky='ew')
        c.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
        c.bind('<Configure>',lambda _:self.draw())
        c.bind('<ButtonPress-1>',self.start_mask)
        c.bind('<B1-Motion>',self.move_mask)
        c.bind('<ButtonRelease-1>',self.finish_mask)
        c.bind('<MouseWheel>',lambda e:c.yview_scroll(-1 if e.delta>0 else 1,'units'))
        c.bind('<Shift-MouseWheel>',lambda e:c.xview_scroll(-1 if e.delta>0 else 1,'units'))
        self.enable()
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.thread=threading.Thread(target=self.worker,args=(engine_factory,),daemon=True)
        self.thread.start()
        self.poll_id=root.after(60,self.poll)

    def worker(self,factory):
        try: engine=factory()
        except Exception:
            self.events.put(('failed',None))
            return
        try:
            self.events.put(('ready',None))
            while True:
                path=self.jobs.get()
                if path is None: break
                try:
                    frame=open_frame(path)
                    self.events.put(('done',(frame,*engine.run(frame,self.strict))))
                except Exception:
                    self.events.put(('error',None))
                finally:
                    path=frame=None
        finally: engine.close()

    def poll(self):
        self.poll_id=self.root.after(70,self.poll)
        try: kind,data=self.events.get_nowait()
        except queue.Empty: return
        if kind=='failed':
            self.title.config(text='Startup failed')
            self.status.config(text='Check the model files and redaction environment in README.md.')
            return
        self.busy=False
        if kind=='ready':
            self.load(SAMPLES[self.sample.get()],self.sample.get())
            return
        if kind=='done':
            self.original,self.base,count,seconds=data
            self.auto_count=count
            self.stats.config(text=f'{count} auto regions   ·   {seconds:.2f} s' if count else 'No automatic masks',
                              fg=NAVY if count else '#a1371b')
            self.status.config(text='Review the masks at 100% before saving.' if count else 'No masks detected. Inspect the entire image.')
        else:
            self.title.config(text='No result')
            self.status.config(text='Could not process this file. Use an upright PNG with readable text.')
        self.enable()
        self.draw()

    def enable(self):
        on=self.base is not None and not self.busy
        self.open_btn.config(state='disabled' if self.busy else 'normal')
        self.sample.config(state='disabled' if self.busy else 'readonly')
        for b in (self.peek,self.clear_btn,self.save_btn): b.config(state='normal' if on else 'disabled')
        self.undo_btn.config(state='normal' if self.edits else 'disabled',text=f'Undo last mask  ({len(self.edits)})')

    def confirm(self):
        self.preview(False)
        return not self.dirty or messagebox.askyesno('Unsaved masks','Discard your unsaved manual changes?',parent=self.root)

    def clear(self,ask=True):
        if self.busy or (ask and not self.confirm()): return
        self.original=self.base=self.drag=None
        self.edits=[]
        self.dirty=self.reveal=False
        self.sample.set('')
        self.title.config(text='No image')
        self.status.config(text='Open a PNG or select a fictional example.')
        self.stats.config(text='Waiting for image',fg=NAVY)
        self.enable()
        self.draw()

    def pick(self):
        path=filedialog.askopenfilename(parent=self.root,initialdir=ROOT/'samples',filetypes=[('PNG screenshot','*.png')])
        if path: self.load(path,'Local screenshot')

    def load(self,path,title):
        if self.busy: return
        if not self.confirm():
            self.sample.set('')
            return
        self.clear(False)
        self.busy=True
        self.zoom=0
        self.name=title
        if title in SAMPLES: self.sample.set(title)
        self.title.config(text=title)
        self.status.config(text='Reading text and masking locally…')
        self.enable()
        self.jobs.put(path)

    def draw(self):
        c=self.canvas
        c.delete('all')
        self.drag=self.photo=None
        if self.base is None: return
        self.title.config(text='ORIGINAL VISIBLE' if self.reveal else self.name,fg='#af3219' if self.reveal else NAVY)
        image=self.original if self.reveal else compose(self.base,self.edits)
        cw,ch=c.winfo_width(),c.winfo_height()
        zoom=self.zoom or min(cw/image.width,ch/image.height,1)
        w,h=max(1,round(image.width*zoom)),max(1,round(image.height*zoom))
        self.x0,self.y0=max(0,(cw-w)//2),max(0,(ch-h)//2)
        self.sx,self.sy=w/image.width,h/image.height
        if image.size!=(w,h): image=image.resize((w,h),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(image,master=self.root)
        c.create_image(self.x0,self.y0,anchor='nw',image=self.photo)
        c.config(scrollregion=(0,0,max(w,cw),max(h,ch)))

    def preview(self,on):
        if self.base is not None and self.reveal!=on:
            self.reveal=on
            self.draw()

    def magnify(self,z):
        self.zoom=z
        self.draw()
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)

    def point(self,e):
        return self.canvas.canvasx(e.x),self.canvas.canvasy(e.y)

    def start_mask(self,e):
        if self.base is None or self.reveal: return
        self.drag=self.point(e)

    def move_mask(self,e):
        if not self.drag: return
        self.canvas.delete('drag')
        self.canvas.create_rectangle(*self.drag,*self.point(e),outline='#00ae92',width=2,tags='drag')

    def finish_mask(self,e):
        if not self.drag: return
        x,y=self.drag
        r,b=self.point(e)
        x,r=sorted(((x-self.x0)/self.sx,(r-self.x0)/self.sx))
        y,b=sorted(((y-self.y0)/self.sy,(b-self.y0)/self.sy))
        box=(max(0,math.floor(x)),max(0,math.floor(y)),min(self.base.width,math.ceil(r)),min(self.base.height,math.ceil(b)))
        if box[2]-box[0]>=2 and box[3]-box[1]>=2:
            self.edits.append(box)
            self.dirty=True
            self.status.config(text='Manual mask added. Save a new PNG to keep changes.')
        self.draw()
        self.enable()

    def cancel(self):
        self.preview(False)
        self.drag=None
        self.canvas.delete('drag')

    def undo(self):
        if self.edits:
            self.edits.pop()
            self.dirty=True
            self.enable()
            self.draw()

    def save(self):
        if self.base is None or self.busy or self.reveal: return
        draft=compose(self.base,self.edits)
        if draft.tobytes()==self.original.tobytes():
            self.status.config(text='Unchanged image withheld. Add a mask before saving.')
            return
        try: path=self.export(draft)
        except (ValueError,OSError):
            messagebox.showerror('Export failed','Check free space and write access in outputs.',parent=self.root)
            return
        self.dirty=False
        self.status.config(text=f'Saved   outputs / {path.name}')
        messagebox.showinfo('Saved locally',f'Review before sharing.\n\n{path}',parent=self.root)

    def close(self):
        if not self.confirm(): return
        self.root.after_cancel(self.poll_id)
        self.jobs.put(None)
        self.root.destroy()

def launch(factory,export,strict):
    root=tk.Tk()
    app=Review(root,factory,export,strict)
    root.mainloop()
    app.thread.join(timeout=3)

