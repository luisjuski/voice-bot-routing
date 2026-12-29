from pathlib import Path

import pytest

from routing import TEAMS, Call, parse_contract_number


@pytest.mark.parametrize(
    "spoken",
    [
        "1001",
        "10-01",
        "1 0 0 1.",
        "one zero zero one",
        "One, oh, oh, one",
        "one double zero one",
        "my contract is 1001",
    ],
)
def test_same_number_said_in_different_ways(spoken):
    assert parse_contract_number(spoken) == "1001"


def test_known_contract_is_identified_without_revealing_amounts():
    result = Call().identify("one zero zero one")
    assert result["status"] == "found"
    assert result["first_name"] == "Anna"
    assert "amount" not in result


def test_second_failed_lookup_goes_to_a_person():
    call = Call()
    assert call.identify("9999")["status"] == "not_found"
    assert call.identify("9998")["team"] == "customer_care"


@pytest.mark.parametrize(
    ("intent", "team"),
    [
        ("negotiate_debt", "collections"),
        ("payment_already_made", "payments"),
        ("dispute_charge", "disputes"),
        ("cancel_contract", "retention"),
        ("general_question", "customer_care"),
    ],
)
def test_confirmed_intent_reaches_the_right_team(intent, team):
    call = Call()
    call.identify("1001")
    assert call.route(intent, caller_confirmed=True)["team"] == team


def test_unconfirmed_intent_is_never_transferred():
    call = Call()
    call.identify("1001")
    assert call.route("negotiate_debt", caller_confirmed=False)["status"] == "needs_confirmation"
    assert call.team is None


def test_unclear_intent_asks_once_then_goes_to_a_person():
    call = Call()
    call.identify("1001")
    assert call.route("unclear", caller_confirmed=False)["status"] == "unclear"
    assert call.route("unclear", caller_confirmed=False)["team"] == "customer_care"


def test_contract_is_required_before_debt_topics():
    assert Call().route("negotiate_debt", caller_confirmed=True)["status"] == "needs_contract"


def test_general_question_does_not_need_a_contract():
    assert Call().route("general_question", caller_confirmed=True)["team"] == "customer_care"


def test_every_intent_is_described_to_the_language_model():
    bot_source = (Path(__file__).parent.parent / "bot.py").read_text(encoding="utf-8")
    assert [intent for intent in TEAMS if intent not in bot_source] == []
