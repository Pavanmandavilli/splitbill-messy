from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.db import get_group, insert_group
from app.models import group_payload

router = APIRouter()


def _require_name(payload):
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise HTTPException(status_code=400, detail="Group name cannot be blank")
    people = payload.get("participants")
    if not isinstance(people, list) or not people:
        raise HTTPException(status_code=400, detail="Provide at least one participant")
    seen = set()
    for person in people:
        if not isinstance(person, str) or not person.strip():
            raise HTTPException(status_code=400, detail="Participant names cannot be blank")
        if person in seen:
            raise HTTPException(status_code=400, detail="Participant names must be unique")
        seen.add(person)
    return name, people


def require_group(group_id):
    group = get_group(group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return group


@router.post("/groups")
def post_group(payload: dict):
    name, participants = _require_name(payload)
    group_id = insert_group(name, participants)
    return JSONResponse(status_code=201, content=group_payload(group_id, name, participants))


@router.get("/groups/{group_id}")
def read_group(group_id: int):
    return JSONResponse(content=require_group(group_id))
