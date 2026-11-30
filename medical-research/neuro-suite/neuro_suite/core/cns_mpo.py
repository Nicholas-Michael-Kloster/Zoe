"""Canonical Pfizer Wager et al. (2010/2016) 0.0-6.0 CNS-MPO calculator."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


def _ramp(val: float, low: float, high: float) -> float:
    """Linear desirability ramp: 1.0 at <= low, 0.0 at >= high (Wager et al. 2010)."""
    if high <= low:
        raise ValueError("high must be greater than low")
    if val <= low:
        return 1.0
    if val >= high:
        return 0.0
    return (high - val) / (high - low)


def _opt_float(val: Any) -> float | None:
    """Parse an optional finite float from numeric or string ChEMBL fields."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, str):
        stripped = val.strip()
        if not stripped:
            return None
        try:
            f = float(stripped)
        except ValueError:
            return None
    elif isinstance(val, (int, float)):
        f = float(val)
    else:
        return None
    if not math.isfinite(f):
        return None
    return f


def logd74_est(alogp: float, pka: float | None = None) -> float:
    """Estimate LogD7.4 from ALogP and most basic pKa (Henderson-Hasselbalch)."""
    if pka is not None and pka > 7.4:
        diff = pka - 7.4
        if diff > 300.0:
            return float(alogp) - diff
        return float(alogp) - math.log10(1.0 + 10.0**diff)
    return float(alogp)


def bbb_class(score: float | None) -> str:
    """Classify passive BBB permeability likelihood from CNS-MPO score."""
    if score is None:
        return "INCOMPLETE_PROPS"
    if score >= 4.0:
        return "HIGH_CNS_LIKELY (>=4.0)"
    if score >= 3.0:
        return "MODERATE_BBB (3.0-3.99)"
    return "LOW_PASSIVE_BBB (<3.0)"


classify_bbb = bbb_class


@dataclass(frozen=True)
class CnsMpoComponents:
    alogp: float
    logd_est: float
    mw: float
    tpsa: float
    hbd: float
    pka: float

    def to_dict(self) -> dict[str, float]:
        return {
            "alogp": self.alogp,
            "logd_est": self.logd_est,
            "mw": self.mw,
            "tpsa": self.tpsa,
            "hbd": self.hbd,
            "pka": self.pka,
        }


@dataclass(frozen=True)
class CnsMpoResult:
    score: float | None
    bbb_class: str
    logd74_est: float | None = None
    components: CnsMpoComponents | None = None

    def to_dict(self) -> dict[str, Any]:
        if self.score is None or self.components is None:
            return {"score": None, "bbb_class": "INCOMPLETE_PROPS"}
        return {
            "score": self.score,
            "bbb_class": self.bbb_class,
            "logd74_est": self.logd74_est,
            "components": self.components.to_dict(),
        }


def compute_cns_mpo_result(
    mw: float | None,
    alogp: float | None,
    psa: float | None = None,
    hbd: float | None = None,
    pka: float | None = None,
    *,
    tpsa: float | None = None,
) -> CnsMpoResult:
    """Compute canonical Pfizer Wager CNS-MPO (2010/2016) score and components."""
    eff_psa = psa if psa is not None else tpsa
    f_mw = _opt_float(mw)
    f_alogp = _opt_float(alogp)
    f_psa = _opt_float(eff_psa)
    f_hbd = _opt_float(hbd)
    f_pka = _opt_float(pka)

    if f_mw is None or f_alogp is None or f_psa is None or f_hbd is None:
        return CnsMpoResult(score=None, bbb_class="INCOMPLETE_PROPS")

    t_clogp = _ramp(f_alogp, 3.0, 5.0)
    logd_val = logd74_est(f_alogp, f_pka)
    t_clogd = _ramp(logd_val, 2.0, 4.0)
    t_mw = _ramp(f_mw, 360.0, 500.0)

    if f_psa <= 20.0 or f_psa >= 120.0:
        t_psa = 0.0
    elif f_psa < 40.0:
        t_psa = (f_psa - 20.0) / 20.0
    elif f_psa <= 90.0:
        t_psa = 1.0
    else:
        t_psa = (120.0 - f_psa) / 30.0

    t_hbd = 1.0 if f_hbd <= 0.5 else max(0.0, (3.5 - f_hbd) / 3.0)
    t_pka = 1.0 if (f_pka is None or f_pka <= 8.0) else _ramp(f_pka, 8.0, 10.0)

    score = round(t_clogp + t_clogd + t_mw + t_psa + t_hbd + t_pka, 2)
    components = CnsMpoComponents(
        alogp=round(t_clogp, 2),
        logd_est=round(t_clogd, 2),
        mw=round(t_mw, 2),
        tpsa=round(t_psa, 2),
        hbd=round(t_hbd, 2),
        pka=round(t_pka, 2),
    )
    return CnsMpoResult(
        score=score,
        bbb_class=bbb_class(score),
        logd74_est=round(logd_val, 2),
        components=components,
    )


def compute_cns_mpo(
    mw: float | None,
    alogp: float | None,
    psa: float | None = None,
    hbd: float | None = None,
    pka: float | None = None,
    *,
    tpsa: float | None = None,
) -> dict[str, Any]:
    """Compute CNS-MPO and return structured dict matching pipeline schema."""
    return compute_cns_mpo_result(
        mw, alogp, psa, hbd, pka, tpsa=tpsa
    ).to_dict()


def compute_cns_mpo_score(
    mw: float | None,
    alogp: float | None,
    psa: float | None = None,
    hbd: float | None = None,
    pka: float | None = None,
    *,
    tpsa: float | None = None,
) -> float | None:
    """Compute scalar CNS-MPO score (0.0-6.0) or None if required props missing."""
    return compute_cns_mpo_result(mw, alogp, psa, hbd, pka, tpsa=tpsa).score


def score_chembl_molecule(molecule: Mapping[str, Any]) -> dict[str, Any]:
    """Extract ChEMBL molecule_properties and compute CNS-MPO result dict."""
    props = molecule.get("molecule_properties")
    if not isinstance(props, Mapping):
        props = {}
    return compute_cns_mpo(
        mw=_opt_float(props.get("full_mwt")),
        alogp=_opt_float(props.get("alogp")),
        psa=_opt_float(props.get("psa")),
        hbd=_opt_float(props.get("hbd")),
        pka=_opt_float(props.get("cx_most_bpka")),
    )


__all__ = [
    "_ramp",
    "logd74_est",
    "bbb_class",
    "classify_bbb",
    "CnsMpoComponents",
    "CnsMpoResult",
    "compute_cns_mpo_result",
    "compute_cns_mpo",
    "compute_cns_mpo_score",
    "score_chembl_molecule",
]
