from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.currency_utils import format_paise, parse_amount
from app.db import insert_expense, list_expenses
from app.models import expense_payload
from app.notifications import format_summary
from app.routes_groups import require_group
from app.settlement_engine import settle

router = APIRouter()


def _require_amount(raw_amount):
    try:
        amount = parse_amount(raw_amount)
    except ValueError:
        raise HTTPException(
            status_code=400, detail="Use a rupee string with two decimal places"
        ) from None
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    return format_paise(amount)


def _check_expense(payload, members):
    payer = payload.get("payer")
    if not isinstance(payer, str) or payer not in members:
        raise HTTPException(status_code=400, detail="Payer must be a group member")
    amount = _require_amount(payload.get("amount"))
    description = payload.get("description")
    if description is None:
        description = ""
    if not isinstance(description, str):
        raise HTTPException(status_code=400, detail="Description must be a string")
    chosen = payload.get("participants")
    if chosen is None or chosen == []:
        chosen = members
    if not isinstance(chosen, list):
        raise HTTPException(status_code=400, detail="Participants must be a list")
    seen = set()
    for person in chosen:
        if not isinstance(person, str) or person not in members:
            raise HTTPException(
                status_code=400, detail="Expense participants must be group members"
            )
        if person in seen:
            raise HTTPException(status_code=400, detail="Expense participants must be unique")
        seen.add(person)
    return payer, amount, description.strip(), chosen


@router.post("/groups/{group_id}/expenses")
def post_expense(group_id: int, payload: dict):
    group = require_group(group_id)
    payer, amount, description, participants = _check_expense(payload, group["participants"])
    expense_id = insert_expense(group_id, payer, amount, description, participants)
    return JSONResponse(
        status_code=201,
        content=expense_payload(expense_id, payer, amount, description, participants),
    )


@router.get("/groups/{group_id}/settlement")
def read_settlement(group_id: int):
    group = require_group(group_id)
    expenses = list_expenses(group_id)
    return JSONResponse(content={"transfers": settle(expenses, group["participants"])})


@router.get("/groups/{group_id}/summary")
def read_summary(group_id: int):
    group = require_group(group_id)
    transfers = settle(list_expenses(group_id), group["participants"])
    return JSONResponse(content={"summary": format_summary(group["name"], transfers)})
