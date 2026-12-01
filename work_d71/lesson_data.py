"""모든 수치는 검사 코드 확인용 합성 입력입니다."""
import copy
from pathlib import Path
from lesson_io import write

DEFAULT_RULES={'max_correct_drop':0,'max_flips':0,'max_weight_ratio':0.45,
               'max_cjk':0.0,'slo_ttft':2.0,'slo_itl':0.1}

def example_pair():
    base={'model':'classroom-base','conditions':{'mode':'classroom-fixture',
          'question_hash':'synthetic-eight-v1','questions':8,'levels':[1,2],
          'output_tokens':128,'runtime':'cpu-test-data','fp':'base-v1'},
          '요청 실패':0,'correct':{f'Q{i}':i<=6 for i in range(1,9)},
          'startup':{'weights_gib':10.0},'output':{'한자 섞인 답 비율':0.0},
          'curve':[{'동시':1,'실패':0,'ttft_p99':1.6,'chunk_gap_p99':0.06}]}
    candidate=copy.deepcopy(base)
    candidate['model']='classroom-candidate-v1'
    candidate['conditions']['fp']='candidate-v1'
    candidate['startup']['weights_gib']=4.0
    candidate['curve'][0].update(ttft_p99=1.2,chunk_gap_p99=0.04)
    return base,candidate

def build_cases(root):
    root=Path(root);a,b=example_pair();cases={}
    def add(name,base,candidate):
        folder=root/name
        write(folder/'base.json',base);write(folder/'candidate.json',candidate)
        pair=folder/'pair.json';write(pair,{'base':'base.json','candidate':'candidate.json'})
        cases[name]=str(pair)
    add('pass',a,b)
    c=copy.deepcopy(b);c['correct']['Q1']=False;c['correct']['Q7']=True
    add('same_total_flip',a,c)
    c=copy.deepcopy(b);c['startup'].pop('weights_gib')
    add('missing_weight',a,c)
    c=copy.deepcopy(b);c['conditions']['question_hash']='different-input'
    add('different_questions',a,c)
    c=copy.deepcopy(b);c['curve'][0]['ttft_p99']=3.0
    add('slow',a,c)
    c=copy.deepcopy(b);c['model']='classroom-candidate-v2';c['conditions']['fp']='candidate-v2'
    add('next_pass',a,c)
    return cases
