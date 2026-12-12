"""Test tự viết cho các trường hợp biên của digest, gate, release và PSI."""

import json

import pytest

from lab.bundle import compute_digest
from lab.drift import psi
from lab.gate import QUALITY_CHECKS, REQUIRED_METRICS, decide
from lab.release import AUDIT_FIELDS
from test_public import BUNDLE, _run

OVERRIDE = {"name": "emergency-promotion-v1", "reason": "sales cần gấp", "ticket": "INC-1"}


def _reversed_keys(x):
    if isinstance(x, dict):
        return {k: _reversed_keys(x[k]) for k in reversed(list(x))}
    return [_reversed_keys(i) for i in x] if isinstance(x, list) else x


def test_digest_ignores_nested_key_order():
    assert compute_digest(_reversed_keys(BUNDLE)) == compute_digest(BUNDLE)


@pytest.mark.parametrize("field,value", [("model", "logix-pro"), ("prompt", "khác"), ("tools", []), ("params", {})])
def test_digest_changes_with_every_pinned_field(field, value):
    assert compute_digest({**BUNDLE, field: value}) != compute_digest(BUNDLE)


@pytest.mark.parametrize("side", ["baseline", "candidate"])
@pytest.mark.parametrize("key", REQUIRED_METRICS)
@pytest.mark.parametrize("how", ["none", "absent"])
def test_missing_metric_is_inconclusive(policy, metrics, side, key, how):
    m = {"baseline": metrics(), "candidate": metrics()}
    if how == "none":
        m[side][key] = None
    else:
        del m[side][key]
    g = decide(m["baseline"], m["candidate"], policy)
    assert g["decision"] == "INCONCLUSIVE" and any(side in r and key in r for r in g["reasons"])


def test_missing_evidence_beats_fail(policy, metrics):
    g = decide(metrics(), metrics(judge_coverage=0.5, tool_error_rate=1.0), policy)
    assert g["decision"] == "INCONCLUSIVE"


def test_zero_baseline_denominator_is_inconclusive(policy, metrics):
    assert decide(metrics(cost_per_item_usd=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(p95_latency_ms=0.0), metrics(), policy)["decision"] == "INCONCLUSIVE"


def test_small_drop_above_any_absolute_bar_still_fails(policy, metrics):
    g = decide(metrics(score=0.95), metrics(score=0.92), policy)
    assert g["decision"] == "FAIL" and len(g["reasons"]) == 1 and "score_drop" in g["reasons"][0]


def test_exact_thresholds_pass(policy, metrics):
    g = decide(metrics(score=0.90), metrics(score=0.88, json_valid_rate=0.95, tool_error_rate=0.05, n=15,
                                            judge_coverage=0.9, p95_latency_ms=1300.0, cost_per_item_usd=0.0002), policy)
    assert g["decision"] == "PASS"


def test_all_checks_reported_when_everything_fails(policy, metrics):
    g = decide(metrics(), metrics(score=0.1, json_valid_rate=0.1, tool_error_rate=0.9, p95_latency_ms=9e3,
                                  cost_per_item_usd=1.0), policy)
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS) and len(g["reasons"]) == 5


def test_inconclusive_pauses_without_touching_production(tmp_path, policy):
    reg, rec = _run(tmp_path, policy, "INCONCLUSIVE")
    assert rec["action"] == "paused" and reg.labels["production"] == 1 and 2 in reg.versions


@pytest.mark.parametrize("decision", ["FAIL", "INCONCLUSIVE"])
def test_valid_override_promotes_and_is_audited(tmp_path, policy, decision):
    reg, rec = _run(tmp_path, policy, decision, override=OVERRIDE)
    assert rec["action"] == "override-promoted" and rec["decision"] == decision
    assert reg.labels["production"] == rec["production_version_after"] == 2
    line = json.loads((tmp_path / "audit.jsonl").read_text(encoding="utf-8"))
    assert set(line) == set(AUDIT_FIELDS) and line["override"] == OVERRIDE and line["baseline_version"] == 1


@pytest.mark.parametrize("bad", [{"name": "yolo"}, {"reason": ""}, {"reason": "  "}, {"ticket": None}])
def test_invalid_override_leaves_no_trace(tmp_path, policy, bad):
    with pytest.raises(ValueError):
        _run(tmp_path, policy, "FAIL", override={**OVERRIDE, **bad})
    assert not (tmp_path / "audit.jsonl").exists()


def test_psi_zero_symmetric_and_handles_missing_category():
    e, a = {"x": 0.5, "y": 0.5}, {"x": 0.9, "z": 0.1}
    assert psi(e, e) == 0
    assert psi(e, a) == pytest.approx(psi(a, e)) and psi(e, a) > 0.2
