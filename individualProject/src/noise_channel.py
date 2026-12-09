import numpy as np


def generate_random_bits(n_bits: int, seed: int = None) -> np.ndarray:
    """
    특정 패턴에 치우치지 않는 N비트 무작위 비트 스트림(0/1) 생성
    참고: 3개 알고리즘의 블록 크기(1, 4, 9)의 최소공배수인 36의 배수 권장 (예: 3600 ~ 36000)
    """
    if n_bits % 36 != 0:
        raise ValueError(f"데이터 크기({n_bits})는 36의 배수여야 모든 블록 크기에 딱 맞습니다.")
    rng = np.random.default_rng(seed)
    return rng.integers(0, 2, size=n_bits, dtype=np.int8)


def inject_bit_flip_noise(encoded_bits: np.ndarray, error_rate: float, rng: np.random.Generator) -> np.ndarray:
    """
    양자 비트 플립(Bit-Flip, Pauli-X) 노이즈 채널 시뮬레이션
    각 비트마다 독립적으로 error_rate(p) 확률로 0 <-> 1 반전
    """
    if not (0.0 <= error_rate <= 1.0):
        raise ValueError("오류율(error_rate)은 0.0과 1.0 사이여야 합니다.")

    noise_mask = rng.random(size=encoded_bits.shape) < error_rate
    noisy_bits = np.bitwise_xor(encoded_bits, noise_mask.astype(np.int8))
    return noisy_bits
