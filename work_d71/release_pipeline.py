import time
from pathlib import Path
from lesson_io import read,write,sha,pair_paths
from release_policy import evaluate_gate

def release(pair_file,rules_file,root,approved=False,purpose='rehearsal'):
    base_file,candidate_file=pair_paths(pair_file)
    base,candidate=read(base_file),read(candidate_file)
    # 게이트 판정을 기록하고, 실패면 참조를 건드리기 전에 중단
    gate=evaluate_gate(base,candidate,read(rules_file))
    write(Path(root)/'gate.json',gate)
    if not gate['ok']:
        return {'ok':False,'changed':False,'gate':gate}

    if not approved:
        raise PermissionError('승인되지 않은 후보는 현재 참조를 갱신할 수 없습니다.')
    if purpose not in ['rehearsal','measured']:
        raise ValueError('purpose는 rehearsal 또는 measured입니다.')
    # measured는 양쪽 conditions.mode가 gpu인 자료만 허용합니다.
    # 합성 자료의 mode를 바꾸어 실측으로 표시하지 않습니다.
    if purpose=='measured' and not (base['conditions']['mode']=='gpu' and candidate['conditions']['mode']=='gpu'):
        raise ValueError('measured 출시는 원본·후보 모두 mode가 gpu인 실측 자료만 허용합니다.')

    root=Path(root)
    record={'release_id':purpose+'-'+sha(candidate_file)[:12]+'-'+sha(rules_file)[:8],
            'purpose':purpose,'candidate_model':candidate['model'],
            'candidate_sha256':sha(candidate_file),'baseline_sha256':sha(base_file),
            'rules_sha256':sha(rules_file),'source_mode':candidate['conditions']['mode'],
            'created_at':time.time()}
    current=root/'current.json'
    # 같은 출시 ID가 이미 current면 아무것도 바꾸지 않음 (previous 보호)
    if current.exists():
        existing=read(current)
        if existing.get('release_id')==record['release_id']:
            return {'ok':True,'changed':False,'release':existing}
        write(root/'previous.json',existing)
    write(root/'releases'/f"{record['release_id']}.json",record)
    write(current,record)
    return {'ok':True,'changed':True,'release':record}

def rollback(root):
    """previous.json을 current.json으로 복원하고 복원한 기록을 반환합니다.
    previous가 없으면 FileNotFoundError를 발생시킵니다. previous는 유지합니다.
    """
    previous=Path(root)/'previous.json'
    if not previous.exists():
        raise FileNotFoundError(f'복구할 이전 참조가 없습니다: {previous}')
    record=read(previous)
    write(Path(root)/'current.json',record)
    return record
