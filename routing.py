"""Business rules for the call: who is calling and where the call should go.

Nothing here depends on audio or on the language model, so every rule can be
tested without making a call. All customers and contracts are fictional.
"""

import re
from dataclasses import dataclass

MAX_ATTEMPTS = 2  # after this many failed attempts, a person takes the call


@dataclass(frozen=True)
class Contract:
    number: str
    first_name: str
    product: str
    overdue: bool


CONTRACTS = {
    c.number: c
    for c in (
        Contract("1001", "Anna", "personal loan", overdue=True),
        Contract("1002", "Brian", "credit card", overdue=False),
        Contract("1003", "Carla", "car loan", overdue=True),
    )
}

# What the caller wants -> team that handles it
TEAMS = {
    "negotiate_debt": "collections",
    "payment_already_made": "payments",
    "dispute_charge": "disputes",
    "cancel_contract": "retention",
    "general_question": "customer_care",
}
FALLBACK_TEAM = "customer_care"

_WORD_DIGITS = {
    "zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3",
    "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_REPEATS = {"double": 2, "triple": 3}


def parse_contract_number(spoken: str) -> str:
    """Turn what speech recognition returned into digits.

    People say the same number in different ways: "1001", "10-01",
    "one zero zero one", "one double oh one".
    """
    digits = []
    repeat = 1
    for token in re.findall(r"[a-z]+|\d", spoken.lower()):
        if token in _REPEATS:
            repeat = _REPEATS[token]
            continue
        digit = token if token.isdigit() else _WORD_DIGITS.get(token)
        if digit:
            digits.append(digit * repeat)
        repeat = 1
    return "".join(digits)


@dataclass
class Call:
    """State of one phone call."""

    contract: Contract | None = None
    team: str | None = None
    failed_lookups: int = 0
    unclear_intents: int = 0

    def identify(self, spoken_number: str) -> dict:
        """Find the contract, or say what the bot should do next."""
        contract = CONTRACTS.get(parse_contract_number(spoken_number))
        if contract:
            self.contract = contract
            return {
                "status": "found",
                "first_name": contract.first_name,
                "product": contract.product,
                "has_overdue_balance": contract.overdue,
            }

        self.failed_lookups += 1
        if self.failed_lookups >= MAX_ATTEMPTS:
            return self._transfer(FALLBACK_TEAM, "contract not found")
        return {"status": "not_found", "next": "ask the caller to repeat it digit by digit"}

    def route(self, intent: str, caller_confirmed: bool) -> dict:
        """Transfer only when the intent is known and the caller confirmed it.

        A wrong guess sends the caller to the wrong team, so an unclear or
        unconfirmed intent costs one more question instead of a bad transfer.
        """
        if intent not in TEAMS:
            self.unclear_intents += 1
            if self.unclear_intents >= MAX_ATTEMPTS:
                return self._transfer(FALLBACK_TEAM, "intent unclear")
            return {"status": "unclear", "next": "ask one short question about what they need"}

        if not caller_confirmed:
            return {"status": "needs_confirmation", "next": "repeat the request and ask yes or no"}

        if self.contract is None and intent != "general_question":
            return {"status": "needs_contract", "next": "ask for the contract number"}

        return self._transfer(TEAMS[intent], intent)

    def _transfer(self, team: str, reason: str) -> dict:
        self.team = team
        return {"status": "transfer", "team": team, "reason": reason}
