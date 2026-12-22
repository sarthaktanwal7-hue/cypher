"""Cypher API and page server."""

import datetime as dt
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import auth
from app import cypher_db as db
from app import mailer
from app import cypher_engine as engine
from app.extractor import OllamaConfig, available_models

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    db.validate_stored_evidence()
    yield


app = FastAPI(title="Cypher", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class AnalyzeRequest(BaseModel):
    repo_url: str
    topic: str = ""
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    max_threads: int = engine.DEFAULT_MAX_THREADS


class RadarRequest(BaseModel):
    title: str = ""
    body: str = ""
    pr_number: Optional[int] = None


class SignupRequest(BaseModel):
    email: str
    password: str
    remember: bool = True


class LoginRequest(BaseModel):
    email: str
    password: str
    remember: bool = True


class ForgotRequest(BaseModel):
    email: str


class ResetRequest(BaseModel):
    email: str
    code: str
    password: str


def _require_user(request: Request) -> dict:
    user = auth.user_for_token(request.cookies.get(auth.COOKIE_NAME))
    if not user:
        raise HTTPException(status_code=401, detail="Log in to continue.")
    return user


def _set_session_cookie(response: Response, token: str, remember: bool = True) -> None:
    cookie = dict(
        key=auth.COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
    )
    if remember:
        cookie["max_age"] = auth.session_max_age()
    response.set_cookie(**cookie)


def _clean_date(value: Optional[str], label: str) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        raise HTTPException(status_code=400, detail="%s must use YYYY-MM-DD." % label)
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=400, detail="%s is not a real date." % label)
    return value


def _require_analysis(analysis_id: str):
    analysis = db.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@app.get("/api/config")
def api_config():
    config = OllamaConfig.from_env()
    models = available_models(config)
    return JSONResponse(
        {
            "ollama_model": config.model,
            "ollama_ready": any(name == config.model or name.startswith(config.model) for name in models),
            "ollama_models": models,
            "ollama_base_url": config.base_url,
            "github_token_set": bool(engine.os.environ.get("GITHUB_TOKEN", "").strip()),
            "prompt_version": engine.PROMPT_VERSION,
            "local_ai_only": True,
            "embeddings": False,
        }
    )


@app.post("/api/auth/signup", status_code=201)
def api_signup(payload: SignupRequest):
    try:
        user = auth.signup(payload.email, payload.password)
    except auth.AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message)
    result = JSONResponse({"user": user}, status_code=201)
    _set_session_cookie(result, auth.create_session(user["id"]), payload.remember)
    return result


@app.post("/api/auth/login")
def api_login(payload: LoginRequest):
    try:
        user = auth.login(payload.email, payload.password)
    except auth.AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message)
    result = JSONResponse({"user": user})
    _set_session_cookie(result, auth.create_session(user["id"]), payload.remember)
    return result


@app.post("/api/auth/forgot")
def api_forgot(payload: ForgotRequest, request: Request):
    email = auth.normalize_email(payload.email)
    if not email or len(email) > 254 or not auth.EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    code = auth.create_reset_code(email)
    sent = bool(code) and mailer.send_reset_code(email, code)
    configured = mailer.is_configured()
    host = (request.url.hostname or "").lower()
    local = host in ("127.0.0.1", "localhost", "::1")
    body = {"ok": True, "email_configured": configured, "sent": sent}
    if sent:
        body["message"] = "We sent a 6-digit reset code to that email. It expires in 15 minutes."
    elif code and local:
        body["dev_code"] = code
        body["message"] = "Email sending is not set up on this server yet. Use the local code below. It expires in 15 minutes."
    else:
        body["message"] = "If an account exists for that email, a 6-digit reset code is on its way. It expires in 15 minutes."
        if not configured:
            body["message"] = "Password reset email is not set up on this server yet."
    return JSONResponse(body)


@app.post("/api/auth/reset")
def api_reset(payload: ResetRequest):
    try:
        user = auth.reset_password(payload.email, payload.code, payload.password)
    except auth.AuthError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message)
    result = JSONResponse({"user": user})
    _set_session_cookie(result, auth.create_session(user["id"]), True)
    return result


@app.post("/api/auth/logout")
def api_logout(request: Request):
    auth.delete_session(request.cookies.get(auth.COOKIE_NAME))
    result = JSONResponse({"ok": True})
    result.delete_cookie(auth.COOKIE_NAME, path="/")
    return result


@app.get("/api/auth/me")
def api_me(request: Request):
    user = auth.user_for_token(request.cookies.get(auth.COOKIE_NAME))
    return JSONResponse({"user": user})


@app.get("/api/analyses")
def api_analyses(request: Request):
    _require_user(request)
    return JSONResponse({"analyses": db.list_analyses(10)})


@app.post("/api/analyze", status_code=202)
def api_analyze(payload: AnalyzeRequest, request: Request):
    _require_user(request)
    try:
        repo, repo_url = engine.parse_repo_input(payload.repo_url)
    except engine.AnalysisError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    topic = (payload.topic or "").strip()[:120]
    date_from = _clean_date(payload.date_from, "Start date")
    date_to = _clean_date(payload.date_to, "End date")
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=400, detail="The start date must be before or equal to the end date.")
    max_threads = max(2, min(6, int(payload.max_threads or engine.DEFAULT_MAX_THREADS)))
    analysis_id = engine.new_analysis_id(repo)
    config = OllamaConfig.from_env()
    db.create_placeholder(
        analysis_id, repo, repo_url, topic, date_from, date_to, max_threads, config.model, engine.now_utc()
    )
    engine.start_analysis_job(
        analysis_id, repo, repo_url, topic, date_from, date_to, max_threads
    )
    return JSONResponse({"id": analysis_id, "status": "queued"}, status_code=202)


@app.get("/api/analyses/{analysis_id}/status")
def api_status(analysis_id: str, request: Request):
    _require_user(request)
    analysis = _require_analysis(analysis_id)
    return JSONResponse(
        {
            "id": analysis["id"],
            "status": analysis["status"],
            "stage": analysis["stage"],
            "progress": analysis["progress"],
            "error": analysis["error"],
            "repo": analysis["repo"],
        }
    )


@app.get("/api/analyses/{analysis_id}")
def api_analysis(analysis_id: str, request: Request):
    _require_user(request)
    return JSONResponse(_require_analysis(analysis_id))


@app.post("/api/analyses/{analysis_id}/replay", status_code=202)
def api_replay(analysis_id: str, request: Request):
    _require_user(request)
    parent = _require_analysis(analysis_id)
    if parent.get("status") != "complete":
        raise HTTPException(status_code=409, detail="Only a finished analysis can be replayed.")
    raw = db.get_raw(analysis_id)
    if not raw or not raw.get("threads"):
        raise HTTPException(status_code=409, detail="This analysis has no saved blind input.")
    config = OllamaConfig.from_env()
    new_id = engine.new_analysis_id(parent["repo"])
    db.create_placeholder(
        new_id,
        parent["repo"],
        parent["repo_url"],
        parent["topic"],
        parent["date_from"],
        parent["date_to"],
        parent["max_threads"] or len(raw["threads"]),
        config.model,
        engine.now_utc(),
        parent_id=analysis_id,
    )
    engine.start_analysis_job(
        new_id,
        parent["repo"],
        parent["repo_url"],
        parent["topic"],
        parent["date_from"],
        parent["date_to"],
        parent["max_threads"] or len(raw["threads"]),
        replay_raw=raw,
        parent_id=analysis_id,
        run_seed=parent["run_seed"],
    )
    return JSONResponse({"id": new_id, "status": "queued", "parent_id": analysis_id}, status_code=202)


@app.get("/api/analyses/{analysis_id}/seal")
def api_seal(analysis_id: str, request: Request):
    _require_user(request)
    _require_analysis(analysis_id)
    result = db.verify_seal(analysis_id)
    if not result:
        raise HTTPException(status_code=404, detail="This analysis has no blind-run seal.")
    return JSONResponse(result)


@app.get("/api/analyses/{analysis_id}/decisions")
def api_decisions(
    analysis_id: str,
    request: Request,
    status: str = Query("all"),
    q: str = Query(""),
):
    _require_user(request)
    _require_analysis(analysis_id)
    status = status.lower().strip()
    if status not in ("all",) + engine.STATUSES:
        raise HTTPException(status_code=400, detail="Unknown status filter")
    items = db.list_decisions(analysis_id, status=status, query=q.strip()[:200])
    return JSONResponse({"decisions": items, "count": len(items), "status": status, "query": q.strip()})


@app.get("/api/analyses/{analysis_id}/decisions/{decision_id}")
def api_decision(analysis_id: str, decision_id: int, request: Request):
    _require_user(request)
    _require_analysis(analysis_id)
    item = db.get_decision(analysis_id, decision_id)
    if not item:
        raise HTTPException(status_code=404, detail="Decision not found")
    return JSONResponse(item)


@app.get("/api/analyses/{analysis_id}/contributors")
def api_contributors(analysis_id: str, request: Request):
    _require_user(request)
    _require_analysis(analysis_id)
    people = db.get_contributors(analysis_id)
    return JSONResponse({"contributors": people, "count": len(people)})


@app.get("/api/analyses/{analysis_id}/activity")
def api_activity(
    analysis_id: str,
    request: Request,
    kind: str = Query("all"),
    q: str = Query(""),
    order: str = Query("desc"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    _require_user(request)
    _require_analysis(analysis_id)
    if kind not in ("all", "issue", "pull_request"):
        raise HTTPException(status_code=400, detail="Unknown activity kind")
    if order not in ("desc", "asc"):
        raise HTTPException(status_code=400, detail="Unknown sort order")
    result = db.get_activity(analysis_id, kind=kind, query=q.strip()[:200], order=order, limit=limit, offset=offset)
    return JSONResponse(result)


@app.post("/api/analyses/{analysis_id}/radar")
def api_radar(analysis_id: str, payload: RadarRequest, request: Request):
    _require_user(request)
    _require_analysis(analysis_id)
    try:
        result = engine.run_radar(analysis_id, payload.title[:200], payload.body[:6000], payload.pr_number)
    except engine.AnalysisError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return JSONResponse(result)


@app.get("/")
def page_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/login")
def page_login() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/signup")
def page_signup() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/forgot")
def page_forgot() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/a/{analysis_id}")
def page_analysis(analysis_id: str) -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/a/{analysis_id}/decision/{decision_id}")
def page_decision(analysis_id: str, decision_id: int) -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
