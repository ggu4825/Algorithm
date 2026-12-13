"""보고서의 그림 3~5를 results/ 의 CSV로 다시 그린다.

먼저 run_experiment.py, verify_analysis.py를 실행해 CSV를 만든 뒤 실행:
    PYTHONPATH=src python3 src/make_figures.py
출력: results/fig3_theory.png, results/fig4_loops.png, results/fig5_scaling.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager as fm

from ecc_algorithms import HammingCode74

for _f in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",):
    if os.path.exists(_f):
        fm.fontManager.addfont(_f)

# 한글 글꼴을 찾아 쓰고, 없으면 영어 라벨로 자동 전환한다.
# 강제 지정: ECC_FIG_LANG=en (영어) 또는 ko (한글)
_KO_FONTS = ["Malgun Gothic", "AppleGothic", "NanumGothic", "NanumBarunGothic",
             "Noto Sans CJK KR", "Noto Sans KR", "Noto Sans CJK JP", "Noto Sans CJK SC"]
_installed = {f.name for f in fm.fontManager.ttflist}
_ko_font = next((n for n in _KO_FONTS if n in _installed), None)
_lang = os.environ.get("ECC_FIG_LANG") or ("ko" if _ko_font else "en")
if _lang == "ko" and _ko_font is None:
    print("경고: 한글 글꼴이 없어 영어 라벨로 그립니다 (Linux: sudo apt-get install fonts-nanum)")
    _lang = "en"
plt.rcParams.update({"font.family": [_ko_font, "DejaVu Sans"] if _lang == "ko" else ["DejaVu Sans"],
                     "axes.unicode_minus": False, "axes.grid": True, "grid.alpha": .35,
                     "axes.spines.top": False, "axes.spines.right": False})
T = {
    "ko": dict(theory=" 이론", meas=" 실측", nocode="부호 없음 (1−p)", p_flip="비트 플립 확률 p (%)",
               acc="비트 정확도 (%)", loops="for 루프 반복 횟수 (이론 기댓값)", dect="복호 시간 실측 (ms)",
               loop=" 루프", vec=" 벡터화", n="입력 크기 N (bits, 로그)", dms="복호 시간 (ms, 로그)"),
    "en": dict(theory=" theory", meas=" measured", nocode="no code (1-p)", p_flip="Bit-flip probability p (%)",
               acc="Bit accuracy (%)", loops="for-loop iterations (expected)", dect="Decode time, measured (ms)",
               loop=" loop", vec=" vectorized", n="Input size N (bits, log)", dms="Decode time (ms, log)"),
}[_lang]
A = ["Repetition (3,1)", "Hamming (7,4)", "2D Parity (16,9)"]
C = dict(zip(A, ["#1f77b4", "#ff7f0e", "#2ca02c"]))
M = dict(zip(A, ["o", "s", "^"]))
R = "results"


def fig3():
    t = pd.read_csv(f"{R}/theory_check.csv")
    fig, ax = plt.subplots(figsize=(7.4, 3.7))
    for a in A:
        q = t[(t.Algorithm == a) & (t.N == 36000)]
        ax.plot(q.p_pct, q.Theory_Bit_Acc, color=C[a], lw=1.6, label=a + T["theory"])
        ax.plot(q.p_pct, q.Measured_Bit_Acc, M[a], color=C[a], ms=5, label=a + T["meas"])
    ax.plot(range(1, 16), [100 - p for p in range(1, 16)], "--", color="#777", label=T["nocode"])
    ax.set_xlabel(T["p_flip"]); ax.set_ylabel(T["acc"])
    ax.legend(fontsize=8, ncol=2, frameon=False)
    plt.tight_layout(); plt.savefig(f"{R}/fig3_theory.png", dpi=220); plt.close()


def loop_counts(n, k, N, ps):
    """정정 루프가 도는 블록 수의 기댓값 (모든 오류 패턴 전수 계산)."""
    pat = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(np.int8)
    w = pat.sum(1)
    if k == 4:
        m = ((HammingCode74().H @ pat.T) % 2).any(0)
    else:
        g = pat.reshape(-1, 4, 4)
        m = (((g[:, :3, :3].sum(2) % 2) != g[:, :3, 3]).sum(1) == 1) & \
            (((g[:, :3, :3].sum(1) % 2) != g[:, 3, :3]).sum(1) == 1)
    return np.array([N // k * (m * (p / 100) ** w * (1 - p / 100) ** (n - w)).sum() for p in ps])


def fig4():
    d = pd.read_csv(f"{R}/experiment_results.csv", encoding="utf-8-sig")
    ps = np.arange(1, 16)
    fig, ax = plt.subplots(1, 2, figsize=(7.4, 3.1))
    for a, n, k in [(A[1], 7, 4), (A[2], 16, 9)]:
        x = loop_counts(n, k, 36000, ps)
        y = d[(d.Algorithm == a) & (d.Data_Size_Bits == 36000)].Decode_Time_ms.values
        ax[0].plot(ps, x, M[a] + "-", color=C[a], label=a, ms=4)
        ax[1].plot(ps, y, M[a] + "-", color=C[a], label=a, ms=4)
    ax[0].set_title(T["loops"], fontsize=10)
    ax[1].set_title(T["dect"], fontsize=10)
    for z in ax:
        z.set_xlabel("p (%)"); z.set_ylim(0); z.legend(fontsize=8, frameon=False)
    plt.tight_layout(); plt.savefig(f"{R}/fig4_loops.png", dpi=220); plt.close()


def fig5():
    s = pd.read_csv(f"{R}/speed_check.csv")
    fig, ax = plt.subplots(figsize=(7.4, 3.6))
    for a in A:
        for kind in ("loop", "vectorized"):
            q = s[(s.Algorithm == a) & (s.Decoder == kind) & (s.p_pct == 5)].sort_values("N")
            if q.empty:
                continue
            lab = a + ("" if a == A[0] else (T["loop"] if kind == "loop" else T["vec"]))
            ax.loglog(q.N, q.Decode_ms, M[a] + ("-" if (kind == "loop" or a == A[0]) else "--"),
                      color=C[a], label=lab, ms=5)
    ax.set_xlabel(T["n"]); ax.set_ylabel(T["dms"])
    ax.legend(fontsize=8, frameon=False)
    plt.tight_layout(); plt.savefig(f"{R}/fig5_scaling.png", dpi=220); plt.close()


if __name__ == "__main__":
    fig3(); fig4(); fig5()
    print("results/ 폴더에 fig3_theory, fig4_loops, fig5_scaling PNG 저장 완료")PYTHONPATH=src python3 src/make_figures.py
