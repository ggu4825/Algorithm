import os
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from ecc_algorithms import RepetitionCode, HammingCode74, Parity2DCode
from noise_channel import generate_random_bits, inject_bit_flip_noise


def run_benchmark():
    # 실험 통제 변수 설정
    data_sizes = [3600, 10800, 18000, 36000]  # 36의 배수 (3,600 ~ 36,000 bits)
    noise_rates = np.round(np.arange(0.01, 0.155, 0.01), 2)  # 1% ~ 15% (0.01 단위)
    n_trials = 100  # 조건별 100회 독립 실행

    algorithms = [
        RepetitionCode(),
        HammingCode74(),
        Parity2DCode()
    ]

    results = []
    rng = np.random.default_rng(seed=2026)

    print("=== 양자 노이즈 환경 오류 정정 알고리즘(ECC) 성능 비교 시뮬레이션 시작 ===")

    for n_bits in data_sizes:
        # 데이터 크기에 따른 공간 오버헤드 및 기준 속도 측정용 데이터
        base_data = generate_random_bits(n_bits, seed=42)

        for algo in algorithms:
            # 공간 효율성(오버헤드) 계산
            sample_encoded = algo.encode(base_data)
            overhead_pct = (len(sample_encoded) / len(base_data)) * 100.0

            for p in noise_rates:
                perfect_recoveries = 0
                bit_accuracies = []
                total_encode_ms = 0.0
                total_decode_ms = 0.0

                for trial in range(n_trials):
                    # 1. 데이터 생성
                    original_bits = rng.integers(0, 2, size=n_bits, dtype=np.int8)

                    # 2. 부호화 (Encode) 및 시간 측정
                    t0 = time.perf_counter()
                    encoded_bits = algo.encode(original_bits)
                    t1 = time.perf_counter()

                    # 3. 양자 노이즈 주입 (Bit-Flip)
                    noisy_bits = inject_bit_flip_noise(encoded_bits, p, rng)

                    # 4. 복호화 (Decode) 및 시간 측정
                    t2 = time.perf_counter()
                    decoded_bits = algo.decode(noisy_bits)
                    t3 = time.perf_counter()

                    total_encode_ms += (t1 - t0) * 1000.0
                    total_decode_ms += (t3 - t2) * 1000.0

                    # 5. 복구 성공 여부 확인
                    if np.array_equal(original_bits, decoded_bits):
                        perfect_recoveries += 1

                    bit_acc = np.mean(original_bits == decoded_bits) * 100.0
                    bit_accuracies.append(bit_acc)

                recovery_rate = (perfect_recoveries / n_trials) * 100.0
                avg_bit_acc = np.mean(bit_accuracies)
                avg_encode_ms = total_encode_ms / n_trials
                avg_decode_ms = total_decode_ms / n_trials
                avg_total_ms = avg_encode_ms + avg_decode_ms

                results.append({
                    "Algorithm": algo.name,
                    "Data_Size_Bits": n_bits,
                    "Noise_Rate_Pct": round(p * 100, 1),
                    "Space_Overhead_Pct": round(overhead_pct, 2),
                    "Perfect_Recovery_Rate_Pct": round(recovery_rate, 2),
                    "Bit_Accuracy_Pct": round(avg_bit_acc, 4),
                    "Encode_Time_ms": round(avg_encode_ms, 4),
                    "Decode_Time_ms": round(avg_decode_ms, 4),
                    "Total_Time_ms": round(avg_total_ms, 4)
                })

        print(f"[완료] 데이터 크기 {n_bits:,} bits 실험 종료")

    # 결과 저장
    os.makedirs("results", exist_ok=True)
    df = pd.DataFrame(results)
    csv_path = os.path.join("results", "experiment_results.csv")
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"\n실험 데이터가 '{csv_path}'에 저장되었습니다.")

    # 보고서용 그래프 생성
    plot_results(df)


def plot_results(df: pd.DataFrame):
    """최종 보고서 첨부용 그래프 2종 생성 (복구율 추이 및 실행 시간 비교)"""
    plt.rcParams["axes.unicode_minus"] = False

    # 그래프 1: 노이즈 주입율(1%~15%)에 따른 복구율 변화 (데이터 크기 3,600 bits 및 36,000 bits 비교)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    target_sizes = [3600, 36000]

    for idx, size in enumerate(target_sizes):
        ax = axes[idx]
        sub_df = df[df["Data_Size_Bits"] == size]
        for algo_name, group in sub_df.groupby("Algorithm"):
            ax.plot(
                group["Noise_Rate_Pct"],
                group["Perfect_Recovery_Rate_Pct"],
                marker="o",
                linewidth=2,
                label=f"{algo_name} (100% Frame Recovery)"
            )
            ax.plot(
                group["Noise_Rate_Pct"],
                group["Bit_Accuracy_Pct"],
                linestyle="--",
                alpha=0.6,
                label=f"{algo_name} (Bit Accuracy)"
            )
        ax.set_title(f"Recovery Rate vs. Noise Rate ({size:,} bits)")
        ax.set_xlabel("Bit-Flip Noise Rate (%)")
        ax.set_ylabel("Rate / Accuracy (%)")
        ax.grid(True, linestyle=":", alpha=0.7)
        ax.legend(fontsize=8)

    plt.tight_layout()
    plt.savefig(os.path.join("results", "recovery_rate_plot.png"), dpi=300)
    plt.close()

    # 그래프 2: 데이터 크기별 평균 총 실행 시간(Encode + Decode, ms) 비교
    plt.figure(figsize=(8, 5))
    time_summary = df.groupby(["Algorithm", "Data_Size_Bits"])["Total_Time_ms"].mean().reset_index()

    for algo_name, group in time_summary.groupby("Algorithm"):
        plt.plot(
            group["Data_Size_Bits"],
            group["Total_Time_ms"],
            marker="s",
            linewidth=2,
            label=algo_name
        )

    plt.title("Average Total Execution Time (Encode + Decode) by Data Size")
    plt.xlabel("Input Data Size (bits)")
    plt.ylabel("Execution Time (ms)")
    plt.xticks([3600, 10800, 18000, 36000])
    plt.grid(True, linestyle=":", alpha=0.7)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join("results", "execution_time_plot.png"), dpi=300)
    plt.close()

    print("그래프 이미지가 'results/recovery_rate_plot.png' 및 'results/execution_time_plot.png'에 저장되었습니다.")


if __name__ == "__main__":
    run_benchmark()
