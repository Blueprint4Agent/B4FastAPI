from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app.modules.billing.common.domain.records import Schedule, SubscriptionData
from app.modules.billing.subscription.domain.policy import SubscriptionPolicy
from app.modules.billing.subscription.domain.subscription import PlanChange, Subscription
from app.modules.billing.subscription.exceptions import ChangeConflict

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def current():
    return Subscription(
        plan="monthly",
        status="active",
        current_period_end=int(NOW.timestamp()) + 61,
        can_manage=True,
        change_version="v1",
    )


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        ("free", PlanChange("cancel", "free")),
        ("keep", PlanChange("resume", "keep")),
        ("monthly", PlanChange("resume", "keep")),
        ("pro_annual", PlanChange("upgrade", "pro_annual")),
        ("annual", PlanChange("schedule", "annual")),
    ],
)
def test_plan_change_selects_action(current, requested, expected):
    assert current.plan_change(requested, "v1", NOW) == expected


def test_renewal_cutoff_preserves_cancellation_and_resume(current):
    current.current_period_end = int(NOW.timestamp()) + 60
    for plan in ("annual", "pro_monthly", "monthly"):
        with pytest.raises(ChangeConflict):
            current.plan_change(plan, "v1", NOW)
    assert current.plan_change("free", "v1", NOW).action == "cancel"
    assert current.plan_change("keep", "v1", NOW).action == "resume"


def test_recovery_requires_a_paid_request_and_matching_version(current):
    assert not current.needs_schedule_recovery("schedule", "annual")
    current.can_manage = False
    assert current.needs_schedule_recovery("schedule", "annual")
    assert not current.needs_schedule_recovery(None, "annual")
    assert not current.needs_schedule_recovery("schedule", "free")
    with pytest.raises(ChangeConflict):
        current.require_change_version("v1")
    current.can_manage = True
    with pytest.raises(ChangeConflict):
        current.require_change_version("stale")


@pytest.mark.parametrize("mismatch", [{"id": "other"}, {"customer": "other"}, {"annotated": True}])
def test_recovery_rejects_unrelated_or_modified_schedule(mismatch):
    subscription = SubscriptionData(id="one", schedule="schedule", customer="customer")
    schedule = Schedule(id="schedule", customer="customer")
    schedule = replace(schedule, **mismatch)
    with pytest.raises(ChangeConflict):
        SubscriptionPolicy.before_schedule_creation(schedule, subscription)


def test_recovery_preserves_original_schedule_for_replay():
    subscription = SubscriptionData(id="one", schedule="schedule", customer="customer")
    schedule = Schedule(id="schedule", customer="customer")
    original = SubscriptionPolicy.before_schedule_creation(schedule, subscription)
    assert original.schedule is None
    assert subscription.schedule == "schedule"
    with pytest.raises(ChangeConflict):
        SubscriptionPolicy.require_matching_schedule(replace(schedule, id="other"), subscription)


def test_change_requires_exactly_one_subscription():
    record = SubscriptionData(id="one")
    assert SubscriptionPolicy.single_for_change([record]) is record
    for records in ([], [record, SubscriptionData(id="two")]):
        with pytest.raises(ChangeConflict):
            SubscriptionPolicy.single_for_change(records)
