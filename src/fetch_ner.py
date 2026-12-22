"""Explicit network setup for a pinned GLiNER model. Runtime never calls this."""
import hashlib,json,os,shutil
from pathlib import Path
from urllib.request import urlopen
ROOT=Path(__file__).resolve().parents[1]
REV='f227d3cd637bd4e6757ae143935316d062393341'
BACKBONE='a36c739020e01763fe789b4b85e2df55d6180012'
WEIGHT_SHA='d444ff406b27affc07e3165b454c3adc9f25f228c81ede197a7b806f49d12c74'
OUT=ROOT/'models/gliner'

def download(url,name,digest=None):
    dest=OUT/name
    if dest.is_file() and digest and hashlib.sha256(dest.read_bytes()).hexdigest()==digest: return
    staged=dest.with_suffix(dest.suffix+'.part')
    with urlopen(url,timeout=120) as resp,staged.open('wb') as stream:
        shutil.copyfileobj(resp,stream)
    if digest and hashlib.sha256(staged.read_bytes()).hexdigest()!=digest:
        raise ValueError('Unexpected model digest')
    staged.replace(dest)

if __name__=='__main__':
    if os.name=='nt' and ROOT.drive.upper()!='D:': raise SystemExit('Use D: for model storage')
    OUT.mkdir(exist_ok=True,parents=True)
    url='https://huggingface.co/gliner-community/gliner_small-v2.5/resolve/'+REV+'/'
    for name in ['README.md','added_tokens.json','special_tokens_map.json','spm.model','tokenizer.json','tokenizer_config.json','gliner_config.json']:
        download(url+name,name)
    download(url+'model.fp16.safetensors','model.safetensors',WEIGHT_SHA)
    download('https://huggingface.co/microsoft/deberta-v3-small/resolve/'+BACKBONE+'/config.json','backbone.json')
    config=OUT/'gliner_config.json'
    data=json.loads(config.read_bytes())
    data['encoder_config']=json.loads((OUT/'backbone.json').read_bytes())
    data['encoder_config']['vocab_size']=data['vocab_size']
    config.write_text(json.dumps(data,indent=2),encoding='utf8')

