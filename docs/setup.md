# 설치와 실행

Python 3.11과 uv를 사용합니다. 저장소 루트에서 실행하세요.

## macOS / Linux

```bash
uv sync --locked
uv run python -m bootstrap.tools.download_models
uv run detect_obj
```

기존 자동 설치 진입점도 사용할 수 있습니다.

```bash
./bootstrap/setup.sh uv
```

자동 설치는 프로젝트 `.odia/` 아래에 Python 환경과 설치 도구를 둡니다.
애플리케이션 데이터(모델·Crop)는 `~/.odia/` 또는 `ODIA_DATA_DIR`에 둡니다.
Conda 설치 경로는 지원하지 않습니다. Linux에서 PortAudio 공유 라이브러리와
Qt/OpenGL 시스템 라이브러리가 필요할 수 있습니다. Ubuntu CI에서는
`libportaudio2 libegl1 libgl1`을 설치합니다.

## Windows PowerShell

```powershell
uv sync --locked
uv run python -m bootstrap.tools.download_models
uv run detect_obj
```

자동 설치는 `powershell -ExecutionPolicy Bypass -File .\bootstrap\setup.ps1 -Manager uv`입니다.
설치 스크립트 검사가 실제 Windows 카메라·오디오 성공을 의미하지는 않습니다.

## 첫 실행

앱에서 카메라를 선택합니다. 마이크는 선택 사항입니다. 카메라와 마이크 접근 권한은
OS 설정에서 이 앱을 실행한 Python/터미널에 허용합니다. 마이크 녹음은
Mic Resume을 누를 때 시작합니다. Whisper 모델이 없으면 첫 시작에 다운로드합니다.

가중치 파일이 없다는 오류가 표시되면 `uv run python -m bootstrap.tools.download_models`를
실행한 뒤 앱에서 다시 시작합니다. 장치 오류는 Camera Resume 또는 Settings에서
복구할 수 있습니다. Settings는 실행 자원 정리가 끝난 후 열립니다.

## 데이터 위치와 기존 설치 이관

기본 YOLO 위치는 `~/.odia/models/yolov8s-worldv2.pt`입니다. 이전의
`model_artifacts/vision/yolov8s-worldv2.pt`는 새 위치로 복사해 재사용할 수 있습니다.
이전 세션 파일은 자동으로 삭제하거나 이동하지 않습니다.

```bash
ODIA_DATA_DIR="$PWD/.odia/data" uv run detect_obj
```

다운로드 명령에도 동일한 `ODIA_DATA_DIR`을 지정해야 합니다.
PowerShell에서는 `$env:ODIA_DATA_DIR = "$PWD/.odia/data"`로 설정합니다.

## 선택적 원격 Story

기존 SSH 실행은 유지됩니다.

```bash
./bootstrap/setup.sh uv --codex-ssh codex-mac
```

인증과 전송 데이터는 [Story 설명](session-story-prototype.md)을 참고하세요.
