"""Tests for the limits that protect the online demo."""
from jarvis.ratelimit import DailyCap, RateLimiter


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_actions_are_allowed_up_to_the_limit_and_then_refused():
    limiter = RateLimiter(3, 60, clock=FakeClock())
    assert [limiter.allow("visitor") for _ in range(5)] == [True, True, True, False, False]


def test_each_key_has_its_own_allowance():
    limiter = RateLimiter(1, 60, clock=FakeClock())
    assert limiter.allow("alice") is True
    assert limiter.allow("bob") is True
    assert limiter.allow("alice") is False


def test_the_allowance_comes_back_when_the_time_window_has_passed():
    clock = FakeClock()
    limiter = RateLimiter(2, 60, clock=clock)
    limiter.allow("v")
    limiter.allow("v")
    assert limiter.allow("v") is False
    clock.advance(61)
    assert limiter.allow("v") is True


def test_the_window_slides_instead_of_resetting_all_at_once():
    clock = FakeClock()
    limiter = RateLimiter(2, 60, clock=clock)
    limiter.allow("v")            # at 0 seconds
    clock.advance(40)
    limiter.allow("v")            # at 40 seconds
    clock.advance(25)             # 65 seconds: the first one has expired, the second has not
    assert limiter.allow("v") is True
    assert limiter.allow("v") is False


def test_a_refused_action_is_not_counted():
    clock = FakeClock()
    limiter = RateLimiter(1, 60, clock=clock)
    limiter.allow("v")
    for _ in range(10):
        limiter.allow("v")        # refused again and again
    clock.advance(61)
    assert limiter.allow("v") is True


def test_old_keys_are_forgotten_so_memory_cannot_grow_forever():
    clock = FakeClock()
    limiter = RateLimiter(1, 60, clock=clock, max_keys=5)
    for number in range(5):
        limiter.allow(f"visitor-{number}")
    clock.advance(120)
    limiter.allow("newcomer")
    limiter.allow("another")
    assert len(limiter._hits) <= 5


def test_too_many_active_keys_are_cleared_as_a_last_resort():
    limiter = RateLimiter(1, 60, clock=FakeClock(), max_keys=3)
    for number in range(10):
        limiter.allow(f"visitor-{number}")
    assert len(limiter._hits) <= 3


def test_daily_cap_counts_up_to_the_limit():
    cap = DailyCap(3, today=lambda: "2026-12-24")
    assert [cap.take() for _ in range(5)] == [True, True, True, False, False]


def test_daily_cap_starts_again_the_next_day():
    day = ["2026-12-24"]
    cap = DailyCap(1, today=lambda: day[0])
    assert cap.take() is True
    assert cap.take() is False
    day[0] = "2026-12-25"
    assert cap.take() is True


def test_a_cap_of_zero_always_refuses():
    assert DailyCap(0).take() is False
