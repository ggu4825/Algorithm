# 양자 노이즈 환경의 오류 정정 알고리즘(ECC) 성능 비교

연세대학교 2026학년도 2학기 **고급알고리즘** 개인 프로젝트 저장소입니다.
양자 비트 플립(Bit-Flip) 노이즈 환경에서 대표적인 고전 오류 정정 부호 3가지의 복구 성능, 실행 시간, 공간 오버헤드를 실험적으로 비교합니다.

## 1. 비교 알고리즘 (3종)
1. **3중 반복 부호 (3-Bit Repetition Code)**: 1비트를 3비트로 복제 후 다수결(Majority Vote) 복구 (공간 오버헤드 300%)
2. **(7,4) 해밍 부호 (Hamming(7,4) Code)**: 4비트 데이터 + 3비트 패리티의 증후군(Syndrome) 연산 복구 (공간 오버헤드 175%)
3. **2차원 패리티 부호 (2D Parity Code, 3x3 -> 4x4)**: 행·열 패리티 교차점 기반 오류 탐지 및 복구 (공간 오버헤드 177.8%)

## 2. 실행 환경 및 설치 방법
- Python 3.9 이상 권장
- 필수 패키지 설치:
```bash
pip install -r requirements.txt
```

## 3. 실행 방법

저장소 루트가 아니라 **`individualProject` 폴더**에서 실행합니다.

```bash
git clone https://github.com/ggu4825/Algorithm.git
cd Algorithm/individualProject
pip install -r requirements.txt

PYTHONPATH=src python3 src/run_experiment.py     # 1) 본 실험 (먼저 실행)
PYTHONPATH=src python3 src/verify_analysis.py    # 2) 보조 실험 (이론값, 속도, 메모리)
PYTHONPATH=src python3 src/make_figures.py       # 3) 보고서의 그림 3~5 재생성
```

Windows PowerShell에서는 `$env:PYTHONPATH="src"; python src/run_experiment.py` 형태로 실행합니다.

## 4. 결과 파일 (`results/`)

| 파일 | 내용 | 만드는 명령 |
|---|---|---|
| `experiment_results.csv` | 본 실험 전체(180개 조건) | 1) |
| `recovery_rate_plot.png` | 그림 1 (복구율, 비트 정확도) | 1) |
| `execution_time_plot.png` | 그림 2 (실행 시간) | 1) |
| `theory_check.csv`, `error_patterns.csv` | 이론값, 오류 패턴 전수 계산 | 2) |
| `speed_check.csv` | 입력 크기별 속도, 벡터화 복호기 비교 | 2) |
| `memory_check.csv` | 부호화·복호화 메모리 | 2) |
| `fig3_theory.png`, `fig4_loops.png`, `fig5_scaling.png` | 그림 3~5 | 3) |

- 같은 시드(2026)를 쓰므로 비트 정확도와 완벽 복구율은 항상 같게 나옵니다.
- 실행 시간과 메모리 값은 환경에 따라 달라집니다. 보고서의 값은 Docker 컨테이너(Linux, AMD EPYC 7763, 2 vCPU), Python 3.13.5, NumPy 2.2.4, pandas 2.2.3에서 잰 것입니다.

## 5. 폴더 구조

```
individualProject/
├─ src/
│  ├─ ecc_algorithms.py    # 세 부호의 encode/decode 구현
│  ├─ noise_channel.py     # 비트 플립 노이즈 채널
│  ├─ run_experiment.py    # 본 실험
│  ├─ verify_analysis.py   # 보조 실험
│  └─ make_figures.py      # 그림 3~5
├─ results/                # 실험 결과 (CSV, 그림)
├─ requirements.txt
└─ README.md
```
