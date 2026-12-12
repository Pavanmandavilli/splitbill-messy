from decimal import Decimal

from app.config import currency_label, database_path
from app.currency_utils import as_money
from app.exceptions import swallow
from app.settlement_engine import balances_for


def test_configuration_defaults_and_overrides(monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert database_path() == "splitbill.db"
    assert currency_label() == "Rs"

    monkeypatch.setenv("SPLITBILL_DB", "custom.db")
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert database_path() == "custom.db"
    assert currency_label() == "INR"


def test_money_formatter_preserves_input_type():
    assert as_money("Rs 12.5") == "12.50"
    assert as_money(12.5) == 12.5


def test_balances_are_expressed_in_rupees():
    expenses = [{"payer": "Asha", "amount": "10.01", "participants": ["Dev"]}]
    assert balances_for(expenses, ["Dev", "Asha"]) == {
        "Dev": Decimal("-10.01"),
        "Asha": Decimal("10.01"),
    }


def test_legacy_error_wrapper_passes_results_and_handles_errors():
    @swallow
    def divide(divisor):
        return 12 / divisor

    assert divide(3) == 4
    error = divide(0)
    assert error.status_code == 500
    assert error.body == b'{"detail":"something broke"}'
