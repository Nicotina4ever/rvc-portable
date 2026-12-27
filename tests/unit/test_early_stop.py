"""Test del rilevamento overtraining."""

from __future__ import annotations

from app.training.early_stop import OvertrainTracker


def test_improvements_reset_streak_and_set_best():
    tracker = OvertrainTracker(patience=3, min_delta=0.004)
    first = tracker.update(1, 5.0, 4.0)
    assert first["new_best_g"] and first["best_g_epoch"] == 1
    second = tracker.update(2, 4.9, 3.9)
    assert second["new_best_g"] and second["best_g"] == 4.9
    third = tracker.update(3, 4.8, 3.8)
    assert third["stop"] is False
    assert third["streak_g"] == 0 and third["best_g_epoch"] == 3


def test_stops_after_patience_without_improvement():
    tracker = OvertrainTracker(patience=2, min_delta=0.004)
    tracker.update(1, 5.0, 4.0)
    second = tracker.update(2, 4.999, 3.999)  # miglioramento sotto min_delta: non conta
    assert second["stop"] is False
    third = tracker.update(3, 5.0, 4.0)
    assert third["stop"] is True
    assert third["reason"] == "generator"
    assert third["best_g_epoch"] == 1


def test_discriminator_stops_at_double_patience():
    tracker = OvertrainTracker(patience=1, min_delta=0.004)
    tracker.update(1, 5.0, 4.0)
    result = tracker.update(2, 4.0, 4.0)
    assert result["stop"] is False
    assert result["streak_d"] == 1
    result = tracker.update(3, 3.0, 4.0)
    assert result["stop"] is True
    assert result["reason"] == "discriminator"
    assert result["streak_g"] == 0


def test_state_round_trip_and_reset_equivalence():
    tracker = OvertrainTracker(patience=5, min_delta=0.01)
    tracker.update(1, 5.0, 4.0)
    tracker.update(2, 5.1, 4.1)
    restored = OvertrainTracker.from_dict(tracker.to_dict())
    assert restored.state.best_g == 5.0
    assert restored.state.streak_g == 1
    assert restored.state.best_g_epoch == 1
    assert restored.patience == 5 and restored.min_delta == 0.01


def test_no_false_improvement_when_equal():
    tracker = OvertrainTracker(patience=1, min_delta=0.0)
    tracker.update(1, 5.0, 4.0)
    result = tracker.update(2, 5.0, 4.0)
    assert result["new_best_g"] is False
    assert result["stop"] is True
