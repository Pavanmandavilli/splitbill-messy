from decimal import Decimal

from app.currency_utils import format_paise, parse_amount
from app.models import transfer_payload


def _balances_in_paise(expenses, members):
    balances = dict.fromkeys(members, 0)
    for expense in expenses:
        stored_amount = expense["amount"]
        # The starter accepted these values and stored them as text.
        if stored_amount in {"nan", "inf"}:
            continue
        amount = parse_amount(stored_amount)
        participants = expense.get("participants") or members
        rupees, paise = divmod(amount, 100)
        share, extra_rupees = divmod(rupees, len(participants))
        balances[expense["payer"]] += amount
        for index, person in enumerate(participants):
            balances[person] -= share * 100
            if index < extra_rupees:
                balances[person] -= 100
            elif index == extra_rupees:
                # Assign any fractional remainder to the next participant in order.
                balances[person] -= paise
    return balances


def balances_for(expenses, members):
    return {
        member: Decimal(format_paise(balance))
        for member, balance in _balances_in_paise(expenses, members).items()
    }


def settle(expenses, members):
    balances = _balances_in_paise(expenses, members)
    debtors = sorted((-amount, name) for name, amount in balances.items() if amount < 0)
    creditors = sorted((amount, name) for name, amount in balances.items() if amount > 0)
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        transfers.append(transfer_payload(debtor, creditor, format_paise(paid)))
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
