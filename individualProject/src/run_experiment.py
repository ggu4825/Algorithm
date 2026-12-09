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
        base_data = generate_random_bits(n_bits, seed=42)

        for algo in algorithms:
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

    os.makedirs("results", exist_ok=True)
    df = pd.DataFrame(results)
    csv_path = os.path.join("results", "experiment_results.csv")
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"\n실험 데이터가 '{csv_path}'에 저장되었습니다.")

    plot_results(df)


def plot_results(df: pd.DataFrame):
    """최종 보고서 첨부용 고해상도 그래프 2종 생성 (복구율/비트정확도 분리 및 실행 시간 분석)"""
    plt.rcParams["axes.unicode_minus"] = False

    colors = {
        "Repetition (3,1)": "#1f77b4",
        "Hamming (7,4)": "#ff7f0e",
        "2D Parity (16,9)": "#2ca02c"
    }
    markers = {
        "Repetition (3,1)": "o",
        "Hamming (7,4)": "s",
        "2D Parity (16,9)": "^"
    }

    # ---------------------------------------------------------
    # 그래프 1: 2x2 레이아웃 (상단: 프레임 완벽 복구율 / 하단: 비트 정확도 확대)
    # ---------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    target_sizes = [3600, 36000]

    for col_idx, size in enumerate(target_sizes):
        sub_df = df[df["Data_Size_Bits"] == size]

        # [상단] 100% Frame Recovery Rate
        ax_top = axes[0, col_idx]
        for algo_name in colors.keys():
            group = sub_df[sub_df["Algorithm"] == algo_name]
            ax_top.plot(
                group["Noise_Rate_Pct"],
                group["Perfect_Recovery_Rate_Pct"],
                marker=markers[algo_name],
                color=colors[algo_name],
                linewidth=2,
                markersize=5,
                label=algo_name
            )
        ax_top.set_title(f"[Frame Recovery] 100% Block Restoration ({size:,} bits)", fontsize=11, fontweight="bold")
        ax_top.set_xlabel("Bit-Flip Noise Rate (%)")
        ax_top.set_ylabel("Perfect Recovery Rate (%)")
        ax_top.set_ylim(-5, 105)
        ax_top.grid(True, linestyle=":", alpha=0.7)
        ax_top.legend(fontsize=9)

        # [하단] Bit Accuracy (80% ~ 100.5% 확대)
        ax_bot = axes[1, col_idx]
        for algo_name in colors.keys():
            group = sub_df[sub_df["Algorithm"] == algo_name]
            ax_bot.plot(
                group["Noise_Rate_Pct"],
                group["Bit_Accuracy_Pct"],
                marker=markers[algo_name],
                color=colors[algo_name],
                linewidth=2,
                markersize=5,
                label=algo_name
            )
        ax_bot.set_title(f"[Bit Accuracy] Post-Decoding Bit Survival Rate ({size:,} bits)", fontsize=11, fontweight="bold")
        ax_bot.set_xlabel("Bit-Flip Noise Rate (%)")
        ax_bot.set_ylabel("Bit Accuracy (%)")
        ax_bot.set_ylim(82, 100.8)
        ax_bot.grid(True, linestyle=":", alpha=0.7)
        ax_bot.legend(fontsize=9)

    plt.tight_layout()
    plt.savefig(os.path.join("results", "recovery_rate_plot.png"), dpi=300)
    plt.close()

    # ---------------------------------------------------------
    # 그래프 2: 1x2 레이아웃 (좌측: 총 실행 시간 / 우측: Encode vs Decode 시간 분리)
    # ---------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2))
    time_summary = df.groupby(["Algorithm", "Data_Size_Bits"])[
        ["Encode_Time_ms", "Decode_Time_ms", "Total_Time_ms"]
    ].mean().reset_index()

    # [좌측] 총 실행 시간 (Encode + Decode)
    ax_left = axes[0]
    for algo_name in colors.keys():
        group = time_summary[time_summary["Algorithm"] == algo_name]
        ax_left.plot(
            group["Data_Size_Bits"],
            group["Total_Time_ms"],
            marker=markers[algo_name],
            color=colors[algo_name],
            linewidth=2.2,
            label=algo_name
        )
    ax_left.set_title("Total Execution Time (Encode + Decode)", fontsize=11, fontweight="bold")
    ax_left.set_xlabel("Input Data Size (bits)")
    ax_left.set_ylabel("Execution Time (ms)")
    ax_left.set_xticks([3600, 10800, 18000, 36000])
    ax_left.grid(True, linestyle=":", alpha=0.7)
    ax_left.legend(fontsize=9)

    # [우측] 인코딩(점선) vs 디코딩(실선) 소요 시간 비교
    ax_right = axes[1]
    for algo_name in colors.keys():
        group = time_summary[time_summary["Algorithm"] == algo_name]
        ax_right.plot(
            group["Data_Size_Bits"],
            group["Decode_Time_ms"],
            marker=markers[algo_name],
            color=colors[algo_name],
            linestyle="-",
            linewidth=2,
            label=f"{algo_name} - Decode"
        )
        ax_right.plot(
            group["Data_Size_Bits"],
            group["Encode_Time_ms"],
            marker=markers[algo_name],
            color=colors[algo_name],
            linestyle="--",
            alpha=0.65,
            linewidth=1.5,
            label=f"{algo_name} - Encode"
        )
    ax_right.set_title("Encode vs. Decode Time Breakdown", fontsize=11, fontweight="bold")
    ax_right.set_xlabel("Input Data Size (bits)")
    ax_right.set_ylabel("Execution Time (ms)")
    ax_right.set_xticks([3600, 10800, 18000, 36000])
    ax_right.grid(True, linestyle=":", alpha=0.7)
    ax_right.legend(fontsize=8, ncol=2)

    plt.tight_layout()
    plt.savefig(os.path.join("results", "execution_time_plot.png"), dpi=300)
    plt.close()

    print("개선된 그래프 이미지가 'results/' 폴더에 저장되었습니다.")


if __name__ == "__main__":
    run_benchmark()
