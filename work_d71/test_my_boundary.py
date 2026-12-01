import copy
import pytest
from lesson_data import example_pair,DEFAULT_RULES
from release_policy import evaluate_gate


# 경계: 가중치 비율 기준(0.45 '이하')의 바로 위·아래와, 누락을 0으로 채운 입력
# 찾으려는 버그: ① '이하(<=)'를 '미만(<)'으로 잘못 구현 ② 0을 정상값으로 받아 비율 0으로 통과
@pytest.mark.parametrize('candidate_weight,expected',[
    (4.5,True),    # 4.5 / 10.0 = 0.45 → 기준과 정확히 같으므로 통과
    (4.6,False),   # 0.46 → 기준 초과로 차단
    (0.0,False),   # 누락을 0으로 채운 경우 → 비율 0이지만 잘못된 입력으로 차단
])
def test_my_boundary(candidate_weight,expected):
    base,candidate=example_pair()
    candidate=copy.deepcopy(candidate)
    candidate['startup']['weights_gib']=candidate_weight
    result=evaluate_gate(base,candidate,DEFAULT_RULES)
    assert result['ok'] is expected
    assert bool(result['reasons']) is (not expected)
    if not expected:
        assert any('가중치' in reason for reason in result['reasons'])
