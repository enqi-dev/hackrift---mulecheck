"""MuleCheck API. Run from the repo root:

    pip install -r backend/requirements.txt
    uvicorn backend.main:app --reload --port 8000

Then open http://localhost:8000/docs to try it in the browser.
"""
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .service import MuleCheckService

app = FastAPI(title="MuleCheck API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

service = MuleCheckService()   # trains once at start-up (a few seconds)


class CheckRequest(BaseModel):
    text: str
    handle: Optional[str] = None   # recruiter's @handle or phone, if known


@app.get("/health")
def health():
    return {"ok": True, "training_rows": len(service.engine.df)}


@app.post("/check")
def check(req: CheckRequest):
    return service.check(req.text, req.handle)


@app.post("/report")
def report(req: CheckRequest):
    return service.report(req.text, req.handle, channel="web")


@app.get("/stats")
def stats():
    return service.store.stats()
