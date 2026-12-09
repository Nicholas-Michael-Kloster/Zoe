from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
import struct
from typing import Iterable

SCALE = 1 << 15
MAX_PROBABILITIES = 64
MAX_MEASURE_DATA_LENGTH = 130
MAX_WITNESS_DATA_LENGTH = 132

CLA = 0x80
INS_INFO = 0x01
INS_MEASURE = 0x02
INS_KLOSTER_WITNESS = 0x03

SUCCESS = 0x9000
SW_SUCCESS = 0x9000
SW_WRONG_LENGTH = 0x6700
SW_DATA_INVALID = 0x6984
SW_INCORRECT_P1P2 = 0x6A86
SW_INS_NOT_SUPPORTED = 0x6D00
SW_CLA_NOT_SUPPORTED = 0x6E00

APPLET_AID = "F24E75636C6964655A6F6501"
INFO_PAYLOAD = bytes((
    1,
    MAX_PROBABILITIES,
    0x5A, 0x4F, 0x45, 0x2F, 0x4E, 0x55,
    0x43, 0x4C, 0x49, 0x44, 0x45,
    1,
))


def square_q15(value: int) -> int:
    """Exact Java Card Classic short-only Q0.15 squaring: floor((value * value) / 2^15).

    Matches ZoeCard.squareQ15 bit-for-bit across all 0 <= value <= 0x8000 using a
    5+5+5 bit decomposition whose intermediates never exceed 32766.
    """
    if isinstance(value, bool) or not isinstance(value, int) or not (0 <= value <= SCALE):
        raise ValueError(f"Q0.15 value must be an integer in [0, {SCALE}], got {value!r}")
    if value == SCALE:
        return SCALE
    a = value >> 10
    b = (value >> 5) & 0x1F
    c = value & 0x1F
    t0 = (c * c) >> 5
    t1 = (2 * b * c) + t0
    t2 = (b * b) + (2 * a * c) + (t1 >> 5)
    return ((a * a) << 5) + (2 * a * b) + (t2 >> 5)


def _quantize_distribution(probabilities: Iterable[float]) -> tuple[int, ...]:
    values = list(probabilities)
    if not 1 <= len(values) <= MAX_PROBABILITIES:
        raise ValueError("distribution must contain 1 to 64 probabilities")
    if not all(
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and 0 <= value <= 1
        for value in values
    ):
        raise ValueError("probabilities must be finite values between 0 and 1")
    if abs(math.fsum(values) - 1.0) > 1e-8:
        raise ValueError("probabilities must sum to 1 within 1e-8")

    scaled = [Fraction(str(value)) * SCALE for value in values]
    units = [value.numerator // value.denominator for value in scaled]
    remainder = SCALE - sum(units)
    order = sorted(range(len(values)), key=lambda index: (units[index] - scaled[index], index))
    for index in order[:remainder]:
        units[index] += 1
    return tuple(units)


def _quantize_threshold(tau: float, name: str = "tau") -> int:
    if isinstance(tau, bool) or not isinstance(tau, (int, float)) or not math.isfinite(tau) or not 0 <= tau <= 1:
        raise ValueError(f"{name} must be a finite probability between 0 and 1")
    return round(Fraction(str(tau)) * SCALE)


@dataclass(frozen=True)
class CardInfo:
    protocol_version: int
    max_probabilities: int
    identifier: str
    encoding_version: int


@dataclass(frozen=True)
class EncodedMeasurement:
    tau: int
    probabilities: tuple[int, ...]
    apdu: bytes

    @property
    def accessible(self) -> int:
        return sum(probability > self.tau for probability in self.probabilities)


@dataclass(frozen=True)
class Measurement:
    accessible: int
    complement: int
    vocabulary_size: int
    tau: int


@dataclass(frozen=True)
class EncodedKlosterWitness:
    tau_min: int
    tau_max: int
    probabilities: tuple[int, ...]
    apdu: bytes

    @property
    def a_min(self) -> int:
        return sum(probability > self.tau_min for probability in self.probabilities)

    @property
    def a_max(self) -> int:
        return sum(probability > self.tau_max for probability in self.probabilities)

    @property
    def k_band_q15(self) -> int:
        total = 0
        for probability in self.probabilities:
            if probability > self.tau_min:
                capped = self.tau_max if probability > self.tau_max else probability
                total += capped - self.tau_min
        return total

    @property
    def m2_q15(self) -> int:
        return sum(square_q15(probability) for probability in self.probabilities)


@dataclass(frozen=True)
class KlosterWitness:
    a_min: int
    a_max: int
    k_band_q15: int
    m2_q15: int

    @property
    def k_band(self) -> float:
        return self.k_band_q15 / SCALE

    @property
    def m2(self) -> float:
        return self.m2_q15 / SCALE

    @property
    def m2_sqrt(self) -> float:
        return math.sqrt(self.m2)


def encode_info() -> bytes:
    return bytes((CLA, INS_INFO, 0, 0))


def decode_info(response: bytes) -> CardInfo:
    if len(response) != len(INFO_PAYLOAD) + 2:
        raise ValueError("an info response contains fourteen data bytes and two status bytes")
    status = int.from_bytes(response[-2:], "big")
    if status != SUCCESS:
        raise ValueError(f"card returned status 0x{status:04x}")
    data = response[:-2]
    return CardInfo(
        protocol_version=data[0],
        max_probabilities=data[1],
        identifier=data[2:13].decode("ascii"),
        encoding_version=data[13],
    )


def encode(probabilities: Iterable[float], tau: float) -> EncodedMeasurement:
    units = _quantize_distribution(probabilities)
    threshold = _quantize_threshold(tau, "tau")
    payload = threshold.to_bytes(2, "big") + b"".join(value.to_bytes(2, "big") for value in units)
    command = bytes((CLA, INS_MEASURE, 0, 0, len(payload))) + payload
    return EncodedMeasurement(threshold, units, command)


def decode(response: bytes) -> Measurement:
    if len(response) != 10:
        raise ValueError("a measurement response contains eight data bytes and two status bytes")
    status = int.from_bytes(response[-2:], "big")
    if status != SUCCESS:
        raise ValueError(f"card returned status 0x{status:04x}")
    accessible, complement, size, tau = struct.unpack(">4H", response[:8])
    if not 1 <= size <= MAX_PROBABILITIES or accessible + complement != size:
        raise ValueError("card returned inconsistent counts")
    if tau > SCALE:
        raise ValueError("card returned an invalid threshold")
    return Measurement(accessible, complement, size, tau)


def encode_witness(
    probabilities: Iterable[float],
    tau_min: float,
    tau_max: float,
) -> EncodedKlosterWitness:
    units = _quantize_distribution(probabilities)
    q_min = _quantize_threshold(tau_min, "tau_min")
    q_max = _quantize_threshold(tau_max, "tau_max")
    if float(tau_min) > float(tau_max) or q_min > q_max:
        raise ValueError("tau_min must be less than or equal to tau_max")
    payload = (
        q_min.to_bytes(2, "big")
        + q_max.to_bytes(2, "big")
        + b"".join(value.to_bytes(2, "big") for value in units)
    )
    command = bytes((CLA, INS_KLOSTER_WITNESS, 0, 0, len(payload))) + payload
    return EncodedKlosterWitness(q_min, q_max, units, command)


def decode_witness(response: bytes) -> KlosterWitness:
    if len(response) != 10:
        raise ValueError("a witness response contains eight data bytes and two status bytes")
    status = int.from_bytes(response[-2:], "big")
    if status != SUCCESS:
        raise ValueError(f"card returned status 0x{status:04x}")
    a_min, a_max, k_band_q15, m2_q15 = struct.unpack(">4H", response[:8])
    if a_min > MAX_PROBABILITIES or a_max > a_min:
        raise ValueError("card returned inconsistent witness counts")
    if k_band_q15 > SCALE or m2_q15 > SCALE:
        raise ValueError("card returned out-of-range Q0.15 witness values")
    return KlosterWitness(a_min, a_max, k_band_q15, m2_q15)


class TinyZoeSimulator:
    """Pure-stdlib exact byte-for-byte state machine matching ZoeCard.java.

    Supports ISO 7816-4 short APDUs for INS_INFO (0x01), INS_MEASURE (0x02), and
    INS_KLOSTER_WITNESS (0x03) with identical error status words and short-only Q0.15
    arithmetic. Stateless and measurement-only (no signing, clock, or actuation).
    """

    @staticmethod
    def _sw(code: int) -> bytes:
        return code.to_bytes(2, "big")

    @staticmethod
    def _parse_incoming(apdu: bytes) -> bytes | None:
        length = len(apdu)
        if length == 4 or length == 5:
            return b""
        lc = apdu[4]
        if length == 5 + lc:
            return apdu[5 : 5 + lc]
        if length == 6 + lc:
            return apdu[5 : 5 + lc]
        return None

    def transmit(self, apdu: bytes) -> bytes:
        if not isinstance(apdu, (bytes, bytearray)) or len(apdu) < 4:
            return self._sw(SW_WRONG_LENGTH)
        raw = bytes(apdu)
        cla, ins, p1, p2 = raw[0], raw[1], raw[2], raw[3]
        if cla != CLA:
            return self._sw(SW_CLA_NOT_SUPPORTED)
        if p1 != 0 or p2 != 0:
            return self._sw(SW_INCORRECT_P1P2)
        if ins == INS_INFO:
            return self._handle_info(raw)
        if ins == INS_MEASURE:
            return self._handle_measure(raw)
        if ins == INS_KLOSTER_WITNESS:
            return self._handle_witness(raw)
        return self._sw(SW_INS_NOT_SUPPORTED)

    def _handle_info(self, apdu: bytes) -> bytes:
        cdata = self._parse_incoming(apdu)
        if cdata is None or len(cdata) != 0:
            return self._sw(SW_WRONG_LENGTH)
        return INFO_PAYLOAD + self._sw(SW_SUCCESS)

    def _handle_measure(self, apdu: bytes) -> bytes:
        cdata = self._parse_incoming(apdu)
        if cdata is None:
            return self._sw(SW_WRONG_LENGTH)
        length = len(cdata)
        if length < 4 or length > MAX_MEASURE_DATA_LENGTH or (length & 1) != 0:
            return self._sw(SW_WRONG_LENGTH)
        tau = int.from_bytes(cdata[0:2], "big")
        if tau > SCALE:
            return self._sw(SW_DATA_INVALID)
        accessible = 0
        count = 0
        total = 0
        for offset in range(2, length, 2):
            probability = int.from_bytes(cdata[offset : offset + 2], "big")
            if probability > SCALE:
                return self._sw(SW_DATA_INVALID)
            total += probability
            if probability > tau:
                accessible += 1
            count += 1
        if total != SCALE:
            return self._sw(SW_DATA_INVALID)
        return struct.pack(">4H", accessible, count - accessible, count, tau) + self._sw(SW_SUCCESS)

    def _handle_witness(self, apdu: bytes) -> bytes:
        cdata = self._parse_incoming(apdu)
        if cdata is None:
            return self._sw(SW_WRONG_LENGTH)
        length = len(cdata)
        if length < 6 or length > MAX_WITNESS_DATA_LENGTH or (length & 1) != 0:
            return self._sw(SW_WRONG_LENGTH)
        tau_min = int.from_bytes(cdata[0:2], "big")
        tau_max = int.from_bytes(cdata[2:4], "big")
        if tau_min > SCALE or tau_max > SCALE or tau_min > tau_max:
            return self._sw(SW_DATA_INVALID)
        a_min = 0
        a_max = 0
        k_band_q15 = 0
        m2_q15 = 0
        remaining = SCALE
        for offset in range(4, length, 2):
            probability = int.from_bytes(cdata[offset : offset + 2], "big")
            if probability > SCALE or probability > remaining:
                return self._sw(SW_DATA_INVALID)
            remaining -= probability
            if probability > tau_min:
                a_min += 1
                capped = tau_max if probability > tau_max else probability
                k_band_q15 += capped - tau_min
            if probability > tau_max:
                a_max += 1
            m2_q15 += square_q15(probability)
        if remaining != 0:
            return self._sw(SW_DATA_INVALID)
        return struct.pack(">4H", a_min, a_max, k_band_q15, m2_q15) + self._sw(SW_SUCCESS)

    def info(self) -> CardInfo:
        return decode_info(self.transmit(encode_info()))

    def measure(self, probabilities: Iterable[float], tau: float) -> tuple[EncodedMeasurement, Measurement, bytes]:
        encoded = encode(probabilities, tau)
        response = self.transmit(encoded.apdu)
        return encoded, decode(response), response

    def kloster_witness(
        self,
        probabilities: Iterable[float],
        tau_min: float,
        tau_max: float,
    ) -> tuple[EncodedKlosterWitness, KlosterWitness, bytes]:
        encoded = encode_witness(probabilities, tau_min, tau_max)
        response = self.transmit(encoded.apdu)
        return encoded, decode_witness(response), response
