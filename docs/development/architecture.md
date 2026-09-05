# 구조와 개발 규칙

## 실행 흐름

```text
detect_obj / python -m odia
  -> desktop.app.ApplicationWindow
  -> desktop.settings.SettingsPanel
      -> DiscoveryWorker -> devices (camera, optional microphone)
      -> QSettings (saved scalar selections)
      -> validated Context
  -> desktop.runtime_window.RuntimeWindow (composition + shutdown barrier)
      -> RuntimeView (widgets + intent signals)
      -> RuntimeSession (parser + camera/voice ownership)
      -> StoryController (crop + generation ownership)
      -> camera worker -> models.YoloWorldDetector
      -> speech worker -> WhisperAudioManager -> ObjectCommandParser
      -> latest-command queue -> active detector classes
      -> Story recorder -> optional Codex generator
  -> request_stop -> asynchronous completion -> settings or exit
```

ApplicationWindow owns setup/runtime replacement. RuntimeSession owns local workers;
StoryController owns the optional generation worker until its finished callback runs.
RuntimeWindow emits shutdown_complete only when both controllers have released work. Settings values never stand in for open device handles.
Qt UI methods must not call `QThread.wait()` or join a processing thread.
A native model operation may finish after stop is requested; display Stopping and
retain ownership until completion. Never terminate a thread to simulate cleanup.

`vision/camera.py` is retained for the separately invoked distributed YOLO receiver.
It is not a second launch mode in the desktop application.

## 디렉터리

| 경로 | 책임 |
| --- | --- |
| `src/odia/desktop` | Qt 화면, 설정, 작업 연결, 외부 QSS 스타일 |
| `src/odia/devices` | 장치 검색, 검증, 선택값 |
| `src/odia/models` | 모델 설정·생성·추론·장치 선택 |
| `src/odia/speech` | 오디오 처리와 객체 명령 해석 |
| `src/odia/story` | Crop·이벤트 저장과 Story 생성 |
| `src/odia/distributed` | 기존 분산 명령과 통신 |
| `src/odia/resources` | 패키지에 포함되는 읽기 전용 기본 자료 |
| `benchmarks` | 반복 가능한 성능 측정 |
| `experiments` | 기본 실행과 분리된 실험 |

## 코드 규칙

- Python 3.11, UTF-8, Black 기본 88열 형식, isort의 Black 호환 import 정렬.
- 모듈·함수·변수는 snake_case, 클래스는 PascalCase, 상수는 UPPER_SNAKE_CASE.
- 공개 함수의 입출력·비동기 경계에는 타입과 짧은 docstring을 작성합니다.
- 주석은 비자명한 제약과 이유를 설명합니다. 구문 설명은 학습 문서에 둡니다.
- 라이브러리 런타임은 logging을 사용합니다. CLI 결과 출력은 print를 유지합니다.
- import 시 모델 다운로드·카메라 열기·네트워크 작업을 실행하지 않습니다.
- 포맷 변경·이름 변경·동작 변경을 검토 가능한 단위로 구분합니다.

## 검사

```bash
uv sync --locked
uv run python tools/check.py
QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -v
uv build
```

현재 지원·개발·CI 대상은 macOS입니다. 다른 OS용 기존 코드가 남아 있어도
현재 지원을 의미하지 않습니다.

테스트는 임시 설정 저장소·합성 카메라·주입한 모델/Story 경계를 사용합니다.
실제 카메라·마이크·GPU·Codex 실행은 별도 검증 결과로 기록합니다.

## 패키지 이름 변경

이전 `detect_objects` import와 `python -m detect_objects`는 `odia`로 변경했습니다.
데스크톱 실행 명령은 `detect_obj`입니다. 분산 명령 `odia-cluster`,
`odia-coordinator`, `odia-worker`는 유지됩니다.
TUI·Classic 앱 진입점과 비활성 Conda/메뉴 구현을 제거했습니다.
이전 코드는 Git의 `4ffbd2f`에서 확인할 수 있습니다.

소스 설치가 지원되는 배포 방식입니다. CI는 wheel/sdist를 빌드해 검사하지만
PyPI 공개나 서명한 OS 설치 프로그램 배포는 수행하지 않습니다.

## 선택 기능과 실험

Story는 명시적인 사용자 요청으로 실행하는 선택 기능입니다. 생성 중에는 입력
manifest를 동결하고 새 crop·instruction 기록을 잠시 중단합니다. 로컬 탐지 대상
변경은 계속 가능합니다. 생성 완료 신호가 처리되면 기록을 재개합니다.
분산 명령은 보존된 실험 경로이며 기본 macOS 앱 실행에는 관여하지 않습니다.

기본 개발 환경은 `uv sync --locked`이며 Notebook 실험이 필요할 때만
`uv sync --locked --group notebooks`를 실행합니다.
정리 의사결정과 반복 절차는 [유지보수 기준](cleanup.md)을 참고합니다.

생성 중 들어온 명령은 최신 한 건을 보관했다가 완료 시 기록에 반영합니다.
따라서 생성 이후의 Crop 선택은 마지막 탐지 목표와 다시 일치합니다.
