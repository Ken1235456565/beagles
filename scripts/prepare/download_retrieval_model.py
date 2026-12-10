"""Download only the pinned embedding assets declared in a committed manifest."""
import argparse
import hashlib
import json
from pathlib import Path
from huggingface_hub import hf_hub_download

p=argparse.ArgumentParser()
p.add_argument('--manifest',default='config/retrieval/embedding_model.json')
p.add_argument('--out',type=Path,default=Path('models/bge-small-en-v1.5'))
a=p.parse_args();m=json.loads(Path(a.manifest).read_text());a.out.mkdir(parents=True,exist_ok=True)
for r in m['files']:
    f=Path(hf_hub_download(m['repo'],r['path'],revision=m['revision'],local_dir=a.out))
    if hashlib.sha256(f.read_bytes()).hexdigest()!=r['sha256']:raise ValueError('Model byte mismatch: '+r['path'])
(a.out/'manifest.json').write_text(json.dumps(m,indent=2))
print('Verified pinned embedding model',m['revision'])
