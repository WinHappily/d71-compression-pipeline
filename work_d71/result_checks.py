from lesson_io import read,pair_paths

REQUIRED_CONDITIONS=['mode','question_hash','questions','levels','output_tokens']
IGNORED_CONDITIONS={'fp'}  # 모델 식별값이므로 원본·후보가 달라도 정상


def _check_correct(label,correct):
    """정오 결과가 비어 있지 않은 bool 사전인지 검사하고 문제 목록을 반환합니다."""
    if not isinstance(correct,dict) or not correct:
        return [f'{label} correct가 비어 있지 않은 사전이 아님']
    not_bool=[q for q,v in correct.items() if not isinstance(v,bool)]
    if not_bool:
        return [f'{label} correct 값이 bool이 아님: {not_bool}']
    return []


def compare_results(base,candidate):
    """조건·문항을 검증한 뒤 정답 수와 맞음→틀림 문항을 반환합니다.

    반환 키: comparable, reasons, base_correct, candidate_correct, flips
    비교할 수 없으면 두 정답 수와 flips는 None으로 반환합니다.
    누락값은 기본값으로 채우지 않고 비교 불가 이유로 기록합니다.
    """
    reasons=[]

    # 1. 측정 조건: fp를 제외한 모든 조건이 양쪽에 있고 값이 같아야 한다
    base_cond=base.get('conditions')
    cand_cond=candidate.get('conditions')
    if not isinstance(base_cond,dict) or not isinstance(cand_cond,dict):
        reasons.append('conditions가 없거나 사전이 아님')
    else:
        keys=(set(base_cond)|set(cand_cond)|set(REQUIRED_CONDITIONS))-IGNORED_CONDITIONS
        for key in sorted(keys):
            if key not in base_cond:
                reasons.append(f'원본 측정 조건 누락: {key}')
            elif key not in cand_cond:
                reasons.append(f'후보 측정 조건 누락: {key}')
            elif base_cond[key]!=cand_cond[key]:
                reasons.append(f'측정 조건 다름: {key} (원본 {base_cond[key]!r}, 후보 {cand_cond[key]!r})')

    # 2. 정오 결과: 문항 ID 전체가 같고 값이 모두 bool이어야 한다 (교집합만 비교하지 않음)
    base_map=base.get('correct')
    cand_map=candidate.get('correct')
    reasons+=_check_correct('원본',base_map)
    reasons+=_check_correct('후보',cand_map)
    if isinstance(base_map,dict) and isinstance(cand_map,dict) and set(base_map)!=set(cand_map):
        reasons.append(f'문항 ID 불일치: 원본에만 {sorted(set(base_map)-set(cand_map))}, '
                       f'후보에만 {sorted(set(cand_map)-set(base_map))}')
    expected=base_cond.get('questions') if isinstance(base_cond,dict) else None
    if isinstance(expected,int) and isinstance(base_map,dict) and len(base_map)!=expected:
        reasons.append(f'문항 수 불일치: 조건 {expected}개, 원본 결과 {len(base_map)}개')

    if reasons:
        return {'comparable':False,'reasons':reasons,
                'base_correct':None,'candidate_correct':None,'flips':None}

    # 3. 비교 가능할 때만 계산: D66 count_flips를 개수 대신 문항 ID 목록으로 변형
    flips=[q for q in base_map if base_map[q] and not cand_map[q]]
    return {'comparable':True,'reasons':[],
            'base_correct':sum(base_map.values()),
            'candidate_correct':sum(cand_map.values()),
            'flips':flips}
