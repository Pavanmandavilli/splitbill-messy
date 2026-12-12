import pytest
from fastapi.testclient import TestClient

from app.db import insert_expense
from app.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", str(tmp_path / "contract.db"))
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def dinner(client):
    response = client.post(
        "/groups", json={"name": "Dev's dinner", "participants": ["Dev", "O'Brien", "Asha"]}
    )
    assert response.status_code == 201
    group = response.json()
    assert client.get(f"/groups/{group['id']}").json() == group
    return f"/groups/{group['id']}"


@pytest.mark.parametrize(
    ("participants", "amount", "expected"),
    [
        (None, "100.00", {"Dev": "34.00", "O'Brien": "33.00"}),
        ([], "100.00", {"Dev": "34.00", "O'Brien": "33.00"}),
        (["O'Brien", "Dev", "Asha"], "100.00", {"Dev": "33.00", "O'Brien": "34.00"}),
        (["Dev", "O'Brien", "Asha"], "100.50", {"Dev": "34.00", "O'Brien": "33.50"}),
        (["Asha"], "10.25", {}),
    ],
)
def test_settlement(client, dinner, participants, amount, expected):
    expense = {"payer": "Asha", "amount": amount, "description": "Chef's special"}
    if participants is not None:
        expense["participants"] = participants

    response = client.post(f"{dinner}/expenses", json=expense)
    assert response.status_code == 201
    assert response.json()["description"] == "Chef's special"

    transfers = client.get(f"{dinner}/settlement").json()["transfers"]
    assert len(transfers) == len(expected)
    assert all(transfer["to"] == "Asha" for transfer in transfers)
    assert {transfer["from"]: transfer["amount"] for transfer in transfers} == expected


@pytest.mark.parametrize(
    "change",
    [
        {"amount": "nan"},
        {"amount": "inf"},
        {"amount": "1.001"},
        {"amount": "-1.00"},
        {"amount": "0.00"},
        {"amount": 10},
        {"amount": None},
        {"payer": "Unknown"},
        {"description": 10},
        {"participants": "Dev"},
        {"participants": ["Unknown"]},
        {"participants": [" "]},
        {"participants": ["Dev", "Dev"]},
    ],
)
def test_invalid_expense(client, dinner, change):
    expense = {"payer": "Asha", "amount": "10.00", "description": "dinner"} | change
    assert client.post(f"{dinner}/expenses", json=expense).status_code in (400, 422)
    assert client.get(f"{dinner}/settlement").json() == {"transfers": []}


@pytest.mark.parametrize(
    "name, participants",
    [(" ", ["Dev"]), ("Dinner", [" "]), ("Dinner", []), ("Dinner", ["Dev", "Dev"])],
)
def test_invalid_group(client, name, participants):
    response = client.post("/groups", json={"name": name, "participants": participants})
    assert response.status_code in (400, 422)


def test_missing_group(client):
    for path in ("/groups/999", "/groups/999/settlement", "/groups/999/summary"):
        assert client.get(path).status_code == 404
    response = client.post("/groups/999/expenses", json={"payer": "Asha", "amount": "10.00"})
    assert response.status_code == 404


def test_summary(client, dinner, monkeypatch):
    assert client.get(f"{dinner}/summary").json() == {"summary": "Dev's dinner is settled"}

    response = client.post(
        f"{dinner}/expenses", json={"payer": "Asha", "amount": "10.00", "participants": ["Dev"]}
    )
    assert response.status_code == 201
    assert response.json()["description"] == ""

    monkeypatch.delenv("CURRENCY", raising=False)
    assert client.get(f"{dinner}/summary").json() == {
        "summary": "Dev's dinner | Dev pays Asha Rs 10.00"
    }
    monkeypatch.setenv("CURRENCY", "INR")
    assert client.get(f"{dinner}/summary").json() == {
        "summary": "Dev's dinner | Dev pays Asha INR 10.00"
    }


def test_settles_existing_records(client, dinner):
    group_id = int(dinner.rsplit("/", 1)[1])
    insert_expense(group_id, "Asha", "nan", "", ["Dev"])
    insert_expense(group_id, "Asha", "inf", "", ["Dev"])
    insert_expense(group_id, "Asha", "10.00", "", ["Dev", "O'Brien"])
    insert_expense(group_id, "O'Brien", "7.00", "", ["Dev"])

    settlement = client.get(f"{dinner}/settlement")
    assert settlement.status_code == 200
    assert settlement.json() == {
        "transfers": [
            {"from": "Dev", "to": "O'Brien", "amount": "2.00"},
            {"from": "Dev", "to": "Asha", "amount": "10.00"},
        ]
    }
    assert client.get(f"{dinner}/summary").status_code == 200
