# D71 경량화 파이프라인 수행 기록

- 이름: 이승화
- GitHub 저장소 주소: https://github.com/WinHappily/d71-compression-pipeline
- 실행 환경: Windows 노트북(CPU, GPU 없음) + Docker Desktop. `python:3.12-slim` 컨테이너의 JupyterLab 4.6.6에서 노트북 실행. 추가 패키지 `pytest>=9,<10`, `pyyaml>=6,<7`
- 구현·검사한 범위: Step 0~6 전체 (결과 비교, 게이트, 승인·참조 갱신·중복 방지·복구, 공개 테스트 14개 + 경계 테스트 3개, 로컬 CI 리허설, 배포 명세, 기준 변경 비교)
- 미완성·미수행 범위: 원격 GitHub Actions 실행, 실제 모델 서버 배포, GPU 실측. 모든 평가 수치는 노트북이 생성한 **합성 입력**이며 실제 모델 성능이 아님

## 실행 방법

실행 환경과 필요한 패키지는 위에 기록합니다. 저장소의 자료로 확인할 때는 다음과 같이 실행합니다.

```shell
cd work_d71
python -m pytest -q test_contracts.py test_my_boundary.py
python release_cli.py --pair cases/pass/pair.json --rules rules.json --check-only
```

로컬 Docker로 재현하려면 `local_d71/`의 `Dockerfile`·`compose.yaml`을 사용합니다. 접속 토큰이 든 `local_d71/.env`는 저장소에 올리지 않았으므로, 노트북의 Docker 준비 셀을 실행해 새로 만듭니다.

> 실행 중 발견한 교안 문제: Step 0의 Docker 준비 명령은 셀 메타데이터(`lesson_role`)로 준비 셀을 찾는데, LMS 내보내기에서 메타데이터가 지워져 `StopIteration`이 발생했습니다. 셀 내용(`COURSE_LOCAL_DOCKER`)으로 찾도록 바꾸고, 호스트에 Python이 없어 `docker run --user 1000:0 python:3.12-slim`으로 준비 셀을 실행했습니다(root로 만들면 JupyterLab이 root 실행을 거부하므로 일반 사용자 번호 사용).

## 전체 흐름

세 가지 확인(비교 가능성 → 출시 기준 → 사람 승인) 중 하나라도 막히면 운영 참조(`current.json`)는 바뀌지 않는다.

```mermaid
flowchart TD
    A["원본·후보 평가 결과"] --> B{"비교할 수 있나?<br/>같은 질문·같은 조건·문항 전체 일치"}
    B -- 아니오 --> X["차단 + 이유 기록<br/>current 그대로"]
    B -- 예 --> C{"출시 기준 통과?<br/>flip·정답 수·크기·한자·응답 시간·누락"}
    C -- 아니오 --> X
    C -- 예 --> D{"사람 승인?"}
    D -- 아니오 --> P["거부 (PermissionError)<br/>current 그대로"]
    D -- 예 --> E{"이미 current와 같은 출시?"}
    E -- 예 --> S["아무것도 바꾸지 않음<br/>previous 보호"]
    E -- 아니오 --> F["기존 current → previous 보관<br/>새 기록 → current"]
    F -. 문제 발생 시 .-> R["rollback<br/>previous → current 복원"]
```

| 단계 | 함수 | 파일 |
| --- | --- | --- |
| 비교 가능성 | `compare_results()` | `work_d71/result_checks.py` |
| 출시 기준 | `evaluate_gate()` | `work_d71/release_policy.py` |
| 승인·중복 방지·참조 갱신 / 복구 | `release()` / `rollback()` | `work_d71/release_pipeline.py` |

## 1. 목표와 이전 코드의 변형

**비교할 수 있는 결과만으로 경량화 후보를 판정하고, 기준을 통과하고 승인된 후보만 운영 참조를 바꾸며, 실패 시 기존 참조를 지키고 이전 참조로 복구하는 파이프라인을 만든다.**

| 작성한 함수 | 참고한 교안·Step·함수 | 가져온 동작과 이번에 바꾼 부분 |
| --- | --- | --- |
| compare\_results | D66 Step 2 `count_flips()`·`make_row()`, D69 1절 `grade()` | 가져온 것: `base[q] and not other[q]` 조건, 누락을 0으로 채우지 않는 원칙, 문항별 bool 판정. 바꾼 것: 공통 문항(교집합)만 비교하던 방식을 **문항 ID 전체 일치 검사**로 바꾸고, `fp`를 뺀 측정 조건이 모두 있고 같은지 먼저 확인. 비교 불가면 이유 목록과 `None`을 반환. flip은 개수 대신 **문항 ID 목록**으로 반환. 추가로 조건의 문항 수와 실제 결과 수를 대조 |
| evaluate\_gate | D68 1.1 `gate()`·`decide_promotion()`, 3.3 gate 실패 흐름 | 가져온 것: 평가 뒤·승격 전 판정 순서, 실패 시 승격 차단. 바꾼 것: Airflow 예외 대신 `{'ok', 'reasons'}`를 반환하는 일반 함수로 바꾸고, 첫 실패에서 멈추지 않고 어긴 기준을 모두 기록. 측정값이 누락·문자열·bool·무한대·0 이하이면 차단(fail-closed) |
| release / rollback | D68 3.3 실패 뒤 운영 참조 유지, D66 Step 4 `already_logged()`, D66 Step 6 별칭·`rollback()` | 가져온 것: gate 실패면 promote 미실행, 같은 키의 기록 재생성 방지, 운영·직전 별칭 이동. 바꾼 것: MLflow 별칭을 `current.json`·`previous.json` 파일로 바꿈. `release_id`(목적+후보 해시+기준 해시)가 이미 current면 아무 파일도 쓰지 않음. previous를 먼저 저장한 뒤 current를 갱신하고, 출시 기록은 `releases/`에 보관. `rollback()`은 previous를 current로 복원하고 previous는 유지 |

## 2. 실행 결과와 스크린샷

### 결과 비교와 게이트

- 실행 전 예상과 실제 결과: 정답 수가 같아도 원래 맞히던 문항을 새로 틀리면 출시하면 안 된다고 예상했고, 실제로 `same_total_flip`은 정답 수 6=6이지만 게이트에서 차단됐다.
- 정답 총수는 같지만 판정이 달라진 문항과 이유: 후보에서 **Q1이 맞음→틀림**, Q7이 틀림→맞음으로 바뀌어 총점은 6으로 같다. 그러나 Q1을 묻는 사용자는 이전에 받던 맞는 답을 잃는다. Q7의 개선은 다른 사용자의 이득이라 Q1의 손해를 상쇄하지 않으므로 flip 허용 0개 기준으로 차단했다.
- 측정 누락을 0으로 처리하면 생길 잘못된 판단: 후보 가중치 누락을 0으로 채우면 비율이 `0 ÷ 10 = 0.0`이 되어 기준 0.45를 **가장 잘 지킨 후보로 통과**한다. 측정을 하지 않을수록 점수가 좋아지는 셈이다. 요청 실패 누락을 0으로 채우면 "실패 없음"으로 읽힌다. 그래서 누락은 `None`으로 두고 차단 이유로 기록했다(`missing_weight` → `후보 가중치 측정 누락 또는 잘못된 값: None`).
- 사례별 실제 판정

| 사례 | 비교 가능 | flip | 게이트 | 이유 |
| --- | --- | --- | --- | --- |
| pass | O | [] | 통과 | - |
| same\_total\_flip | O | ['Q1'] | 차단 | 맞음→틀림 1개 ['Q1'] (허용 0개) |
| missing\_weight | O | [] | 차단 | 후보 가중치 측정 누락 또는 잘못된 값: None |
| different\_questions | X | - | 차단 | 비교 불가: 측정 조건 다름: question\_hash |
| slow | O | [] | 차단 | ttft\_p99 3.0초로 응답 시간 기준(2.0초)을 지킨 운용 조건 없음 |
| next\_pass | O | [] | 통과 | - |

- 근거 파일: [관찰 결과](work_d71/observations.json)
- 스크린샷과 설명: 사례 6개의 비교 결과와 게이트 판정·이유가 한 화면에 출력된 모습. 비교 불가(`different_questions`)는 Step 1에서, 나머지 차단은 Step 2 게이트에서 걸러진 것을 확인했다.

![결과 비교와 게이트 판정](screenshots/01-gate.png)

### 실패 전후 상태와 복구

- 실패 전후 current가 유지됐는지: pass(v1) → next\_pass(v2) 승격 뒤, 승인까지 붙여 `same_total_flip` 후보를 시도했다. 게이트가 먼저 차단했고 current 파일의 **바이트가 시도 전과 같았다**(`current_unchanged: true`, current는 v2 그대로).
- 복구 뒤 어떤 기록과 같아졌는지: `rollback()` 뒤 current가 **첫 출시 기록(v1)과 시각까지 완전히 같아졌다**(`current_equals_first: true`). previous는 지우지 않으므로 복구 뒤 current와 previous가 모두 v1을 가리킨다. 다시 v2로 가려면 next\_pass를 다시 출시하며, 전체 이력은 `releases/` 보관함으로 추적한다.
- 같은 후보를 다시 실행했을 때 previous가 유지됐는지: v2가 current인 상태에서 next\_pass를 다시 승인했더니 `changed: false`, previous 바이트 불변(`previous_unchanged: true`). 중복 방지가 없으면 previous가 v2 자신으로 덮여 롤백이 효과 없이 끝난다.
- 파일 참조 복구는 실제 서비스 복구의 증거가 아니다. 서버의 참조 재조회·모델 재로드·정상 응답 확인은 수행하지 않았다(4절).
- 근거 파일: [상태 기록](work_d71/rehearsal_evidence.json), [검사 로그](work_d71/ci_test.log)
- 스크린샷과 설명: 리허설 5단계(첫 승격 → 교체 → 실패 시도 → 중복 재실행 → 복구)의 current·previous 변화.

![리허설 1~3단계: 첫 승격, 교체, 실패 후보 차단 뒤 current 유지](screenshots/02-state-1.png)

![리허설 4~5단계: 중복 실행 시 previous 유지, 복구 뒤 첫 기록과 일치](screenshots/02-state-2.png)

### 테스트와 CI 리허설

- 직접 추가한 경계 입력·기대 판정·실제 결과: 후보 가중치만 바꾼 3개 입력(원본 10.0 GiB)

| 후보 가중치 | 비율 | 기대 | 실제 |
| --- | --- | --- | --- |
| 4.5 | 0.45 (기준과 같음) | 통과 | 통과 |
| 4.6 | 0.46 | 차단 | 차단 (가중치 비율 이유) |
| 0.0 | 0 (누락을 0으로 채운 경우) | 차단 | 차단 (잘못된 값 이유) |

- 이 테스트가 찾으려는 오류: ① 기준 "0.45 **이하**"를 `>=`로 구현해 경계값을 막는 오류 ② 누락을 0으로 채운 값을 정상으로 받아 통과시키는 오류. 공개 테스트는 가중치 4.0(정상)과 누락(None)만 시험하므로 두 오류를 잡지 못한다. 실제로 복사본의 `ratio>rules`를 `ratio>=rules`로 바꿔 실행하자 **공개 테스트 16개는 통과하고 `test_my_boundary[4.5-True]`만 실패**했다([변이 검사 로그](work_d71/mutation_check.log)).
- 로컬과 CI에 연결한 명령: 로컬 검사와 CI YAML의 `Regression` 단계에 같은 명령 `python -m pytest -q test_contracts.py test_my_boundary.py`를, `Evaluate saved artifacts` 단계에 `python release_cli.py --pair cases/pass/pair.json --rules rules.json --check-only`(판정만 하고 참조는 바꾸지 않음)를 연결했다. 로컬 리허설에서 두 단계 모두 종료 코드 0(17 passed / ok true).
- 근거 파일: [내 테스트](work_d71/test_my_boundary.py), [CI 실행 기록](work_d71/ci_rehearsal.json), [검사 상태와 파일 해시](work_d71/test_status.json), [워크플로](work_d71/.github/workflows/release.yml)
- 스크린샷과 설명: 공개·경계 테스트 17개 통과, 변이 검사에서 경계 테스트만 실패, CI 리허설 두 단계 통과.

![공개 테스트와 경계 테스트](screenshots/03-tests.png)

![변이 검사: 경계 테스트만 오류를 잡음](screenshots/03-mutation.png)

![CI 리허설](screenshots/03-ci.png)

## 3. 기준 변경과 나의 판단

- 같은 자료에 적용한 원래 기준과 완화한 기준: `same_total_flip`에 `max_flips` 0(원래)과 1(완화)을 적용. 다른 기준은 같다.
- 판정이 달라진 이유: 원래 기준은 차단(`맞음→틀림 1개 ['Q1'] (허용 0개)`), 완화 기준은 통과. 두 판정의 후보 파일 해시가 같으므로(`129d7321…`) 모델이나 결과가 바뀐 것이 아니라 **허용치만** 바뀌었다. 통과율 상승은 품질 개선이 아니라 판정 기준 변경의 결과다.
- 내가 선택할 기준과 업무상 이유: **`max_flips=0`을 유지하고 이 후보는 보류한다.**
  - 완화의 이익: 가중치가 원본의 40%(10.0 → 4.0 GiB)이고 첫 응답 p99도 1.6 → 1.2초로 빨라 비용과 속도에 유리하다.
  - 완화의 위험: 규정 안내는 직원이 답을 그대로 믿고 행동하는 업무라서, 원래 맞히던 Q1의 오답은 실제 피해로 이어진다. 8문항 중 1개는 12.5%이며, 문항이 적어 이것이 실제 질문의 몇 %에 해당하는지 이 자료로는 알 수 없다.
  - 다음 행동: Q1이 경량화 과정에서 왜 틀렸는지 확인하고 고친 후보로 같은 평가를 다시 실행한다. 완화를 검토한다면 숫자를 1로 올리기보다, flip 문항을 사람이 검토해 업무상 치명적이지 않다고 판정한 경우에만 허용하는 조건부 기준이 낫다.
- 근거 파일: [기준 변경 결과](work_d71/policy_comparison.json)

## 4. 배포 준비와 한계

- 모델 경로·권한·준비 상태에서 확인할 조건: 모델 디렉터리는 읽기 전용 마운트, 서버는 비root 실행, 이미지는 태그가 아닌 다이제스트로 고정, 게이트웨이만 호출 가능·외부 송신 차단, 키는 시크릿 저장소에서 주입. 준비 상태는 `/health`(생존)만으로 판단하지 않고 모델 로드 완료·서버가 읽은 `release_id`와 `current.json` 일치·고정 점검 질문 정상 응답까지 확인한다. 실제 경로·이미지·네트워크 정책은 미확인으로 표시했다.
- 참조 복구 후 실제 서비스에서 추가로 확인해야 할 일: 이전 모델 파일이 실제로 남아 있는지, 서버가 참조를 다시 읽고 모델을 다시 로드했는지, 준비 상태 통과, 점검 질문 정상 응답, 오류율·지연 정상.
- 합성 입력·로컬 CI·파일 참조 리허설만으로 확인하지 못한 범위
  - 모델 품질·GPU 성능: 수치는 모두 합성 입력이다.
  - 원격 CI: GitHub Actions를 실행하지 않았다. 또 GitHub는 저장소 최상위 `.github/workflows/`만 읽으므로, 교안 지시대로 `work_d71/` 안에 둔 워크플로는 이 위치 그대로는 동작하지 않는다(최상위로 옮기고 `working-directory: work_d71` 지정 필요).
  - 실제 배포: 서버를 기동하지 않았고, 파일 참조 복구가 서비스 응답 복구를 뜻하지 않는다.
  - 출시 기록의 빈틈: `candidate_sha256`은 평가 보고서(candidate.json)의 해시이지 모델 가중치 파일의 해시가 아니다. 평가받은 모델이 실제로 배포되는지 대조하려면 모델 파일 해시를 출시 기록에 추가해야 한다.
- 미완성 부분이나 오류, 원인으로 추정한 내용과 다음 확인: 필수 범위는 모두 수행했다. 실행 중 오류는 Step 0 준비 명령의 `StopIteration`(LMS 내보내기에서 셀 메타데이터 소실)뿐이었고 위 「실행 방법」의 방식으로 우회했다.
- 근거 파일: [배포 명세](work_d71/onprem_deployment.json)

### 추가 검토: 경계·누락 하나를 더 골라 코드의 판단 확인 (선택 활동)

노트북 안내("빠르게 완성했다면 기준의 경계 사례나 누락 필드 하나를 더 골라 코드의 판단을 검토")에 따라, 공개 테스트와 오늘 사례가 다루지 않는 입력 세 가지를 노트북 마지막 셀에서 확인했다. 기존 코드·사례 파일은 바꾸지 않았고, C는 임시 폴더의 사본으로만 실험했다.

| 검토 | 입력 | 실제 결과 | 판단 |
| --- | --- | --- | --- |
| A. 원본 쪽 누락 필드 | `pass`의 원본에서 `요청 실패` 기록 삭제 | 차단: `원본 요청 실패 기록 누락 또는 잘못된 값: None` | 의도대로. 오늘 사례의 누락은 후보 쪽(가중치)뿐이었는데, 기준선(원본)이 불확실해도 비교 결과를 믿을 수 없으므로 원본 누락도 막아야 한다 |
| B. 기준 파일의 키 누락 | `max_flips`를 뺀 기준 | 이유 목록 대신 `KeyError`로 중단 | 참조 갱신 전에 멈추므로 안전(fail-closed)하지만, `gate.json`에 "왜 막혔는지"가 남지 않는다. 측정값 누락은 이유로 기록하면서 기준값 누락은 예외로 처리하는 차이가 있다. 개선안: 게이트 시작 시 필수 기준 키를 검사해 이유로 기록 |
| C. 원본 평가만 다시 측정된 경우 | 같은 후보·같은 기준으로 출시한 뒤, 원본의 `ttft_p99`만 1.6 → 1.5로 바꿔 다시 출시 | 게이트는 새 원본으로 다시 통과(`gate_rechecked_ok: true`)했지만 출시 ID가 같아 `changed: false`, current에 기록된 원본 해시는 옛 원본(`recorded_baseline_is_new: false`) | **계보 불일치.** 교안 제공 코드의 `release_id`가 목적·후보 해시·기준 해시로만 만들어지고 원본 해시를 포함하지 않아서, 마지막 판정의 기준선과 기록된 기준선이 달라진다. 개선안: `release_id`에 원본 해시(`baseline_sha256`)도 포함 |

- 근거 파일: [추가 검토 결과](work_d71/extra_review.json)

## 제출 전 확인

- [x] 저장한 노트북, 작성 코드와 위 근거 파일을 저장소에 올렸습니다.
- [x] 스크린샷 경로가 맞고 GitHub의 README에서 실제로 표시됩니다.
- [x] 서로 토의한 내용도 제 실행과 근거로 설명했습니다.
- [x] 합성 입력을 실측 결과로 표시하지 않았고 미완성·미수행을 구분했습니다.
- [x] 평가자가 저장소에 접근할 수 있는지 확인하고 저장소 URL을 제출합니다.
