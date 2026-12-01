import hashlib,json,math
from pathlib import Path

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def write(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(path)
    return str(path)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def finite_number(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)

def pair_paths(pair_file):
    pair_file=Path(pair_file).resolve();pair=read(pair_file)
    return tuple(Path(pair[k]) if Path(pair[k]).is_absolute() else pair_file.parent/pair[k]
                 for k in ['base','candidate'])
