"""An in-memory integration boundary. The only return value is a content-free decision."""
from dataclasses import dataclass
from hashlib import sha256
from redact import fuse, native_ocr, scaled, validate_frame, flatten


@dataclass(frozen=True)
class Decision:
    status: str
    regions: int = 0

    @property
    def upload_allowed(self):
        # Even a nonempty set of masks may miss private data.
        return False


def pixel_id(image):
    """Compute at capture time, on the original RGB crop, before OCR scaling."""
    if image.mode != 'RGB':
        raise ValueError('Expected a composited RGB frame')
    digest = sha256(f'RGB {image.width} {image.height}\n'.encode('ascii'))
    digest.update(image.tobytes())
    return digest.hexdigest()


def check_trace(trace, image, digest):
    if trace.get('pixel_id') != digest:
        raise ValueError('Trace and pixels differ')
    w,h = trace['width'],trace['height']
    # Allow rounding to a whole pixel for a uniformly scaled crop.
    if abs(w*image.height - h*image.width) > max(image.size):
        raise ValueError('Different crop proportions')
    _,regions,_ = flatten(trace,image.size)
    if not regions: raise ValueError('Empty trace')
    ox,oy = trace.get('origin',[0,0])
    for line in trace['lines']:
        for word in line['words']:
            x,y,r,b = word['box']
            if x<ox or y<oy or r>ox+w or b>oy+h:
                raise ValueError('Host must clip nodes to the captured area')


def review_capture(engine,image,frame_id,*,ax=None,ocr=None,local_review=None,strict=False):
    """One serial call per frame. Never persist originals, drafts or raw error messages.

    local_review(image, text_by_stream) is a trusted on-device UI callback.
    No callback means dry run. Supplied traces require capture-time pixel and frame IDs.
    """
    try:
        if not isinstance(frame_id,str) or not frame_id.strip(): return Decision('invalid_frame')
        frame=image.copy()
        digest=pixel_id(frame)
        streams={k:v for k,v in [('ax',ax),('ocr',ocr)] if v is not None}
        validate_frame(streams,frame_id)
        for trace in streams.values(): check_trace(trace,frame,digest)
    except Exception:
        return Decision('invalid_frame')
    try:
        if ocr is None:
            source=scaled(frame)
            reader=engine.worker or native_ocr
            native=reader(source)
            if (native['width'],native['height'])!=source.size: return Decision('ocr_failed')
            streams['ocr']=dict(native,frame_id=frame_id)
        if not any(w['text'].strip() for line in streams['ocr']['lines'] for w in line['words']):
            return Decision('ocr_failed')
        if engine.vision is None: return Decision('model_failed')
        draft,report=fuse(frame,streams,engine.detector,engine.vision,frame_id,strict=strict)
    except Exception:
        return Decision('processing_failed')
    if not report['regions'] or draft.tobytes()==frame.tobytes():
        return Decision('withheld')
    if local_review is not None:
        try: local_review(draft,report['text'])
        except Exception: return Decision('review_failed')
    return Decision('review_required', report['regions'])


def review_text(engine,text,*,local_review=None):
    try:
        hits=engine.detector.scan(text)
        from detect import replace
        draft=replace(text,hits)
    except Exception:
        return Decision('processing_failed')
    if draft==text: return Decision('withheld')
    if local_review is not None:
        try: local_review(draft)
        except Exception: return Decision('review_failed')
    return Decision('review_required',len(hits))
