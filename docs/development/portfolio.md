# 한국어 명령에서 실시간 탐지까지

ODIA는 macOS에서 한국어 음성·텍스트 명령을 탐지 대상으로 연결하는 로컬 AI 앱입니다.
이 포트폴리오의 중심은 모델 학습 성과보다 **모델·장치·UI의 통합과 검증 가능한 동작**입니다.

## 데모

![설정, 정적 장면 탐지, 한국어 명령, 중지와 재설정](../assets/demo-walkthrough.gif)

이 GIF는 실제 앱의 컨트롤을 자동으로 조작해 기록했습니다. 영상 입력은 Ultralytics가
배포하는 `bus.jpg` 한 장의 반복 재생이며, YOLO는 실제 모델입니다. 음성 명령은 macOS
Yuna 음성으로 합성한 파일을 실제 Whisper base로 인식한 결과를 재생했습니다.
라이브 카메라·사람이 말한 마이크 입력·Story 외부 요청은 이 데모에 포함하지 않습니다.

## 설명할 수 있는 설계 선택

| 문제 | 구현 | 증거 |
| --- | --- | --- |
| 추론 중 창이 멈추거나 종료 시 스레드가 삭제됨 | UI와 worker 분리, 종료 요청 후 자원 해제 완료까지 소유권 유지 | application·whisper_lifecycle·controller_boundaries 테스트 |
| 오래된 음성 명령이 뒤늦게 실행됨 | 대기 명령은 최신 한 건으로 교체, 재시작 시 마지막 목표 복원 | camera_video 테스트, command_backlog 실험 |
| 대상 변경마다 텍스트 모델을 다시 실행함 | 클래스 임베딩 캐시 후 필요한 행만 조합 | 실제 모델의 캐시/재인코딩 측정 |
| 한국어 부분 문자열이 다른 객체로 해석됨 | 지원 사전과 명령 문법, 중복·중첩 처리, 미지원 부정 명령 거부 | command_regressions 테스트 |
| Story 생성 중 입력이 변경됨 | 생성 완료 신호를 처리할 때까지 crop·instruction 기록 동결 | controller_boundaries 테스트 |
| 유지보수 시 큰 창 클래스 전체를 수정함 | View·RuntimeSession·StoryController의 책임 분리 | architecture.md, cleanup.md |

## 재현 명령

저장소 루트에서 실행합니다. JSON은 환경·소스 revision·입력 해시·측정 조건을 기록합니다.
벤치마크 원시 표본을 보존하며, 결과는 한 기기와 한 입력에 대한 관찰입니다.

```bash
# 모델이나 실제 장치 없이 파서·프레임 변환·명령 대기 정책 확인
QT_QPA_PLATFORM=offscreen uv run python -m benchmarks.evaluate \
  --output /tmp/odia-pipeline.json

# 배포된 정적 사진으로 실제 모델 측정. 첫 비교는 CLIP 다운로드가 필요할 수 있음
QT_QPA_PLATFORM=offscreen uv run python -m benchmarks.evaluate \
  --vision --compare-cache --repetitions 10 \
  --image .venv/lib/python3.11/site-packages/ultralytics/assets/bus.jpg \
  --output /tmp/odia-vision.json

# 같은 한국어 음원을 여러 번 인식. 합성 음원은 실제 사용자 음성 평가와 구분
say -v Yuna -r 155 -o /tmp/odia-korean-command.aiff '사람과 버스를 찾아줘'
uv run python -m benchmarks.speech \
  --audio /tmp/odia-korean-command.aiff --reference '사람과 버스를 찾아줘' \
  --models base --repeat 3 --output /tmp/odia-speech.json

# ffmpeg가 설치된 macOS에서 UI 데모 재생·기록
QT_QPA_PLATFORM=offscreen uv run python -m benchmarks.walkthrough \
  --image .venv/lib/python3.11/site-packages/ultralytics/assets/bus.jpg \
  --speech-report /tmp/odia-speech.json \
  --output /tmp/odia-demo.gif --report /tmp/odia-demo.json
```

버스 사진 출처: 설치한 Ultralytics 패키지의 assets/bus.jpg
([상류 파일](https://github.com/ultralytics/ultralytics/blob/main/ultralytics/assets/bus.jpg)).
사진을 별도 데이터셋이나 자체 수집 자료로 주장하지 않습니다.

## 결과 읽는 방법

[실제 모델 측정 JSON](../evidence/portfolio-benchmark.json),
[음성 fixture 측정 JSON](../evidence/speech-fixture.json),
[데모 실행 기록](../evidence/demo-walkthrough.json)을 함께 확인합니다.

- 로딩과 첫 추론은 반복 추론에서 분리합니다. 캐시 생성과 텍스트 인코더 초기화도 별도입니다.
- 캐시 비교는 같은 순서의 클래스와 같은 로드된 모델을 사용합니다. MPS 작업을 동기화합니다.
- latest/FIFO 비교는 처리 의미가 다릅니다. 입력 30건을 모두 보존하는 FIFO와 마지막 1건을
  적용하는 정책을 비교하며, 이를 같은 작업을 30배 빠르게 실행했다는 주장으로 사용하지 않습니다.
- 사진 한 장의 탐지와 합성 음원 한 문장의 CER은 일반적인 정확도 평가가 아닙니다.
- FPS, 사용자 발화 종료부터 화면 반영까지의 전체 지연, 실제 환경의 음성 정확도는 별도 실기기 평가 대상입니다.

## 실제 장치 검증

```bash
uv run python tools/check_hardware.py --output /tmp/odia-hardware.json
uv run detect_obj
```

장치 검사는 선택한 카메라의 프레임 3회와 마이크 1초 신호 수준만 검사합니다. 원본 미디어는
저장하지 않습니다. 조용한 환경에서 무음 결과가 나왔다고 곧바로 장치 고장으로 해석하지 않습니다.
카메라·마이크 번호를 지정하려면 `--camera INDEX --microphone INDEX`를 사용합니다.

직접 시연 시에는 다음을 기록합니다.

1. 기기, macOS, 모델, 입력 해상도, 마이크와 조명 조건.
2. `사람을 찾아줘` → `컵을 찾아줘`처럼 실제 장면의 대상 변경과 잘못 인식한 사례.
3. 발화 종료부터 목표 반영까지의 지연. 모델 추론 시간과 구분.
4. 마이크 없이 텍스트 입력, 카메라 중지·재시작, 추론 중 설정 복귀·종료.
5. 충분한 서로 다른 음성·장면에서의 성공/실패 수와 기준. 성공 사례만 선택하지 않기.

현재 장치 접근 결과는 [hardware-check.json](../evidence/hardware-check.json)에 기록합니다.
사람이 말한 마이크 입력의 종단 간 데모는 아직 확인되지 않았습니다.

## 기능 범위

- 핵심: macOS 단일 창, 한국어·영어 텍스트/음성 명령, 로컬 YOLO·Whisper, 장치 수명 관리.
- 선택 기능: Story. 사용자 요청으로만 외부 처리하며 별도 생성 책임을 갖습니다.
- 실험: 분산 실행과 multimodal 실험. 실행 방법·제약을 별도로 유지합니다.

새 기능은 이 중심을 더 잘 설명하거나 검증할 때 추가합니다. 모델 수나 배지 수보다
설계 선택의 이유와 반복 가능한 증거를 먼저 갱신합니다.

생성 중 들어온 명령은 최신 한 건을 보관했다가 완료 시 기록에 반영합니다.
따라서 생성 이후의 Crop 선택은 마지막 탐지 목표와 다시 일치합니다.
