# 실행 증거

| 파일 | 의미 |
| --- | --- |
| portfolio-benchmark.json | 실제 모델·정적 사진의 단계별 시간, 클래스 캐시 비교, 명령 burst 처리 의미 |
| speech-fixture.json | macOS Yuna 합성 음원을 실제 Whisper base로 인식한 결과 |
| demo-walkthrough.json | 실제 UI 컨트롤을 조작한 단계와 프레임 수; 사진 반복 재생·기록된 전사 입력 |
| hardware-check.json | 실제 카메라·마이크 입력 가용성. 원본 미디어는 저장하지 않음 |

전체 지연·라이브 FPS·일반적인 모델 정확도를 이 자료로 주장하지 않습니다.
벤치마크 재현법과 각 결과의 한계는 [포트폴리오 사례](../development/portfolio.md)를 참고합니다.
JSON의 source_tree_sha256은 src/benchmarks/tools의 Python 파일 이름과 내용으로 계산합니다.
실행 시 소스가 수정되지 않아도 문서와 측정 파일이 변경되어 dirty=true가 기록될 수 있습니다.
