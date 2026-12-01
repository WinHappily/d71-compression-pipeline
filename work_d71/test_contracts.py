import copy
from pathlib import Path
import pytest
from lesson_data import example_pair,DEFAULT_RULES,build_cases
from lesson_io import read,write,pair_paths
from result_checks import compare_results
from release_policy import evaluate_gate
from release_pipeline import release,rollback

def test_comparison():
    a,b=example_pair();r=compare_results(a,b)
    assert r['comparable'] and r['base_correct']==6 and r['candidate_correct']==6 and r['flips']==[]
    b['correct']['Q1']=False;b['correct']['Q7']=True;r=compare_results(a,b)
    assert r['base_correct']==r['candidate_correct']==6 and r['flips']==['Q1']

@pytest.mark.parametrize('change',['question','missing_question','missing_condition','bad_bool'])
def test_incomparable(change):
    a,b=example_pair()
    if change=='question':b['conditions']['question_hash']='other'
    if change=='missing_question':b['correct'].pop('Q8')
    if change=='missing_condition':b['conditions'].pop('question_hash')
    if change=='bad_bool':b['correct']['Q8']='False'
    r=compare_results(a,b)
    assert not r['comparable'] and r['reasons'] and r['base_correct'] is None

@pytest.mark.parametrize('case,expected',[('pass',True),('same_total_flip',False),
    ('missing_weight',False),('different_questions',False),('slow',False)])
def test_gate_cases(tmp_path,case,expected):
    cases=build_cases(tmp_path);a,b=pair_paths(cases[case])
    r=evaluate_gate(read(a),read(b),DEFAULT_RULES)
    assert r['ok'] is expected
    assert bool(r['reasons']) is (not expected)

def setup_state(tmp_path):
    cases=build_cases(tmp_path/'cases');rules=tmp_path/'rules.json';write(rules,DEFAULT_RULES)
    return cases,rules,tmp_path/'state'

def test_release_and_failure_preserves_current(tmp_path):
    cases,rules,state=setup_state(tmp_path)
    first=release(cases['pass'],rules,state,approved=True)
    assert first['ok'] and first['changed'] and first['release']['purpose']=='rehearsal'
    before=(state/'current.json').read_bytes()
    rejected=release(cases['same_total_flip'],rules,state,approved=True)
    assert not rejected['ok'] and (state/'current.json').read_bytes()==before

def test_approval_and_source_boundaries(tmp_path):
    cases,rules,state=setup_state(tmp_path)
    with pytest.raises(PermissionError):release(cases['pass'],rules,state)
    with pytest.raises(ValueError):release(cases['pass'],rules,state,approved=True,purpose='measured')
    assert not (state/'current.json').exists()

def test_duplicate_and_rollback(tmp_path):
    cases,rules,state=setup_state(tmp_path)
    first=release(cases['pass'],rules,state,approved=True)['release']
    next_record=release(cases['next_pass'],rules,state,approved=True)['release']
    previous=(state/'previous.json').read_bytes()
    same=release(cases['next_pass'],rules,state,approved=True)
    assert not same['changed'] and (state/'previous.json').read_bytes()==previous
    assert rollback(state)==first and read(state/'current.json')==first
    assert first['release_id']!=next_record['release_id']

def test_rollback_without_previous(tmp_path):
    with pytest.raises(FileNotFoundError):rollback(tmp_path)
