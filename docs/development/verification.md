# 통합 앱 재정비 검증

검증일: 2026-09-05. 기준 커밋: `4ffbd2f06d7e03e2b53e1c2b8bb5fd7207d85bf3`.
환경: macOS Apple Silicon, Python 3.11.15, uv lock 환경.

## 변경과 확인 범위

| 항목 | 결과 |
| --- | --- |
| 앱 통합 | 설정 → 탐지 → 자원 정리 → 재설정을 한 PySide6 창에서 수행. 기본 실행에 TUI 없음 |
| 설정 복원 | 장치 인덱스 변경, 저장한 장치 부재, 마이크 Off, 장치 검색 실패·재시도 검증 |
| 명령 처리 | 한국어 부분문자열 오인, 부정·제외, 중복, 순서, 잘못된 입력 검증 |
| 작업 수명 | 모델 로딩 중 중지, 전사·Story·정리 중 종료, 장치 검색 중 종료, 해제 후 재시작 검증 |
| 동시 명령 | 모델 최초 로딩·재시작 중 새 명령이 이전 명령에 덮어써지지 않음. 이전 구현으로 되돌리면 회귀 테스트 실패 확인 |
| 기존 기능 | 프레임 변환, 탐지 표시, VAD, Crop·Story, 분산 통신·스케줄러 테스트 유지 |
| 정적 검사 | Black·pyflakes·git diff whitespace 검사 통과 |
| 배포 자료 | wheel/sdist 빌드 및 별도 가상환경 wheel 설치 성공. 작업 디렉터리 밖에서 import·리소스·실행 도움말 확인 |

실행 전 기준 테스트는 **115개 통과**했습니다. 재정비 후에는 **134개 중 133개
통과, Windows 전용 PowerShell 테스트 1개 건너뜀**입니다. 제거한 TUI·Classic
진입점 테스트를 새 앱 흐름 검사로 대체했으므로 테스트 개수만으로 커버리지
증가율을 계산하지 않습니다. 최종 macOS 전체 테스트 소요 시간은 약 5.45초입니다.

[CI](../../.github/workflows/ci.yml)는 Linux·macOS·Windows에서 같은 포맷·정적 검사·
테스트·패키지 빌드를 실행하도록 구성했습니다. Unix 셸 테스트와 Windows
PowerShell 테스트는 해당 OS에서만 실행합니다. 이번 로컬 작업에서 원격 CI나
Linux·Windows의 실제 장치 동작을 실행한 것으로 간주하지 않습니다.

## 화면 확인

실제 Qt 위젯을 offscreen 플랫폼에서 렌더링하고 아래 캡처를 육안 검토했습니다.
설정 화면은 테스트 장치 목록, 런타임은 `--demo` 합성 영상입니다.
이 캡처는 실제 카메라 탐지 성공의 증거가 아닙니다.

![통합 앱 설정 화면](screenshots/setup.png)

![Simulation 표시가 있는 런타임](screenshots/runtime-simulation.png)

## 실제 모델과 장치

- 장치 탐색은 MacBook Air 카메라와 마이크를 포함한 목록을 반환했습니다.
- 실제 YOLO-World v2 Small 가중치를 다운로드하고 Apple MPS에서 로드했습니다.
  검은색 640×480 합성 프레임 4회 추론이 완료됐으며, 출력 크기를 유지하고
  탐지 0개를 반환했습니다. 실제 장면 정확도 검증은 아닙니다.
- 모델 준비 약 4.10초, 최초 추론 약 9,905ms, 이후 3회 약 35–37ms였습니다.
  표본이 작고 최초 초기화 비용이 포함됩니다. 실제 카메라 FPS로 해석하지 않습니다.
- MacBook Air 카메라는 열림 상태를 반환했지만 앱의 프레임 읽기에 실패했습니다.
  OpenCV를 직접 사용한 독립 확인에서도 8회 모두 프레임을 받지 못했습니다.
  원인이 권한·장치 점유·실행 환경 중 무엇인지는 확인되지 않았습니다.
- 마이크 API는 16kHz·1초·1채널 배열을 반환했지만 모든 값이 0이었습니다.
  실제 음성 획득과 Whisper 종단 간 인식 성공은 **미확인**입니다.
- 실제 개인 이미지를 Codex로 전송하는 Story 실행은 하지 않았습니다.
  저장·선택·요청 구성·응답·오류·종료 처리는 주입한 테스트 경계로 확인했습니다.

## 작은 처리 경로의 비교

같은 컴퓨터에서 같은 문장으로 1,000회 호출했습니다. 프레임 변환은 기준 커밋의
함수와 현재 함수를 동일한 640×480 합성 배열로 각각 1,000회 실행했습니다.
단일 측정의 OS 잡음이 있으므로 전체 앱 성능이나 정확도 개선율을 주장하지 않습니다.

| 경로 | 변경 전 median / p95 | 변경 후 median / p95 |
| --- | --- | --- |
| `사람과 자전거를 찾아줘` 해석 | 0.0679 / 0.0734ms | 0.0379 / 0.0390ms |
| 합성 프레임 → QImage | 0.0124 / 0.0138ms | 0.0123 / 0.0142ms |

현재 경로는 다음 명령으로 다시 측정할 수 있습니다.

```bash
QT_QPA_PLATFORM=offscreen uv run python -m benchmarks.pipeline
```

## 재현 명령과 남은 실기기 확인

```bash
uv sync --locked
uv run black --check src tests bootstrap/tools benchmarks experiments
uv run pyflakes src tests bootstrap/tools benchmarks experiments
QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -v
uv build
uv run detect_obj --demo
uv run detect_obj
```

실제 사용 환경에서 카메라 프레임과 음성이 들어오는 상태로 `사람과 자전거를 찾아줘`
입력 → 대상 변경 → Camera/Mic Pause·Resume → Settings → 재시작 → 종료를
확인해야 합니다. 이 하드웨어 검증은 자동 테스트 통과와 별도입니다.

느린 네이티브 모델 호출에는 강제 종료를 사용하지 않습니다. 창은 이벤트를 계속
처리하지만 자원이 해제될 때까지 Stopping 상태가 유지될 수 있습니다.
