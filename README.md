<div align="center">

<h1><img src="docs/assets/odia-banner.svg" alt="ODIA — 한국어 음성과 텍스트로 탐지 대상을 선택하는 macOS 앱" width="100%" /></h1>

<br />

**찾고 싶은 대상을 말하면, 화면 속 탐지가 바뀝니다.**

한국어 음성·텍스트로 제어하는 로컬 객체 탐지.
설정부터 탐지, 중지와 재설정까지 하나의 macOS 앱에서.

<p>
  <a href="https://docs.python.org/3.11/"><img src="docs/assets/badges/python.svg" alt="Python 3.11" /></a>
  <a href="https://www.apple.com/macos/"><img src="docs/assets/badges/macos.svg" alt="macOS supported" /></a>
  <a href="https://doc.qt.io/qtforpython-6/"><img src="docs/assets/badges/pyside6.svg" alt="PySide6 6.11.1" /></a>
</p>
<p>
  <a href="https://github.com/ultralytics/ultralytics"><img src="docs/assets/badges/yolo-world.svg" alt="YOLO-World v2" /></a>
  <a href="https://github.com/openai/whisper"><img src="docs/assets/badges/whisper.svg" alt="Whisper speech recognition" /></a>
  <a href="https://pytorch.org/"><img src="docs/assets/badges/pytorch.svg" alt="PyTorch 2.13.0" /></a>
  <a href="https://docs.astral.sh/uv/"><img src="docs/assets/badges/uv.svg" alt="uv package manager" /></a>
</p>

[빠른 시작](#빠른-시작) · [앱 미리보기](#앱-미리보기) · [사용 방법](#사용-방법) · [개발 문서](#개발-문서) · [macOS CI ↗](https://github.com/snowflake-rider/detect_object_plus/actions/workflows/ci.yml?query=branch%3Amain) · [English](README.en.md)

</div>

---

## 하나의 창, 세 가지 흐름

| 선택하기 | 찾아보기 | 기록하기 |
| :--- | :--- | :--- |
| 카메라와 모델을 고르고 마지막 설정을 복원합니다. | 말하거나 입력해 탐지 대상을 바꿉니다. 마이크는 선택 사항입니다. | 탐지한 객체의 Crop을 모으고, 원할 때 Story로 연결합니다. |

**현재 지원·개발·CI 대상은 macOS입니다.** YOLO-World와 Whisper는 모델 다운로드 후
로컬에서 추론합니다. 선택 기능인 Story는 인증된 Codex CLI를 통해 이미지와 이벤트를 전달합니다.

## 빠른 시작

**준비물** — macOS · Python 3.11 · [uv](https://docs.astral.sh/uv/) · 카메라

```bash
git clone https://github.com/snowflake-rider/detect_object_plus.git odia
cd odia
uv sync --locked
uv run python -m bootstrap.tools.download_models
uv run detect_obj
```

앱에서 카메라와 모델을 선택한 뒤 **Start detection**을 누르세요.
마이크를 `Off`로 두면 텍스트만으로 사용할 수 있습니다.

> **먼저 화면만 둘러보고 싶다면**
>
> `uv run detect_obj --demo`
>
> 장치를 열지 않는 합성 영상 모드입니다. 실제 객체 탐지를 수행하지 않습니다.

<details>
<summary><strong>설치·권한·첫 모델 다운로드</strong></summary>

- 첫 모델 다운로드에는 인터넷이 필요합니다.
- 음성 입력은 **Mic Resume**을 누를 때 모델을 준비하고 녹음을 시작합니다.
- macOS에서 앱을 실행한 Python/터미널에 카메라·마이크 접근을 허용하세요.
- 자동 설치는 `./bootstrap/setup.sh uv`로 실행할 수 있습니다.
- 모델 경로 이관과 장치 오류 복구는 [설치 가이드](docs/setup.md)에 정리했습니다.

</details>

## 재현 가능한 데모

<img src="docs/assets/demo-walkthrough.gif" alt="실제 앱에서 정적 사진 탐지, 한국어 명령, 중지·재시작과 설정 복귀를 실행한 기록" width="100%" />

실제 YOLO와 Whisper 결과를 사용합니다. 사진 한 장의 반복 재생과 합성 음원 인식이며,
라이브 카메라·마이크 시연은 아닙니다. [설계 선택·측정 조건·재현 방법 →](docs/development/portfolio.md)

## 앱 미리보기

<details>
<summary><strong>장치 없이 보는 Simulation 화면</strong></summary>

<img src="docs/development/screenshots/runtime-simulation.png" alt="ODIA 합성 영상 데모. 카메라 영역, 활성 탐지 대상, 텍스트 입력과 Story Crop 패널이 한 창에 배치되어 있습니다." width="100%" />

<p align="center"><sub>실제 Qt 앱의 <strong>Simulation</strong> 화면입니다. 카메라 탐지 결과를 보여주는 사진은 아닙니다.</sub></p>

<details>
<summary><strong>장치·모델 설정 화면 보기</strong></summary>

<br />
<img src="docs/development/screenshots/setup.png" alt="카메라, 선택적 마이크, YOLO와 Whisper 모델을 고르는 ODIA 설정 화면. 테스트 장치 목록을 사용했습니다." width="100%" />

테스트 장치 목록으로 렌더링한 화면입니다. 저장한 장치를 찾을 수 없으면 현재 연결된 장치를 다시 선택합니다.

</details>

## 사용 방법

| 단계 | 할 일 | 앱의 동작 |
| :--- | :--- | :--- |
| **01 · 설정** | 카메라·모델, 선택적으로 마이크를 고릅니다. | 마지막 선택을 저장하고 연결된 장치와 대조합니다. |
| **02 · 탐지** | `사람과 자전거를 찾아줘` 또는 `person and bicycle`을 입력합니다. | 지원하는 객체명을 추출해 활성 탐지 클래스를 바꿉니다. |
| **03 · 일시 중지** | **Camera Pause** / **Mic Pause**를 누릅니다. | 현재 작업을 정리한 뒤 다시 시작할 수 있습니다. |
| **04 · 재설정** | **Settings**를 누릅니다. | 실행 자원을 정리한 다음 같은 창의 설정 화면으로 돌아갑니다. |
| **05 · Story** | 탐지한 Crop을 선택하고 **Story**를 누릅니다. | 선택한 이미지와 이벤트로 짧은 이야기를 요청합니다. |

정리 중에는 `Stopping…`을 표시하며 창의 이벤트 처리를 계속합니다.
카메라 접근이 실패하면 macOS 권한과 다른 앱의 사용 여부를 확인한 뒤 재시도하세요.

### 명령은 어떻게 해석하나요?

| 입력 | 처리 |
| :--- | :--- |
| `사람과 자전거를 찾아줘` | `person`, `bicycle`을 선택합니다. |
| `person and bicycle` | 영어 클래스명으로도 같은 대상을 선택합니다. |
| `책상` | 부분문자열인 `책`으로 잘못 선택하지 않습니다. |
| `사람 말고 의자` · `사람은 찾지 마` · `without person` | 부정·제외 명령을 거절하고 기존 대상을 유지합니다. |

지원 객체는 [한국어 사전](src/odia/speech/korean_class_names.json)과
[영어 클래스](src/odia/speech/class_names.json)에 정의돼 있습니다.
임의의 문장 의미 전체를 이해하거나 모든 종류의 객체를 탐지하는 기능은 아닙니다.

## 로컬 추론과 데이터

```text
음성 또는 텍스트 → 객체명 해석 → 탐지 대상 변경 → YOLO-World
                                                    ↓
                                              영상 · 객체 Crop
                                                    ↓ 선택 시
                                               Codex Story
```

| 항목 | 저장·처리 위치 |
| :--- | :--- |
| 객체 탐지 · 음성 인식 | 모델 다운로드 후 로컬에서 실행 |
| YOLO 모델 · Story 파일 | 기본 `~/.odia/` · `ODIA_DATA_DIR`로 변경 가능 |
| 장치·모델 선택값 | Qt의 macOS 사용자 설정 저장소 |
| 선택적 Story | 선택한 이미지·이벤트를 인증된 Codex CLI에 전달 |

Codex CLI를 로컬에서 실행한다는 것이 Story 모델 처리까지 오프라인이라는 뜻은 아닙니다.
자세한 전송·저장 흐름은 [Story 문서](docs/session-story-prototype.md)를 참고하세요.

### 검증 상태

자동 테스트는 앱 전환, 자원 정리, 명령 해석, 모델 경계와 저장·통신 동작을 검사합니다.
CI는 macOS에서 정적 검사·테스트·패키지 빌드를 실행합니다.

실제 YOLO 모델의 **Apple MPS 정적 장면 추론**과 합성 한국어 음원의 Whisper 인식을
측정했습니다. 실제 카메라 프레임도 수신했지만, 사람이 말한 마이크 입력의 종단 간
성공은 현재 검증 환경에서 **미확인**입니다.
실제 장면의 정확도와 성능은 카메라·조명·모델에 따라 별도로 측정해야 합니다.

[검증 결과와 측정 조건 →](docs/development/verification.md)

## 개발 문서

| 문서 | 내용 |
| :--- | :--- |
| [설치와 실행](docs/setup.md) | macOS 환경 준비, 권한, 모델과 데이터 위치 |
| [구조와 개발 규칙](docs/development/architecture.md) | 모듈 책임, 작업 수명, 코드 스타일 |
| [포트폴리오 사례](docs/development/portfolio.md) | 실행 데모, 설계 이유와 재현 가능한 측정 |
| [유지보수 기준](docs/development/cleanup.md) | 삭제·통합·보존 기록과 변경 규칙 |
| [검증 기록](docs/development/verification.md) | 자동 검사·합성 입력·실기기 증거 구분 |
| [Story](docs/session-story-prototype.md) | Crop 선택, Codex 요청과 데이터 흐름 |
| [분산 실행](docs/distributed/python_module_commands.md) | 별도 Coordinator·Worker 명령 |
| [문서 모음](docs/index.md) | 전체 문서와 이전 구조의 학습 자료 |

<details>
<summary><strong>프로젝트 구조</strong></summary>

```text
src/odia/
├── desktop/       앱 화면 · 설정 · 작업 연결
├── devices/       장치 검색 · 선택값
├── models/        모델 로딩 · 추론 · 장치 선택
├── speech/        오디오 처리 · 객체 명령 해석
├── story/         Crop · 이벤트 · 이야기 생성
├── distributed/   분산 통신 · 실행
└── resources/     기본 설정 · 패키지 자료

tests/             자동 테스트
tools/             공통 품질 검사 · 실제 장치 확인
benchmarks/        반복 가능한 성능 측정 · 데모 기록
experiments/       기본 실행과 분리한 실험
docs/archive/      이전 구현의 학습 자료
```

</details>

<details>
<summary><strong>개발 검사 실행</strong></summary>

```bash
uv run python tools/check.py
QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -v
uv build
```

</details>

---

<p align="center"><sub>ODIA · Voice to vision on macOS.</sub></p>
