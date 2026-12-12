"""보고서의 해석을 검증하는 보조 실험.

  (A) 정확한 이론값: 블록의 모든 오류 패턴(2^n개)을 실제 decode()에 넣어 계산
  (B) 속도: 입력 크기별 시간, 파이썬 루프 복호기 vs 벡터화 복호기
  (C) 메모리: encode/decode 중 최대 할당량(tracemalloc)

실행: python verify_analysis.py   (먼저 run_experiment.py를 실행해 둘 것)
"""
import time
import tracemalloc

import numpy as np
import pandas as pd

from ecc_algorithms import RepetitionCode, HammingCode74, Parity2DCode
from noise_channel import inject_bit_flip_noise


class HammingVectorized(HammingCode74):
    def decode(self, noisy_bits):
        blocks = noisy_bits.reshape(-1, 7).copy()
        s = (self.H @ blocks.T) % 2
        pos = s[0] * 1 + s[1] * 2 + s[2] * 4
        rows = np.nonzero(pos)[0]
        blocks[rows, pos[rows] - 1] ^= 1  # 파이썬 for 루프 제거
        return blocks[:, [2, 4, 5, 6]].reshape(-1).astype(np.int8)


class Parity2DVectorized(Parity2DCode):
    def decode(self, noisy_bits):
        grids = noisy_bits.reshape(-1, 4, 4).copy()
        row_err = (np.sum(grids[:, :3, :3], axis=2) % 2) != grids[:, :3, 3]
        col_err = (np.sum(grids[:, :3, :3], axis=1) % 2) != grids[:, 3, :3]
        idx = np.nonzero((row_err.sum(axis=1) == 1) & (col_err.sum(axis=1) == 1))[0]
        grids[idx, row_err[idx].argmax(axis=1), col_err[idx].argmax(axis=1)] ^= 1
        return grids[:, :3, :3].reshape(-1).astype(np.int8)


CODES = [(RepetitionCode(), 3, 1), (HammingCode74(), 7, 4), (Parity2DCode(), 16, 9)]


def theory():
    """선형 부호이므로 전부 0인 부호어에 오류 패턴을 더한 것만 보면 된다."""
    rows, patterns_info = [], []
    df = pd.read_csv("results/experiment_results.csv", encoding="utf-8-sig")
    for algo, n, k in CODES:
        pat = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(np.int8)
        out = algo.decode(pat.reshape(-1)).reshape(-1, k)
        weight = pat.sum(axis=1)
        wrong = out.sum(axis=1)
        for w in (1, 2):
            sel = weight == w
            patterns_info.append((algo.name, w, int(sel.sum()), int((wrong[sel] == 0).sum())))
        for r in df[df.Algorithm == algo.name].itertuples():
            p = r.Noise_Rate_Pct / 100
            prob = p ** weight * (1 - p) ** (n - weight)
            block_ok = prob[wrong == 0].sum()
            frame_ok = block_ok ** (r.Data_Size_Bits // k)
            rows.append((algo.name, r.Data_Size_Bits, r.Noise_Rate_Pct,
                         100 * (1 - (prob * wrong).sum() / k), r.Bit_Accuracy_Pct,
                         100 * block_ok, 100 * frame_ok, r.Perfect_Recovery_Rate_Pct))
    cols = ["Algorithm", "N", "p_pct", "Theory_Bit_Acc", "Measured_Bit_Acc",
            "Theory_Block_OK", "Theory_Frame_OK", "Measured_Frame_OK"]
    pd.DataFrame(rows, columns=cols).to_csv("results/theory_check.csv", index=False)
    pd.DataFrame(patterns_info, columns=["Algorithm", "Errors", "Patterns", "Data_Correct"]
                 ).to_csv("results/error_patterns.csv", index=False)


def median_ms(fn, arg, repeats):
    fn(arg)  # 워밍업
    ts = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn(arg)
        ts.append((time.perf_counter() - t0) * 1000)
    return float(np.median(ts))


def speed():
    variants = [("Repetition (3,1)", "vectorized", RepetitionCode()),
                ("Hamming (7,4)", "loop", HammingCode74()),
                ("Hamming (7,4)", "vectorized", HammingVectorized()),
                ("2D Parity (16,9)", "loop", Parity2DCode()),
                ("2D Parity (16,9)", "vectorized", Parity2DVectorized())]
    sizes = [36, 360, 3600, 36000, 360000]
    cases = [(n, 5) for n in sizes] + [(36000, p) for p in (1, 10, 15)]
    samples = {}
    for _ in range(5):  # 5라운드를 번갈아 돌려 일시적인 잡음의 영향을 줄인다
        for name, kind, algo in variants:
            for n, p in cases:
                rng = np.random.default_rng(7)
                bits = rng.integers(0, 2, size=n, dtype=np.int8)
                noisy = inject_bit_flip_noise(algo.encode(bits), p / 100, rng)
                if kind == "vectorized" and name != "Repetition (3,1)":
                    base = HammingCode74() if "Hamming" in name else Parity2DCode()
                    assert np.array_equal(algo.decode(noisy), base.decode(noisy))
                reps = 9 if n >= 360000 else 41
                samples.setdefault((name, kind, n, p), []).append(
                    (median_ms(algo.encode, bits, reps), median_ms(algo.decode, noisy, reps)))
    rows = [key + tuple(np.median(np.array(v), axis=0)) for key, v in samples.items()]
    pd.DataFrame(rows, columns=["Algorithm", "Decoder", "N", "p_pct", "Encode_ms", "Decode_ms"]
                 ).to_csv("results/speed_check.csv", index=False)


def memory():
    rows = []
    rng = np.random.default_rng(7)
    bits = rng.integers(0, 2, size=36000, dtype=np.int8)
    for algo, n, k in CODES:
        noisy = inject_bit_flip_noise(algo.encode(bits), 0.05, rng)
        peaks = []
        for fn, arg in ((algo.encode, bits), (algo.decode, noisy)):
            tracemalloc.start()
            fn(arg)
            peaks.append(tracemalloc.get_traced_memory()[1] / 1024)
            tracemalloc.stop()
        rows.append((algo.name, noisy.size, peaks[0], peaks[1]))
    pd.DataFrame(rows, columns=["Algorithm", "Encoded_Bytes", "Encode_Peak_KiB", "Decode_Peak_KiB"]
                 ).to_csv("results/memory_check.csv", index=False)


if __name__ == "__main__":
    theory()
    speed()
    memory()
    print("results/ 폴더에 theory_check, error_patterns, speed_check, memory_check CSV 저장 완료")
