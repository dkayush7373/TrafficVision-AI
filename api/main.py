from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBearer

from src.access import role
from src.config import load
from src.database import Database

load()  # Validate configuration and load .env before the first authentication attempt.
app = FastAPI(title="Traffic AI · Educational demo")
auth = HTTPBearer()


def identify(credentials=Depends(auth)):
    who = role(credentials.credentials)
    if not who:
        raise HTTPException(401, "Invalid token")
    return who


def storage():
    db = Database(load())
    try:
        yield db
    finally:
        db.db.close()


@app.get("/counts")
def counts(who=Depends(identify), db=Depends(storage)):
    return db.counts()


@app.get("/cameras")
def cameras(who=Depends(identify), db=Depends(storage)):
    return [
        dict(r)
        for r in db.db.execute(
            "SELECT cameras.id,name,lat,lon,ts,vehicles,people FROM cameras LEFT JOIN live USING(id)"
        )
    ]


@app.get("/violations")
def events(who=Depends(identify), db=Depends(storage)):
    return [
        {
            k: v
            for k, v in r.items()
            if k not in ("plate", "image_path", "clip_path") or who == "reviewer"
        }
        for r in db.events()
    ]


@app.post("/violations/{key}/review")
def review(
    key: int,
    status: Literal["approved", "rejected"],
    who=Depends(identify),
    db=Depends(storage),
):
    if who != "reviewer":
        raise HTTPException(403, "Reviewer required")
    try:
        db.review(key, status)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    return {"id": key, "status": status}
