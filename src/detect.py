"""On-device detectors. Return offsets, never captured values or model explanations."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                  TOKENIZERS_PARALLELISM='false', HF_HOME=str(ROOT/'cache/hf'))

@dataclass(frozen=True, order=True)
class Hit:
    start: int
    end: int
    kind: str
    source: str = 'rule'

# Horizontal whitespace accommodates OCR token boundaries without joining unrelated rows.
RULES = {
    'DATE': r'(?<!\d)(?:(?:19|20)\d\d[ \t]*[-/._][ \t]*\d{1,2}[ \t]*[-/._][ \t]*\d{1,2}|\d{1,2}[ \t]*[-/.][ \t]*\d{1,2}[ \t]*[-/.][ \t]*(?:19|20)\d\d)(?!\d)',
    'OTP': r'(?<!\w)(?:otp|passcode|(?:one[ -]?time|verification|security|login|2fa|authentication)[ -]?(?:code|password|passcode)|pin)\b(?:[ \t]+is)?[ \t]*[:=-]?[ \t]*(?:\r?\n[ \t]*)?\d(?:[ -]?\d){3,9}(?!\d)',
    'PAYMENT': r'(?<![\w.+-])[\w.+-]+@(?:[a-z][a-z0-9-]{1,62})(?![\w.-])',
    'ACCOUNT': r'(?<!\w)(?:bank[ \t]+account|account[ \t]+(?:number|no\.?)|a/c)[ \t]*[:=#-]?[ \t]*(?:\r?\n[ \t]*)?\d(?:[ -]?\d){5,21}(?!\d)',
    'UK_PHONE': r'(?<!\d)0(?:[127]\d{1,3})[ -]\d{3,4}[ -]\d{3,4}(?!\d)',
    'REPO': r'(?<![\w/.-])[a-z][\w.-]{1,49}/[ \t]*[a-z][\w.-]{1,99}(?![\w/])',
    'COMPANY': r'(?-i:\b[A-Z][\w&.-]+(?:[ \t]+[A-Z][\w&.-]+){0,3})[ \t]+(?:corporation|corp|inc|llc|llp|ltd|limited|systems|technologies|group|industries|analytics|works|solutions|studio|labs)\b',
    'ADDRESS': r'\b\d{1,6}[ \t]+(?:[\w.-]+[ \t]+){1,5}(?:road|street|avenue|lane|way|boulevard|drive|rd|st|ave)\b',
    'EMAIL': r"(?<![\w.+-])[\w.+%-]+[ \t]*@[ \t]*[\w-]+(?:[ \t]*\.[ \t]*[\w-]+)+",
    'PHONE': r"(?<!\w)(?:(?:\+?91[ .-]?)?[6-9]\d{4}[ -]?\d{5}|(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}|\+\d(?:[ ().-]*\d){7,14})(?!\d)",
    'URL': r"https?[ \t]*:[ \t]*/[ \t]*/[ \t]*[^\s<>'\"]+(?:[ \t]+[./?#&=_-][^\s<>'\"]*|(?<=[./?#&=_-])[ \t]+[^\s<>'\"]+)*",
    'PHONE_PREFIX': r'(?<!\w)\+1[ \t]*\(\d{3}\)(?=[ \t]*(?:\n|$))',
    'HANDLE': r'(?<![\w.])(?:[@#][a-z][\w.-]{2,}|[@#*][ \t]*[\w][\w.-]*-\d{2,}|@[ \t]*\w[\w.-]{2,})',
    'ID': r'\b(?:AC|EMP|CUST)[,.]?[- ]?(?=[0-9OISBl]*\d)[0-9OISBl]{4,14}\b',
    'IFSC': r'\b[A-Z]{4}0[A-Z0-9]{6}\b',
    'PAN': r'\b[A-Z]{5}\d{4}[A-Z]\b',
    'SECRET': r'\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{10,}|AKIA[A-Z0-9]{16}|eyJ[\w-]+\.[\w-]+\.[\w-]+)\b',
}
SENSITIVE_FIELD = re.compile(
    r'(?im)(?<!\w)(?P<name>(?:[a-z0-9]+[_.-]){1,8}(?:token|secret|password|passwd|api[ _-]?key|access[ _-]?key|private[ _-]?key)|'
    r'pass(?:word|wd)|api[ _-]?(?:key|token)|(?:access[ _-]?|auth[ _-]?)?token|'
    r'secret|client[ _-]?secret|authorization|bearer|(?:refresh|session)[ _-]?token|private[ _-]?key|account(?:[ _-]?(?:number|no|id))?|aadhaar|pan|upi|'
    r'otp|pin|passcode|verification code|security code|upi id|repo(?:sitory)?|project|dob|date of birth|birth date|address|full name|customer name|email|phone|mobile|access[ _-]?key|private channel)'
    r"""["']?[ \t]*[:=][ \t]*(?P<value>[^\r\n]+)""")
LABELS = {'person':'PERSON','company':'COMPANY','street address':'ADDRESS','date of birth':'DATE',
          'username':'HANDLE','private repository':'REPO'}
FIELDS = {'password','securetextfield','secret','email','phone','address','accountnumber','otp',
          'onetimecode','onetimepassword','passcode','pin','verificationcode','securitycode','bankaccount','upi','upiid',
          'creditcard','pan','aadhaar','dob','fullname','token','apikey','person','company','repo','channel',
          'dateofbirth','birthdate','repository','accesskey','passwordfield','axsecuretextfield','privatechannel'}

TOKEN=re.compile(r'(?<![\w.-])[a-zA-Z0-9_+.-]{12,256}(?![\w.-])')
INVISIBLE = frozenset('\u00ad\u200b\u2060\ufeff')
SECRET_LINE = re.compile(
    r'(?im)(?<!\w)(?:[a-z0-9]+[_.-]){0,8}(?:password|passwd|passcode|otp|pin|authorization|bearer|'
    r'(?:api|private|access)[ _-]?key|(?:client[ _-]?)?secret|'
    r'(?:(?:access|api|auth|refresh|session)[ _-]?)?token)'
    r"""["']?[ \t]*[:=][ \t]*(?:\r?\n[ \t]*)?(?P<value>\S[^\r\n]*)""")

def credential_hits(text):
    hits = []
    values = set()
    for match in SECRET_LINE.finditer(text):
        start,end = match.span('value')
        hits.append(Hit(start,end,'PRIVATE','credential'))
        value = re.sub(r'(?i)^bearer[ \t]+', '', match['value']).strip().strip('"\'').strip()
        if len(value) >= 4:
            values.add(value)
    for value in values:
        for match in re.finditer(re.escape(value), text, re.I):
            hits.append(Hit(*match.span(),'PRIVATE','credential_copy'))
    return hits

def scan_visible(scan, text):
    """Keep original hits and map hits across invisible breaks back to input offsets."""
    if not isinstance(text,str): raise TypeError('Expected plain text')
    hits=scan(text)
    if INVISIBLE.isdisjoint(text): return hits
    positions=[i for i,c in enumerate(text) if c not in INVISIBLE]
    clean=''.join(text[i] for i in positions)
    if clean:
        for h in scan(clean):
            hits.append(Hit(positions[h.start],positions[h.end-1]+1,h.kind,h.source))
    return sorted(set(hits))

def plain_hits(detector, text):
    """Plain text preserves line order. OCR must use spatial associations instead."""
    return union(detector.scan(text) + scan_visible(credential_hits, text))

def token_candidates(text):
    # Grouped credentials often contain non-ASCII OCR substitutions. Even spacing
    # and a mixture of cases or digits across most groups distinguish them from prose.
    for m in re.finditer(r'(?<!\w)(?:[\w•·)/+-]{3,10}[ \t]+){2,11}[\w•·)/+-]{3,10}(?!\w)',text):
        parts=m[0].split()
        for start in range(len(parts)-2):
            group=parts[start:]
            width=sorted(map(len,group))[len(group)//2]
            mixed=sum((not p.islower() and not p.isupper() and not p.istitle())
                      or (any(c.isdigit() for c in p) and any(c.isalpha() for c in p)) for p in group)
            if (width>=4 and len(''.join(group))>=18 and mixed>=3 and mixed>=len(group)*.6
                    and sum(abs(len(p)-width)<=1 for p in group)>=len(group)-1):
                yield Hit(m.start(),m.end(),'SECRET','groups')
                break
    # A standalone line of short mixed fragments can be a wrapped credential.
    for m in re.finditer(r'(?m)^[ \t]*([A-Za-z0-9_+=/-]{2,64}(?:[ \t]+[A-Za-z0-9_+=/-]{2,64}){1,5})[ \t]*\r?$',text):
        parts=m[1].split()
        if len(''.join(parts))<16: continue
        if (len(parts)>=3 and min(map(len,parts))>=4 and
                all(not p.islower() and not p.isupper() and not p.istitle() for p in parts)
                and len(set(''.join(parts)))>=12):
            yield Hit(*m.span(1),'SECRET','fragments')
            continue
        if sum(any(c.isdigit() for c in p) and any(c.isalpha() for c in p) for p in parts)>=2 and (
                sum(c.isdigit() for c in m[1])>=4 and not m[1].islower() and not m[1].isupper()):
            yield Hit(*m.span(1),'SECRET','fragments')
    for m in re.finditer(r'(?i)\bbearer[ \t]+([a-z0-9_.~+/=-]{8,})',text):
        yield Hit(*m.span(1),'SECRET','bearer')
    # An OCR engine can break a single assignment into several word boxes.
    for m in re.finditer(r'(?m)^[ \t]*=[ \t]*([a-zA-Z0-9_.+-]+(?:[ \t]+[a-zA-Z0-9_.+-]+){0,4})[ \t]*$',text):
        value=m[1]
        if len(value)>=12 and sum(c.isdigit() for c in value)>=2 and sum(c.isalpha() for c in value)>=5:
            yield Hit(*m.span(1),'SECRET','assignment')
    for m in TOKEN.finditer(text):
        s=m[0]
        digits=sum(c.isdigit() for c in s)
        if digits>=2 and sum(c.isalpha() for c in s)>=5 and (
                (not s.islower() and not s.isupper()) or digits>=4 or '_' in s):
            tail=re.match(r'[ \t]+[A-Za-z0-9_+-]{1,4}[ \t]*(?=\r?$)',text[m.end():m.end()+16],re.M)
            end=m.end()
            if tail and len(s)>=16 and (end+tail.end()==len(text) or text[end+tail.end()] in '\r\n'):
                end+=tail.end()
            yield Hit(m.start(),end,'SECRET','token')

def union(hits):
    combined=[]
    for hit in sorted(set(hits)):
        if combined and hit.start < combined[-1].end:
            prev=combined[-1]
            label=prev.kind if prev.kind==hit.kind else 'PRIVATE'
            combined[-1]=Hit(prev.start,max(hit.end,prev.end),label,'combined')
        else:
            combined.append(hit)
    return combined

def replace(text,hits):
    for h in reversed(union(hits)):
        text=text[:h.start]+'['+h.kind+']'+text[h.end:]
    return text

class CompactDetector:
    """CPU profile using only rules, the vision model and host or native OCR."""
    card=re.compile(r'(?<!\d)\d(?:[ -]?\d){12,18}(?![ -]?\d)')

    def __init__(self):
        self.rules={k:re.compile(p,re.I) for k,p in RULES.items()}
        self.recognizers=[]
        self.model=None

    def scan(self,text):
        return scan_visible(self._detect,text)

    def _detect(self,text):
        hits=self._scan(text)
        for m in self.card.finditer(text):
            digits=[int(c) for c in reversed(m[0]) if c.isdecimal()]
            total=sum(n if i%2==0 else 2*n-(9 if n>4 else 0) for i,n in enumerate(digits))
            if total%10==0: hits.append(Hit(*m.span(),'CREDIT_CARD','luhn'))
        # Mask likely Aadhaar groups even if OCR introduced a wrong digit.
        for m in re.finditer(r'(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)',text):
            hits.append(Hit(*m.span(),'ID','groups12'))
        return sorted(set(hits))

    def _scan(self,text):
        if not isinstance(text,str): raise TypeError('Expected plain text')
        hits=list(token_candidates(text))
        for k,pattern in self.rules.items():
            hits.extend(Hit(*m.span(),k) for m in pattern.finditer(text))
        for m in SENSITIVE_FIELD.finditer(text):
            hits.append(Hit(*m.span('value'),'PRIVATE','field'))
        return hits

    def redact(self,text):
        return replace(text,plain_hits(self,text))

class Detector(CompactDetector):
    def __init__(self, ner=True, model_dir=ROOT/'models/gliner'):
        from presidio_analyzer.predefined_recognizers import (
            InAadhaarRecognizer,InPanRecognizer,InGstinRecognizer,CreditCardRecognizer)
        # PAN's 0.01 heuristic can label ordinary ten-letter words when digits occur later.
        pan=InPanRecognizer(patterns=[p for p in InPanRecognizer.PATTERNS if p.score>=.1])
        self.recognizers=[InAadhaarRecognizer(),pan,InGstinRecognizer(),CreditCardRecognizer()]
        self.rules={k:re.compile(p,re.I) for k,p in RULES.items()}
        self.model=None
        if ner:
            from gliner import GLiNER
            import torch
            torch.set_num_threads(min(3,torch.get_num_threads()))
            self.model=GLiNER.from_pretrained(str(model_dir),local_files_only=True)
            self.model.eval()

    def _detect(self,text):
        hits=self._scan(text)
        for recognizer in self.recognizers:
            for result in recognizer.analyze(text,entities=recognizer.supported_entities):
                hits.append(Hit(result.start,result.end,result.entity_type,'presidio'))
        if self.model and text.strip():
            # Overlap windows so entities at a boundary have context on both sides.
            for offset in range(0,len(text),320):
                chunk=text[offset:offset+400]
                if chunk.strip():
                    for e in self.model.predict_entities(chunk,list(LABELS),threshold=.50):
                        a,b=e['start'],e['end']
                        if not 0<=a<b<=len(chunk): raise ValueError('NER offset outside input')
                        hits.append(Hit(offset+a,offset+b,LABELS[e['label']],'gliner'))
                if offset+400>=len(text): break
        return sorted(set(hits))


