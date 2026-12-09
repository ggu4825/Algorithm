import numpy as np
from abc import ABC, abstractmethod


class BaseECC(ABC):
    """오류 정정 부호(ECC) 공통 인터페이스"""

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def encode(self, bits: np.ndarray) -> np.ndarray:
        pass

    @abstractmethod
    def decode(self, noisy_bits: np.ndarray) -> np.ndarray:
        pass


class RepetitionCode(BaseECC):
    """
    1. 반복 부호 (3-Bit Repetition Code)
    - 1비트를 3번 복사하여 전송 (공간 오버헤드: 300%)
    - 디코딩: 다수결(Majority Vote)로 1비트 오류 정정
    """

    @property
    def name(self) -> str:
        return "Repetition (3,1)"

    def encode(self, bits: np.ndarray) -> np.ndarray:
        return np.repeat(bits, 3)

    def decode(self, noisy_bits: np.ndarray) -> np.ndarray:
        blocks = noisy_bits.reshape(-1, 3)
        # 3개 비트 중 합이 2 이상이면 1, 아니면 0
        decoded = (np.sum(blocks, axis=1) >= 2).astype(np.int8)
        return decoded


class HammingCode74(BaseECC):
    """
    2. (7,4) 해밍 부호 (Hamming(7,4) Code)
    - 4비트 데이터에 3비트 패리티를 추가해 7비트로 구성 (공간 오버헤드: 175%)
    - 표준 배치: [p1, p2, d1, p3, d2, d3, d4] (1-based index 1~7)
    - 디코딩: 증후군(Syndrome) 연산으로 단일 비트 오류 위치(1~7) 탐지 및 정정
    """

    def __init__(self):
        # 생성 행렬 G (4x7)
        self.G = np.array([
            [1, 1, 1, 0, 0, 0, 0],  # d1 -> p1, p2, d1
            [1, 0, 0, 1, 1, 0, 0],  # d2 -> p1, p3, d2
            [0, 1, 0, 1, 0, 1, 0],  # d3 -> p2, p3, d3
            [1, 1, 0, 1, 0, 0, 1],  # d4 -> p1, p2, p3, d4
        ], dtype=np.int8)

        # 패리티 검사 행렬 H (3x7) - 열 인덱스가 1~7의 이진수 표현과 일치
        self.H = np.array([
            [1, 0, 1, 0, 1, 0, 1],  # s1 (p1 검사: 1, 3, 5, 7)
            [0, 1, 1, 0, 0, 1, 1],  # s2 (p2 검사: 2, 3, 6, 7)
            [0, 0, 0, 1, 1, 1, 1],  # s3 (p3 검사: 4, 5, 6, 7)
        ], dtype=np.int8)

    @property
    def name(self) -> str:
        return "Hamming (7,4)"

    def encode(self, bits: np.ndarray) -> np.ndarray:
        blocks = bits.reshape(-1, 4)
        encoded_blocks = (blocks @ self.G) % 2
        return encoded_blocks.reshape(-1).astype(np.int8)

    def decode(self, noisy_bits: np.ndarray) -> np.ndarray:
        blocks = noisy_bits.reshape(-1, 7).copy()
        # 증후군 계산: S = H * r^T (mod 2) -> (3, N_blocks)
        syndromes = (self.H @ blocks.T) % 2
        # 이진 증후군(s1, s2, s3)을 1-based 오류 위치(0~7)로 변환
        error_positions = syndromes[0] * 1 + syndromes[1] * 2 + syndromes[2] * 4

        # 오류가 발생한 블록(error_positions > 0)의 해당 비트 반전
        error_block_indices = np.where(error_positions > 0)[0]
        for idx in error_block_indices:
            pos = error_positions[idx] - 1
            blocks[idx, pos] ^= 1

        # 데이터 비트 위치 추출: 인덱스 2(d1), 4(d2), 5(d3), 6(d4)
        decoded_blocks = blocks[:, [2, 4, 5, 6]]
        return decoded_blocks.reshape(-1).astype(np.int8)


class Parity2DCode(BaseECC):
    """
    3. 2차원 패리티 부호 (2D Parity Code, 3x3 Data Grid -> 4x4 Coded Grid)
    - 9비트 데이터를 3x3 격자로 배치하고 행/열 패리티를 계산하여 16비트로 구성 (공간 오버헤드: 177.8%)
    - 디코딩: 행 패리티와 열 패리티 불일치 교차점의 단일 오류 정정
    """

    @property
    def name(self) -> str:
        return "2D Parity (16,9)"

    def encode(self, bits: np.ndarray) -> np.ndarray:
        n_blocks = len(bits) // 9
        data_grids = bits.reshape(n_blocks, 3, 3)

        # 행 패리티 (n_blocks, 3, 1) 및 열 패리티 (n_blocks, 1, 3)
        row_parity = np.sum(data_grids, axis=2, keepdims=True) % 2
        col_parity = np.sum(data_grids, axis=1, keepdims=True) % 2
        # 전체 패리티 (n_blocks, 1, 1)
        corner_parity = np.sum(row_parity, axis=1, keepdims=True) % 2

        # 4x4 격자 결합
        top = np.concatenate([data_grids, row_parity], axis=2)
        bottom = np.concatenate([col_parity, corner_parity], axis=2)
        encoded_grids = np.concatenate([top, bottom], axis=1)

        return encoded_grids.reshape(-1).astype(np.int8)

    def decode(self, noisy_bits: np.ndarray) -> np.ndarray:
        n_blocks = len(noisy_bits) // 16
        grids = noisy_bits.reshape(n_blocks, 4, 4).copy()

        # 데이터 영역(3x3)의 패리티를 재계산하여 수신된 패리티와 비교
        calc_row_p = np.sum(grids[:, :3, :3], axis=2) % 2
        calc_col_p = np.sum(grids[:, :3, :3], axis=1) % 2

        row_err = (calc_row_p != grids[:, :3, 3])  # (n_blocks, 3)
        col_err = (calc_col_p != grids[:, 3, :3])  # (n_blocks, 3)

        # 정확히 1개 행과 1개 열에서 패리티 오류가 감지된 경우 교차점 비트 반전
        row_err_counts = np.sum(row_err, axis=1)
        col_err_counts = np.sum(col_err, axis=1)
        single_err_blocks = np.where((row_err_counts == 1) & (col_err_counts == 1))[0]

        for idx in single_err_blocks:
            r = np.argmax(row_err[idx])
            c = np.argmax(col_err[idx])
            grids[idx, r, c] ^= 1

        decoded_grids = grids[:, :3, :3]
        return decoded_grids.reshape(-1).astype(np.int8)
