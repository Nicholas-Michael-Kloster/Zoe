"""Tests for Zoe Swellmark Poetic Resonance R(w) and R_tau(w) (SPEC.md section 5)."""

from __future__ import annotations

import math

import pytest

from zoe_swellmark import engine, resonance


def test_token_resonance_goldilocks_peak_and_chill_peak() -> None:
    # Peaks in surprisal at S == S* = 6.8
    r_at_peak = resonance.compute_token_resonance(
        surprisal=6.8, h_meter=0.15, delta_h_sem=0.85, phi_voice=0.70
    )
    r_too_predictable = resonance.compute_token_resonance(
        surprisal=1.8, h_meter=0.15, delta_h_sem=0.85, phi_voice=0.70
    )
    r_too_random = resonance.compute_token_resonance(
        surprisal=13.5, h_meter=0.15, delta_h_sem=0.85, phi_voice=0.70
    )
    assert r_at_peak > r_too_predictable
    assert r_at_peak > r_too_random
    assert 0.0 <= resonance.resonance_100(r_at_peak) <= 100.0
    assert resonance.is_chill_peak(r_at_peak, h_meter=0.15, delta_h_sem=0.85, surprisal=6.8)
    assert not resonance.is_chill_peak(r_too_predictable, h_meter=0.15, delta_h_sem=0.85, surprisal=1.8)


def test_r_tau_probability_and_logit_mode_zero_extra_exp(monkeypatch: pytest.MonkeyPatch) -> None:
    logits_prev = [0.2] * 30
    logits_curr = [4.0, 0.5, 0.3] + [-2.0] * 27
    p_prev = engine.softmax_from_logits(logits_prev)
    p_curr = engine.softmax_from_logits(logits_curr)

    st_prob = resonance.WordStepState(
        word="lantern",
        probs_prev=p_prev,
        probs_curr=p_curr,
        chosen_index=0,
        h_meter=0.12,
        phi_voice=0.75,
    )
    st_logit = resonance.WordStepState(
        word="lantern",
        logits_prev=logits_prev,
        logits_curr=logits_curr,
        chosen_index=0,
        h_meter=0.12,
        phi_voice=0.75,
    )

    rep_prob = resonance.compute_r_tau_step(st_prob, tau=0.02, tau_high=0.25)

    exp_calls = 0
    real_exp = math.exp

    def counted_exp(x: float) -> float:
        nonlocal exp_calls
        exp_calls += 1
        return real_exp(x)

    monkeypatch.setattr(engine.math, "exp", counted_exp)
    monkeypatch.setattr(resonance.math, "exp", counted_exp)
    rep_logit = resonance.compute_r_tau_step(st_logit, tau=0.02, tau_high=0.25)

    # 1 exp per element of logits_prev + 1 exp per element of logits_curr + 2 scalar exps in R_tau formula
    assert exp_calls == len(logits_prev) + len(logits_curr) + 2
    assert abs(rep_prob["r_tau"] - rep_logit["r_tau"]) < 1e-12
    assert rep_logit["fast_map_crossover"] is True

    seq = resonance.compute_r_tau_sequence([st_logit], tau=0.02, tau_high=0.25)
    assert abs(seq["r_tau_total"] - rep_logit["r_tau"]) < 1e-12
    assert seq["fast_map_crossovers"] == [0]


def test_n400_leap_and_fast_map_crossover_and_polysemy_vs_word_salad() -> None:
    # N400 Leap regimes
    probs_cliche = engine.normalize_probs([0.70] + [0.01] * 30)
    assert resonance.n400_leap(probs_cliche, chosen_index=0)["leap"] == 0
    assert resonance.n400_leap(probs_cliche, chosen_index=0)["regime"] == "cliche"

    probs_sweet = engine.normalize_probs([0.08] * 12 + [0.01] * 4)
    leap_sweet = resonance.n400_leap(probs_sweet, chosen_index=12)
    assert leap_sweet["leap"] == 12
    assert leap_sweet["regime"] == "sweet_spot_poetic_turn"

    # Fast-Map Crossover
    p_open = [1.0 / 32] * 32  # A_0.02 = 32, A_0.25 = 0
    p_sharp = engine.normalize_probs([0.50, 0.15, 0.10] + [0.005] * 50)  # A_0.02 = 3, A_0.25 = 1
    fmc = resonance.detect_fast_map_crossover(p_open, p_sharp, tau_low=0.02, tau_high=0.25)
    assert fmc["delta_a_low"] == 29
    assert fmc["crystallized"] is True
    assert fmc["crossover"] is True

    # Separating Polysemy from Word Salad and Cliche at tau = 0.02 (cap = 49)
    word_salad = [1.0 / 80] * 80
    cliche = [0.85] + [0.15 / 79] * 79
    polysemy = [0.09] * 7 + [0.37 / 73] * 73
    assert resonance.classify_semantic_regime(word_salad, tau=0.02)["regime"] == "word_salad"
    assert resonance.classify_semantic_regime(cliche, tau=0.02)["regime"] == "cliche"
    assert resonance.classify_semantic_regime(polysemy, tau=0.02)["regime"] == "polysemy"


def test_creative_naming_headlines_poems_and_edge_inputs() -> None:
    # Empty & punctuation-only inputs
    empty_rep = resonance.score_text_resonance("   ... --- !!!  ")
    assert empty_rep["empty_input"] is True
    assert empty_rep["word_count"] == 0
    assert empty_rep["r_total"] == 0.0

    # 1-word input
    one_word = resonance.score_text_resonance("Swellmark")
    assert one_word["empty_input"] is False
    assert one_word["word_count"] == 1
    assert one_word["fast_map_crossovers"] == []

    # Lively brand naming & luxury headline vs flat cliche
    evocative_name = resonance.score_text_resonance("Amber Tide Atelier")
    flat_name = resonance.score_text_resonance("Best Quality Product")
    assert evocative_name["r_total"] > flat_name["r_total"]
    assert evocative_name["r_mean_100"] > flat_name["r_mean_100"]

    poem = (
        "Silver harbor holds the tide\n"
        "Lanterns wake where rivers glide\n"
        "Quiet granite keeps the light"
    )
    poem_rep = resonance.score_text_resonance(poem)
    assert poem_rep["word_count"] == 15
    assert poem_rep["r_tau_total"] > 0.0
    assert len(poem_rep["chill_peaks"]) >= 1
    assert len(poem_rep["fast_map_crossovers"]) >= 1
