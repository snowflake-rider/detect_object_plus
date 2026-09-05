# 유지보수와 정리 기준

이 문서는 `11d204e` 이후의 2차 정비 범위와 앞으로 같은 품질을 유지하는 기준입니다.
과거 코드는 Git에서 확인할 수 있으므로 실행되지 않는 코드를 복사해 보관하지 않습니다.

## 제거·통합·보존 기록

| 대상 | 조치 | 근거 |
| --- | --- | --- |
| `devices/probe.py` | 제거 | 앱 호출 없이 export와 예전 진단 테스트만 남음 |
| 스피커 선택 자료형과 `Context.audio_output` | 제거 | 앱 설정에는 출력 장치 선택 기능이 없고 실제 재생 경로도 없음 |
| `cat_meow.wav`, 직접 `soundfile` 의존성 | 제거 | 제거한 진단 기능만 사용. 패키지 선언·환경 검사·관련 테스트도 함께 정리 |
| Whisper의 마이크 목록·정보·선택 도우미 | 통합 | `devices.audio`가 현재 장치 정보를 제공하고 Whisper는 녹음 형식을 검증 |
| Whisper의 사용하지 않는 stream 옵션·상태 | 제거 | 읽는 곳 없는 필드와 자기 자신에 대한 대입 제거 |
| 모델·파서·Whisper의 임시 `__main__` 예제 | 제거 | 기본 CLI·테스트·benchmarks가 역할을 대신함. 모델 예제는 없어진 이미지와 잘못된 호출 인자를 사용하고 있었음 |
| RuntimeWindow | 책임 분리 | RuntimeView는 표시, RuntimeSession은 로컬 작업, StoryController는 선택 기능을 소유 |
| `findChild` 기반 런타임 갱신 | 명시적 참조 | 문자열 이름 대신 `view.command_input` 등으로 사용. objectName은 QSS·UI 검사에 유지 |
| Notebook 패키지 | `notebooks` 그룹 | 기본 앱 개발 설치와 분리. `uv sync --group notebooks`로 명시적으로 선택 |
| `vision/camera.py` | 보존 | 분산 YOLO receiver가 실제 사용 |
| `distributed/` | 실험 경로로 보존 | 독립 실행 명령과 통신 테스트가 있음. 기본 앱·macOS 지원 범위와 구분 |
| Story | 선택 기능으로 보존 | 사용자가 요청할 때만 외부 생성 실행. 생성 중 입력 manifest는 동결 |
| `docs/archive/`, 기존 다른 OS bootstrap | 역사 자료로 보존 | 실행 경로와 분리되어 있고 기존 설계에서 보존한 자료. 현재 지원을 뜻하지 않음 |

## 필요 없는 코드의 판단 순서

1. CLI, import, Qt signal/slot, 패키지 resource, 스크립트와 문서의 실행 예시에서 소비자를 찾습니다.
2. 소비자가 테스트뿐이면 제품 기능인지, 과거 기능의 테스트만 남은 것인지 확인합니다.
3. 제거한다면 독점 의존성·샘플·export·설명도 함께 정리합니다.
4. 실제 소비자가 있는 코드는 사용 빈도가 낮아도 보존하거나 명시적으로 기능을 종료합니다.
5. 설치된 wheel에서 import와 실행을 검사합니다. 소스 트리에서만 통과하면 충분하지 않습니다.

정적 분석에서 참조 수가 적다는 이유만으로 Qt 콜백을 자동 삭제하지 않습니다.
테스트 수·파일 수·클래스 줄 수는 품질 목표가 아닙니다.

## 함수 통합과 분리

같은 정보 형식과 정책 때문에 함께 수정되는 구현은 통합합니다. 장치 목록과 현재
마이크 정보 변환이 그 예입니다. 반면 카메라와 마이크가 모두 start/stop을 제공한다는
이유만으로 같은 클래스로 합치지 않습니다. 각 작업의 완료·자원 해제 조건이 다릅니다.

한 줄짜리 함수도 의미 있는 경계를 제공하면 유지합니다. 여러 단계가 늘 함께 호출되고
독립된 계약이 없다면 호출 지점에서 통합할 수 있습니다. 범용 `utils.py`, `manager.py`,
불필요한 상속 계층 대신 `runtime_session.py`, `story_controller.py`처럼 책임을 이름에 씁니다.

## 매 변경마다 적용할 기준

- 자동 스타일 검사: `uv run python tools/check.py`
- 자동 스타일 수정: `uv run python tools/check.py --fix`
- 동작 검사: `QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -v`
- 배포 자료 검사: `uv build`
- 변경한 경계의 실패·종료·재시작을 검증하고, 측정하지 않은 성능은 개선이라고 표현하지 않습니다.
- 포맷, 구조 이동, 동작 변경은 검토할 수 있는 커밋 단위로 나눕니다.
- 새 의존성은 현재 소비자와 필요한 기능을 설명하고 잠금 파일을 함께 갱신합니다.

Black, isort의 Black 호환 설정, pyflakes를 한 명령에 묶어 CI와 로컬의 기준을 맞춥니다.
설정 근거: [isort Black 호환](https://isort.readthedocs.io/en/latest/configuration/black_compatibility.html),
[uv dependency groups](https://docs.astral.sh/uv/concepts/projects/dependencies/#dependency-groups).
