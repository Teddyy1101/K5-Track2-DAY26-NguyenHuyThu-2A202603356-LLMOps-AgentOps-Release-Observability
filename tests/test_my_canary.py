"""B1 — test tự viết cho StickyRouter: ticket đang mở không được đổi bundle giữa chừng."""

from lab.canary import StickyRouter

SESSIONS = [f"ticket-{i:03d}" for i in range(200)]


def _open_all(router):
    return {s: router.assign(s) for s in SESSIONS}


def test_ramp_up_never_moves_an_open_session():
    """5% -> 25% -> 50%: mọi session đã mở giữ nguyên cohort, dù bucket của nó nay đã nằm dưới tỉ lệ mới."""
    router = StickyRouter()
    router.set_percent(5)
    first = _open_all(router)
    would_flip = [s for s in SESSIONS if first[s] == "stable" and router.bucket(s) < 50]
    assert would_flip, "cần có session sẽ bị lật nếu bốc thăm lại, nếu không test này vô nghĩa"
    for percent in (25, 50):
        router.set_percent(percent)
        assert _open_all(router) == first


def test_new_sessions_follow_current_percent():
    router = StickyRouter()
    router.set_percent(25)
    assert _open_all(router) == {s: "canary" if router.bucket(s) < 25 else "stable" for s in SESSIONS}


def test_abort_drains_canary_and_sends_new_sessions_to_stable():
    router = StickyRouter()
    router.set_percent(50)
    before = _open_all(router)
    drained = router.abort()
    assert drained == sorted(s for s, c in before.items() if c == "canary") and drained
    assert _open_all(router) == before                       # session đang mở vẫn giữ bundle để drain
    router.set_percent(100)                                  # lỡ tay tăng lại tỉ lệ sau abort
    assert all(router.assign(f"new-{i}") == "stable" for i in range(50))


def test_closed_session_is_not_drained_and_is_reassigned():
    router = StickyRouter()
    router.set_percent(100)
    router.assign("a"), router.assign("b")
    router.end_session("a")
    assert router.abort() == ["b"]
    assert router.assign("a") == "stable"
