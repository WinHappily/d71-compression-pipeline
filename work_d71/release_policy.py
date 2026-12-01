from lesson_io import finite_number
from result_checks import compare_results


def _value(report,section,key):
    """report[section][key]를 반환합니다. 중간이 없으면 None이며 기본값을 만들지 않습니다."""
    part=report.get(section)
    if not isinstance(part,dict):
        return None
    return part.get(key)


def _positive(value):
    """양의 유한한 수인지 확인합니다. 누락·문자열·bool·무한대·0 이하는 False입니다."""
    return finite_number(value) and value>0


def evaluate_gate(base,candidate,rules):
    """통과하면 {'ok': True, 'reasons': []}, 실패하면 이유 목록을 반환합니다.

    비교 불가, 요청 실패/누락, 정답 감소, flip, 가중치/언어/응답 시간 기준을 검사합니다.
    빠진 측정값을 0으로 바꾸지 않습니다. 이번 단계는 파일을 변경하지 않습니다.
    """
    # 1. 비교 불가면 품질 수치를 보지 않고 즉시 차단
    comparison=compare_results(base,candidate)
    if not comparison['comparable']:
        return {'ok':False,'reasons':['비교 불가: '+r for r in comparison['reasons']]}

    reasons=[]

    # 2. 요청 실패: 양쪽 모두 기록이 있고 0이어야 한다
    for label,report in [('원본',base),('후보',candidate)]:
        failed=report.get('요청 실패')
        if not finite_number(failed):
            reasons.append(f'{label} 요청 실패 기록 누락 또는 잘못된 값: {failed!r}')
        elif failed!=0:
            reasons.append(f'{label} 요청 실패 {failed}건 (허용 0건)')

    # 3. 품질: 정답 감소와 맞음→틀림
    drop=comparison['base_correct']-comparison['candidate_correct']
    if drop>rules['max_correct_drop']:
        reasons.append(f"정답 감소 {drop}개 (허용 {rules['max_correct_drop']}개)")
    flips=comparison['flips']
    if len(flips)>rules['max_flips']:
        reasons.append(f"맞음→틀림 {len(flips)}개 {flips} (허용 {rules['max_flips']}개)")

    # 4. 가중치 비율: 두 값이 모두 양의 유한한 수일 때만 나눈다
    base_w=_value(base,'startup','weights_gib')
    cand_w=_value(candidate,'startup','weights_gib')
    if not _positive(base_w):
        reasons.append(f'원본 가중치 측정 누락 또는 잘못된 값: {base_w!r}')
    if not _positive(cand_w):
        reasons.append(f'후보 가중치 측정 누락 또는 잘못된 값: {cand_w!r}')
    if _positive(base_w) and _positive(cand_w):
        ratio=cand_w/base_w
        if ratio>rules['max_weight_ratio']:
            reasons.append(f"가중치 비율 {ratio:.3f} (기준 {rules['max_weight_ratio']} 이하)")

    # 5. 한자 섞인 답 비율: 0~1 범위의 수이며 기준 이하
    cjk=_value(candidate,'output','한자 섞인 답 비율')
    if not (finite_number(cjk) and 0<=cjk<=1):
        reasons.append(f'후보 한자 섞인 답 비율 누락 또는 잘못된 값: {cjk!r}')
    elif cjk>rules['max_cjk']:
        reasons.append(f"한자 섞인 답 비율 {cjk} (기준 {rules['max_cjk']} 이하)")

    # 6. 응답 시간: 실패 0이고 두 SLO를 모두 지킨 운용 조건이 하나 이상
    curve=candidate.get('curve')
    if not isinstance(curve,list) or not curve:
        reasons.append('후보 부하 측정(curve) 누락')
    else:
        usable=[]
        for point in curve:
            if not isinstance(point,dict):
                continue
            ttft,gap,fail=point.get('ttft_p99'),point.get('chunk_gap_p99'),point.get('실패')
            if not (finite_number(ttft) and finite_number(gap) and finite_number(fail)):
                continue
            if fail==0 and ttft<=rules['slo_ttft'] and gap<=rules['slo_itl']:
                usable.append(point.get('동시'))
        if not usable:
            reasons.append(f"응답 시간 기준(ttft_p99≤{rules['slo_ttft']}초, chunk_gap_p99≤{rules['slo_itl']}초, "
                           f"실패 0)을 지킨 운용 조건 없음: {curve}")

    return {'ok':not reasons,'reasons':reasons}
