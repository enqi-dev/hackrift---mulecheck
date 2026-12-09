"""MuleCheck API. Run from the repo root:

    pip install -r backend/requirements.txt
    uvicorn backend.main:app --reload --port 8000

Then open http://localhost:8000/docs to try it in the browser.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .engine import MuleCheckEngine

app = FastAPI(title="MuleCheck API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

engine = MuleCheckEngine()   # trains once at start-up (a few seconds)


class CheckRequest(BaseModel):
    text: str


@app.get("/health")
def health():
    return {"ok": True, "training_rows": len(engine.df)}


@app.post("/check")
def check(req: CheckRequest):
    return engine.check(req.text)
