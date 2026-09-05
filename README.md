# ODIA

한국어 음성 또는 텍스트로 탐지 대상을 선택하는 로컬 객체 탐지 앱입니다.
**설정 → 탐지 → 중지 → 설정 변경**을 하나의 PySide6 창에서 진행합니다.
현재 지원·개발·CI 검증 대상은 **macOS**입니다.

[English](README.en.md) · [설치](docs/setup.md) · [구조와 개발](docs/development/architecture.md) · [검증 결과](docs/development/verification.md)

## 빠른 시작

Python 3.11과 [uv](https://docs.astral.sh/uv/)를 사용합니다.

```bash
git clone https://github.com/snowflake-rider/detect_object_plus.git odia
cd odia
uv sync --locked
uv run python -m bootstrap.tools.download_models
uv run detect_obj
```

앱 안에서 카메라와 모델을 선택하고 **Start detection**을 누르세요.
마이크를 `Off`로 두면 텍스트 명령만 사용합니다. 음성 사용 시 **Mic Resume**을
누르면 Whisper 모델을 준비하고 녹음을 시작합니다. 첫 모델 다운로드에는 인터넷이
필요합니다. 모델을 받은 후 객체 탐지와 음성 인식은 로컬에서 실행합니다.

장치 없이 화면을 확인하려면 `uv run detect_obj --demo`를 사용하세요.
이 모드는 합성 영상이며 실제 객체 탐지 결과가 아닙니다.

## 사용 흐름

1. **설정:** 카메라·마이크·YOLO·Whisper 모델 선택. 마지막 선택을 저장합니다.
2. **탐지:** `사람과 자전거를 찾아줘` 또는 `person and bicycle` 입력.
3. **일시 중지:** Camera Pause / Mic Pause. 작업이 끝난 뒤 다시 시작할 수 있습니다.
4. **재설정:** Settings를 누르면 실행 자원을 정리한 다음 설정 화면으로 돌아갑니다.
5. **세션 스토리:** 탐지한 Crop을 선택해 선택적으로 Codex에 전달합니다.

저장한 장치가 사라지면 앱에서 다시 선택합니다. 카메라 접근이 실패하면 운영체제
권한과 다른 앱의 사용 여부를 확인한 뒤 재시도하세요. 작업을 정리하는 동안에는
`Stopping…`을 표시하며 창의 이벤트 처리를 계속합니다.

## 지원 범위

- 지원하는 객체명은 [한국어 사전](src/odia/speech/korean_class_names.json)과
  [영어 클래스](src/odia/speech/class_names.json)에 정의돼 있습니다.
- YOLO-World의 활성 클래스를 실행 중 변경합니다. 임의의 문장 의미 전체를
  이해하거나 사전에 없는 모든 객체를 탐지하는 기능은 아닙니다.
- `책상`을 `책`으로 오인하지 않습니다. 부정·제외 명령(`사람 말고 의자`,
  `사람은 찾지 마`, `without person`)은 명시적으로 거절하며 기존 대상을 유지합니다.
- 인식 결과는 추정입니다. 실제 카메라·조명·모델별 정확도는 별도 측정해야 합니다.
- 분산 Coordinator/Worker 도구는 별도 명령으로 유지합니다.
  [분산 실행](docs/distributed/python_module_commands.md)을 참고하세요.

## 파일과 설정

- `src/odia/`: 앱, 장치 검색, 비전, 음성, Story, 분산 처리 코드
- `tests/`: 하위 시스템과 앱 흐름의 unittest 테스트
- `benchmarks/`: 성능·음성 정확도 측정
- `experiments/`: 제품 기본 실행 경로와 분리한 실험
- `docs/archive/`: 이전 구현의 학습 자료와 체크리스트

다운로드한 YOLO 모델과 Story 파일은 기본적으로 `~/.odia/`에 저장합니다.
`ODIA_DATA_DIR`로 위치를 바꿀 수 있습니다. UI 선택값은 Qt의 OS별 사용자 설정
저장소에 저장하며, 카메라는 저장된 이름/경로를 현재 장치 목록과 대조합니다.

Story는 선택한 이미지와 이벤트를 인증된 Codex CLI에 전달하는 선택 기능입니다.
CLI를 로컬에서 실행한다는 것이 모델 처리까지 오프라인이라는 뜻은 아닙니다.
[Story 동작과 데이터 흐름](docs/session-story-prototype.md)을 확인하세요.

## 개발 검사

```bash
uv run black --check src tests bootstrap/tools benchmarks experiments
uv run pyflakes src tests bootstrap/tools benchmarks experiments
QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -v
uv build
```

macOS 개발 환경과 CI 범위는 [개발 가이드](docs/development/architecture.md)에
있습니다. 자동 테스트의 합성 입력 검증과 실제 하드웨어 검증은
[검증 기록](docs/development/verification.md)에서 구분합니다.
