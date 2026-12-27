"""HTTP API. 화면은 static/, 로그인·CSRF·크기 제한은 gate.py, 분석은 jobs.py."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__, excel
from . import backends as B
from . import pipeline as P
from . import security as S
from .config import ROOT, Settings
from .db import audit, migrate, now, open_db, tx, verify_audit
from .gate import COOKIE, Gate, read_cookie
from .jobs import TAX, SingleInstance, Worker

log = logging.getLogger("opis")
PRINCIPLES = list(dict.fromkeys(t["principle"] for t in TAX))
CODES = {t["code"] for t in TAX}
ACTIVE = ("queued", "running")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FILENAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_([^_]+)_([^_]+)_(.+?)(?:\.pdf)?$", re.I)


# ---------------------------------------------------------------- 요청 형식
class Login(BaseModel):
    username: str = Field(max_length=60)
    password: str = Field(max_length=S.MAX_PASSWORD)


class Password(BaseModel):
    current: str = Field(max_length=S.MAX_PASSWORD)
    new: str = Field(max_length=S.MAX_PASSWORD)


class Evidence(BaseModel):
    para_id: str = Field("", max_length=80)
    quote: str = Field("", max_length=5000)


class Review(BaseModel):
    run_id: int
    seen: int | None = None  # 화면에 보이던 검토 번호. 그사이 다른 사람이 바꿨으면 409
    action: str
    reason: str = Field("", max_length=5000)
    rationale: str = Field("", max_length=10000)
    evidence: list[Evidence] = Field(default_factory=list, max_length=30)


class Finalize(BaseModel):
    run_id: int
    undo: bool = False


class Rerun(BaseModel):
    model: str = Field("", max_length=80)


class CaseInfo(BaseModel):
    event_date: str = Field("", max_length=10)
    plant: str = Field("", max_length=60)
    unit: str = Field("", max_length=60)
    title: str = Field(min_length=1, max_length=200)


class Archive(BaseModel):
    archived: bool


class NewUser(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9._-]{3,40}$")
    name: str = Field(min_length=1, max_length=40)
    role: str = Field(pattern="^(admin|reviewer|viewer)$")
    password: str = Field(max_length=S.MAX_PASSWORD)


class EditUser(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=40)
    role: str | None = Field(None, pattern="^(admin|reviewer|viewer)$")
    active: bool | None = None
    password: str | None = Field(None, max_length=S.MAX_PASSWORD)


# ---------------------------------------------------------------- 도우미
def need(role):
    def dep(request: Request):
        u = request.state.user
        if S.ROLES[u["role"]] < S.ROLES[role]:
            raise HTTPException(403, f"{S.ROLE_KO[role]} 권한이 필요합니다.")
        return u
    return Depends(dep)


def ip_of(request):
    return request.client.host if request.client else ""


def check_date(s):
    if s:
        try:
            if datetime.strptime(s, "%Y-%m-%d").strftime("%Y-%m-%d") == s:
                return s
        except ValueError:
            pass
        raise HTTPException(400, "사건일자는 실제 날짜를 YYYY-MM-DD 형식으로 입력하세요.")
    return ""


def parse_filename(name):
    """'2012-01-01_월성2발_3호기_발전기트립.pdf' → 사건 정보. 형식이 다르면 {}."""
    m = FILENAME_RE.match(P.nfc(re.split(r"[\\/]", name or "")[-1]).strip())
    if not m:
        return {}
    try:
        datetime.strptime(m[1], "%Y-%m-%d")
    except ValueError:
        return {}
    return {"event_date": m[1], "plant": m[2].strip(), "unit": m[3].strip(), "title": m[4].replace("_", " ").strip()}


def new_case_id(c, event_date):
    base = "EV-" + (event_date.replace("-", "") if event_date else datetime.now().strftime("%Y%m%d"))
    n = max((int(r[0][len(base):]) for r in c.execute("SELECT case_id FROM cases WHERE case_id LIKE ?", (base + "%",))
             if r[0][len(base):].isdigit()), default=0)
    return f"{base}{n + 1:02d}"


def get_case(c, cid):
    r = c.execute("SELECT * FROM cases WHERE id=?", (cid,)).fetchone()
    if not r:
        raise HTTPException(404, "없는 사건입니다.")
    return r


def active_run(c, cid):
    return c.execute("SELECT * FROM runs WHERE case_pk=? AND status IN ('queued','running')", (cid,)).fetchone()


def review_dict(r):
    return {"id": r["id"], "action": r["action"], "reason": r["reason"], "rationale": r["rationale"],
            "evidence": json.loads(r["evidence"]) if r["evidence"] else None, "reviewer": r["reviewer"],
            "reviewer_name": r["reviewer_name"], "at": r["at"]}


def run_dict(r):
    d = {k: r[k] for k in ("id", "model_key", "model_label", "threshold", "model_info", "status", "phase", "done", "total", "phase_started",
                           "error", "created_by", "created_at", "finished_at")}
    return d


def detail(c, case, run_id=None):
    """한 사건의 한 분석 결과를 화면·엑셀이 쓰는 모양으로."""
    rid = run_id or case["current_run"]
    run = c.execute("SELECT * FROM runs WHERE id=? AND case_pk=?", (rid, case["id"])).fetchone()
    if not run:
        raise HTTPException(404, "없는 분석입니다.")
    js = {r["code"]: r for r in c.execute("SELECT * FROM judgments WHERE run_id=?", (rid,))}
    rv = {r["code"]: review_dict(r) for r in c.execute("SELECT * FROM reviews WHERE run_id=? AND active=1", (rid,))}
    attrs = []
    for t in TAX:
        j = js.get(t["code"])
        gen = json.loads(j["gen"]) if j and j["gen"] else None
        if gen:
            gen.pop("raw", None)
        attrs.append({"code": t["code"], "name": t["name"], "definition": t["definition"], "principle": t["principle"],
                      "principle_name": t["principle_name"], "judged": bool(j), "p_weak": round(j["p_weak"], 6) if j else None,
                      "vulnerable": bool(j["vulnerable"]) if j else False, "warnings": json.loads(j["warnings"]) if j else [],
                      "gen": gen, "review": rv.get(t["code"])})
    d = {k: case[k] for k in ("id", "case_id", "event_date", "plant", "unit", "title", "filename", "sha256", "size", "uploaded_at",
                              "uploaded_by", "finalized_at", "finalized_by", "archived_at", "current_run")}
    d["meta"] = json.loads(case["meta"]) if case["meta"] else None
    return {**d, "run": run_dict(run), "attributes": attrs}


def pending_of(st):
    return [a["code"] for a in st["attributes"] if a["vulnerable"] and not a["review"]]


def finalized(c):
    return [detail(c, r) for r in c.execute("SELECT * FROM cases WHERE finalized_at IS NOT NULL AND archived_at IS NULL ORDER BY event_date, case_id").fetchall()]


def xlsx(data, name):
    return Response(data, media_type=XLSX, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


# ---------------------------------------------------------------- 앱
def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = (settings or Settings()).prepare()
    if not cfg.models:
        raise SystemExit("OPIS_MODELS 에 모델이 없습니다.")
    profiles = {k: B.load_profile(cfg.profiles_dir, k) for k in cfg.models}
    migrate(cfg.db_path)
    worker = Worker(cfg)

    @asynccontextmanager
    async def lifespan(_app):
        lock = SingleInstance(cfg.data_dir / "app.lock")
        with open_db(cfg.db_path) as c:
            S.purge_sessions(c, cfg.session_hours)
        worker.start()
        yield
        worker.close()
        lock.release()

    app = FastAPI(title="안전문화 취약속성 도출", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(Gate, settings=cfg)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=cfg.allowed_hosts)
    app.state.settings, app.state.worker = cfg, worker
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    db = lambda: open_db(cfg.db_path)

    @app.get("/")
    def index():
        return FileResponse(ROOT / "static" / "index.html")

    @app.get("/healthz")
    def healthz():
        with db() as c:
            c.execute("SELECT 1 FROM cases LIMIT 1").fetchone()
        if not worker.thread.is_alive():
            raise HTTPException(503, "작업 처리기가 멈췄습니다.")
        return {"status": "ok"}

    # ------------------------------------------------------------ 로그인
    def me(u, csrf):
        return {"username": u["username"], "name": u["name"], "role": u["role"], "must_change": bool(u["must_change"]), "csrf": csrf,
                "version": __version__, "max_upload_mb": cfg.max_upload_mb}

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        ip = ip_of(request)
        with db() as c:
            if S.blocked(c, body.username, ip):
                raise HTTPException(429, "로그인에 여러 번 실패했습니다. 15분 뒤 다시 시도하세요.")
            u = S.authenticate(c, body.username, body.password)
            with tx(c):
                if not u:
                    S.note_failure(c, body.username, ip)
                    audit(c, body.username, ip, "로그인 실패")
                else:
                    c.execute("DELETE FROM login_failures WHERE username=? AND ip=?", (u["username"].lower(), ip))
                    token, csrf = S.start_session(c, u["id"])
                    audit(c, u["username"], ip, "로그인")
            if not u:
                raise HTTPException(401, "아이디 또는 비밀번호가 맞지 않습니다.")
        response.set_cookie(COOKIE, token, max_age=cfg.session_hours * 3600, httponly=True, samesite="strict", secure=cfg.https, path="/")
        return me(u, csrf)

    @app.get("/api/me")
    def whoami(request: Request):
        return me(request.state.user, request.state.user["csrf"])

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        with db() as c, tx(c):
            S.end_session(c, read_cookie(dict(request.scope["headers"])))
            audit(c, request.state.user["username"], ip_of(request), "로그아웃")
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @app.post("/api/password")
    def password(body: Password, request: Request):
        u = request.state.user
        with db() as c:
            if S.blocked(c, u["username"], ip_of(request)):
                raise HTTPException(429, "비밀번호를 여러 번 틀렸습니다. 15분 뒤 다시 시도하세요.")
            if not S.authenticate(c, u["username"], body.current):
                with tx(c):
                    S.note_failure(c, u["username"], ip_of(request))
                raise HTTPException(400, "현재 비밀번호가 맞지 않습니다.")
            why = S.password_problem(body.new, u["username"]) or ("지금과 다른 비밀번호를 쓰세요." if body.new == body.current else "")
            if why:
                raise HTTPException(400, why)
            with tx(c):
                c.execute("UPDATE users SET pw_hash=?, must_change=0 WHERE id=?", (S.hash_password(body.new), u["id"]))
                S.end_user_sessions(c, u["id"], keep=u["token_hash"])
                audit(c, u["username"], ip_of(request), "비밀번호 변경")
        return {"ok": True}

    # ------------------------------------------------------------ 모델
    @app.get("/api/models")
    def models(u=need("viewer")):
        out = []
        for k, p in profiles.items():
            try:
                h = B.make(p).health()
                status = h.get("status", "ok")
            except (B.BackendDown, B.BackendBad) as e:
                status = str(e)
            out.append({"key": k, "label": p["label"], "threshold": p["threshold"], "note": p.get("note", ""), "status": status})
        with db() as c:
            n = c.execute("SELECT COUNT(*) FROM runs WHERE status IN ('queued','running')").fetchone()[0]
        return {"models": out, "queue": n, "ocr": cfg.ocr and P.ocr_available()}

    def add_run(c, cid, key, user):
        p = profiles.get(key or cfg.models[0])
        if not p:
            raise HTTPException(400, "없는 모델입니다.")
        return c.execute("""INSERT INTO runs(case_pk,model_key,model_label,profile,threshold,status,created_by,created_at)
                            VALUES(?,?,?,?,?,'queued',?,?)""",
                         (cid, p["key"], p["label"], json.dumps(p, ensure_ascii=False), p["threshold"], user["username"], now())).lastrowid

    # ------------------------------------------------------------ 사건
    @app.post("/api/cases")
    def upload(request: Request, u=need("reviewer"), file: UploadFile = File(...), event_date: str = Form("", max_length=10),
               plant: str = Form("", max_length=60), unit: str = Form("", max_length=60), title: str = Form("", max_length=200),
               model: str = Form("", max_length=80), allow_duplicate: bool = Form(False)):
        name = P.nfc(re.split(r"[\\/]", file.filename or "report.pdf")[-1])[:200]
        auto = parse_filename(name)
        info = {"event_date": check_date(event_date.strip() or auto.get("event_date", "")), "plant": plant.strip() or auto.get("plant", ""),
                "unit": unit.strip() or auto.get("unit", ""), "title": title.strip() or auto.get("title") or Path(name).stem or "제목 없음"}
        if model and model not in profiles:
            raise HTTPException(400, "없는 모델입니다.")
        cid = uuid.uuid4().hex
        dst, tmp = cfg.files_dir / f"{cid}.pdf", cfg.files_dir / f"{cid}.tmp"
        h, size = hashlib.sha256(), 0
        try:
            with open(tmp, "wb") as f:
                while chunk := file.file.read(1 << 20):
                    if size == 0 and not chunk.startswith(b"%PDF-"):
                        raise HTTPException(400, "PDF 파일만 올릴 수 있습니다.")
                    f.write(chunk)
                    h.update(chunk)
                    size += len(chunk)
                f.flush()
                os.fsync(f.fileno())
            if not size:
                raise HTTPException(400, "빈 파일입니다.")
            try:
                pages = P.pdf_page_count(tmp, cfg.tool_timeout)
            except P.PdfProblem as e:
                raise HTTPException(400, str(e)) from None
            if pages > cfg.max_pages:
                raise HTTPException(400, f"{pages}쪽입니다. {cfg.max_pages}쪽까지만 올릴 수 있습니다.")
            os.replace(tmp, dst)
            with db() as c, tx(c):
                dup = c.execute("SELECT id, case_id, title FROM cases WHERE sha256=? AND archived_at IS NULL", (h.hexdigest(),)).fetchone()
                if dup and not allow_duplicate:
                    raise HTTPException(409, f"이미 올린 보고서입니다: {dup['case_id']} {dup['title']}")
                case_id = new_case_id(c, info["event_date"])
                c.execute("""INSERT INTO cases(id,case_id,event_date,plant,unit,title,filename,sha256,size,uploaded_at,uploaded_by)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (cid, case_id, info["event_date"], info["plant"], info["unit"], info["title"], name,
                                                               h.hexdigest(), size, now(), u["username"]))
                c.execute("UPDATE cases SET current_run=? WHERE id=?", (add_run(c, cid, model, u), cid))
                audit(c, u["username"], ip_of(request), "보고서 올림", case_id, {"file": name, "sha256": h.hexdigest(), "model": model or cfg.models[0]})
        except BaseException:
            tmp.unlink(missing_ok=True)
            dst.unlink(missing_ok=True)
            raise
        worker.wake.set()
        return {"id": cid, "case_id": case_id}

    @app.get("/api/cases")
    def cases(u=need("viewer"), q: str = Query("", max_length=100), archived: bool = False, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
        where, args = ["archived_at IS " + ("NOT NULL" if archived else "NULL")], []
        for w in q.split():
            where.append("(title||' '||case_id||' '||plant||' '||unit||' '||event_date||' '||filename) LIKE ? ESCAPE '\\'")
            args.append("%" + re.sub(r"([\\%_])", r"\\\1", w) + "%")
        cond = " AND ".join(where)
        with db() as c:
            total = c.execute(f"SELECT COUNT(*) FROM cases WHERE {cond}", args).fetchone()[0]
            rows = c.execute(f"""SELECT c.*, r.status, r.phase, r.done, r.total, r.phase_started,
                (SELECT COUNT(*) FROM judgments j WHERE j.run_id=c.current_run AND j.vulnerable=1) AS candidates,
                (SELECT COUNT(*) FROM reviews v JOIN judgments j ON j.run_id=v.run_id AND j.code=v.code AND j.vulnerable=1
                  WHERE v.run_id=c.current_run AND v.active=1) AS reviewed
                FROM (SELECT * FROM cases WHERE {cond} ORDER BY uploaded_at DESC, case_id DESC LIMIT ? OFFSET ?) c
                JOIN runs r ON r.id=(SELECT MAX(id) FROM runs WHERE case_pk=c.id) ORDER BY c.uploaded_at DESC, c.case_id DESC""",
                             (*args, limit, offset)).fetchall()
            n_final = c.execute("SELECT COUNT(*) FROM cases WHERE finalized_at IS NOT NULL AND archived_at IS NULL").fetchone()[0]
        keys = ("id", "case_id", "title", "event_date", "plant", "unit", "uploaded_at", "finalized_at", "status", "phase", "done", "total",
                "phase_started", "candidates", "reviewed")
        return {"total": total, "finalized": n_final, "items": [{k: r[k] for k in keys} for r in rows]}

    @app.get("/api/cases/{cid}")
    def case(cid: str, u=need("viewer"), run: int | None = None):
        with db() as c:
            row = get_case(c, cid)
            runs = [run_dict(r) for r in c.execute("SELECT * FROM runs WHERE case_pk=? ORDER BY id DESC", (cid,))]
            return {**detail(c, row, run), "runs": runs}

    @app.get("/api/cases/{cid}/paragraphs")
    def paragraphs(cid: str, u=need("viewer")):
        with db() as c:
            get_case(c, cid)
            return [dict(r) for r in c.execute(
                "SELECT para_id, pdf_page, print_page, section, text, method FROM paragraphs WHERE case_pk=? ORDER BY seq", (cid,))]

    @app.get("/api/cases/{cid}/paragraphs/{pid}")
    def paragraph(cid: str, pid: str, u=need("viewer")):
        with db() as c:
            r = c.execute("SELECT para_id, pdf_page, print_page, section, text, method FROM paragraphs WHERE case_pk=? AND para_id=?", (cid, pid)).fetchone()
        if not r:
            raise HTTPException(404, "없는 문단입니다.")
        return dict(r)

    @app.get("/api/cases/{cid}/report.pdf")
    def report(cid: str, request: Request, u=need("viewer")):
        with db() as c:
            r = get_case(c, cid)
            with tx(c):
                audit(c, u["username"], ip_of(request), "원본 내려받기", r["case_id"])
        return FileResponse(cfg.files_dir / f"{r['id']}.pdf", media_type="application/pdf", filename=r["filename"])

    @app.get("/api/cases/{cid}/history/{code}")
    def history(cid: str, code: str, u=need("viewer"), run: int | None = None):
        with db() as c:
            r = get_case(c, cid)
            return [review_dict(x) for x in c.execute("SELECT v.* FROM reviews v JOIN runs r ON r.id=v.run_id WHERE v.run_id=? AND r.case_pk=? AND v.code=? ORDER BY v.id",
                                                      (run or r["current_run"], cid, code))]

    @app.post("/api/cases/{cid}/info")
    def edit_info(cid: str, body: CaseInfo, request: Request, u=need("reviewer")):
        new = {"event_date": check_date(body.event_date.strip()), "plant": body.plant.strip(), "unit": body.unit.strip(), "title": body.title.strip() or "제목 없음"}
        with db() as c, tx(c):
            r = get_case(c, cid)
            if r["finalized_at"]:
                raise HTTPException(409, "목록에 등록된 사건입니다. '등록 취소' 후 고치세요.")
            c.execute("UPDATE cases SET event_date=?, plant=?, unit=?, title=? WHERE id=?", (*new.values(), cid))
            audit(c, u["username"], ip_of(request), "사건 정보 수정", r["case_id"], {"before": {k: r[k] for k in new}, "after": new})
        return {"ok": True}

    @app.post("/api/cases/{cid}/archive")
    def archive(cid: str, body: Archive, request: Request, u=need("admin")):
        with db() as c, tx(c):
            r = get_case(c, cid)
            if body.archived and active_run(c, cid):
                raise HTTPException(409, "분석 중인 사건입니다. 먼저 취소하세요.")
            c.execute("UPDATE cases SET archived_at=? WHERE id=?", (now() if body.archived else None, cid))
            audit(c, u["username"], ip_of(request), "보관" if body.archived else "보관 해제", r["case_id"])
        return {"ok": True}

    # ------------------------------------------------------------ 분석 실행
    @app.post("/api/cases/{cid}/rerun")
    def rerun(cid: str, body: Rerun, request: Request, u=need("reviewer")):
        with db() as c, tx(c):
            r = get_case(c, cid)
            if r["finalized_at"] or r["archived_at"]:
                raise HTTPException(409, "목록에 등록되었거나 보관된 사건은 다시 분석할 수 없습니다.")
            if active_run(c, cid):
                raise HTTPException(409, "이미 분석 중입니다.")
            rid = add_run(c, cid, body.model, u)
            cur = c.execute("SELECT status FROM runs WHERE id=?", (r["current_run"],)).fetchone()
            if not cur or cur["status"] != "done":  # 볼 만한 결과가 없을 때만 바로 바꾼다
                c.execute("UPDATE cases SET current_run=? WHERE id=?", (rid, cid))
            audit(c, u["username"], ip_of(request), "다시 분석", r["case_id"], {"run": rid, "model": body.model or cfg.models[0]})
        worker.wake.set()
        return {"run": rid}

    @app.post("/api/cases/{cid}/cancel")
    def cancel(cid: str, request: Request, u=need("reviewer")):
        with db() as c, tx(c):
            r = get_case(c, cid)
            run = active_run(c, cid)
            if not run:
                raise HTTPException(409, "진행 중인 분석이 없습니다.")
            if run["status"] == "queued":
                c.execute("UPDATE runs SET status='cancelled', finished_at=? WHERE id=?", (now(), run["id"]))
            else:
                c.execute("UPDATE runs SET cancel=1 WHERE id=?", (run["id"],))
            audit(c, u["username"], ip_of(request), "분석 취소", r["case_id"], {"run": run["id"]})
        return {"ok": True}

    @app.post("/api/cases/{cid}/retry")
    def retry(cid: str, request: Request, u=need("reviewer")):
        """실패·취소된 마지막 분석을 끝난 속성 다음부터 이어서 한다."""
        with db() as c, tx(c):
            r = get_case(c, cid)
            run = c.execute("SELECT * FROM runs WHERE case_pk=? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
            if run["status"] not in ("error", "cancelled") or r["finalized_at"] or r["archived_at"]:
                raise HTTPException(409, "이어서 할 분석이 없습니다.")
            c.execute("UPDATE runs SET status='queued', error=NULL, finished_at=NULL WHERE id=?", (run["id"],))
            audit(c, u["username"], ip_of(request), "분석 이어서 하기", r["case_id"], {"run": run["id"]})
        worker.wake.set()
        return {"ok": True}

    # ------------------------------------------------------------ 검토
    def open_for_review(c, cid, run_id):
        r = get_case(c, cid)
        run = c.execute("SELECT * FROM runs WHERE id=?", (r["current_run"],)).fetchone()
        if r["current_run"] != run_id:
            raise HTTPException(409, "그사이 새 분석 결과가 나왔습니다. 화면을 새로 고치세요.")
        if r["archived_at"]:
            raise HTTPException(409, "보관된 사건입니다.")
        if run["status"] != "done" or active_run(c, cid):
            raise HTTPException(409, "분석이 끝난 뒤 검토할 수 있습니다.")
        return r

    @app.post("/api/cases/{cid}/review/{code}")
    def review(cid: str, code: str, body: Review, request: Request, u=need("reviewer")):
        if code not in CODES:
            raise HTTPException(404, "없는 속성입니다.")
        if body.action not in ("confirm", "modify", "drop", "add", "clear"):
            raise HTTPException(400, "알 수 없는 검토 동작입니다.")
        with db() as c, tx(c):
            r = open_for_review(c, cid, body.run_id)
            if r["finalized_at"]:
                raise HTTPException(409, "목록에 등록된 사건입니다. '등록 취소' 후 수정하세요.")
            vul = c.execute("SELECT vulnerable FROM judgments WHERE run_id=? AND code=?", (body.run_id, code)).fetchone()["vulnerable"]
            cur = c.execute("SELECT * FROM reviews WHERE run_id=? AND code=? AND active=1", (body.run_id, code)).fetchone()
            if (cur["id"] if cur else None) != body.seen:
                who = f"{cur['reviewer_name']} 님이 먼저 검토했습니다" if cur else "다른 사람이 검토를 취소했습니다"
                raise HTTPException(409, f"{who}. 화면을 새로 고쳐 확인하세요.")
            if body.action == "clear" and not cur:
                raise HTTPException(400, "취소할 검토가 없습니다.")
            if body.action in ("confirm", "modify", "drop") and not vul:
                raise HTTPException(400, "모델이 취약으로 판정한 속성만 확정·수정·드랍할 수 있습니다. 누락은 '추가'를 쓰세요.")
            if body.action == "add" and vul:
                raise HTTPException(400, "이미 취약 후보입니다.")
            if body.action in ("modify", "drop", "add") and not body.reason.strip():
                raise HTTPException(400, "수정·드랍·추가에는 이유가 필요합니다.")
            own, ev = body.action in ("modify", "add"), []
            if own and not body.rationale.strip():
                raise HTTPException(400, "사유를 입력하세요.")
            for e in body.evidence if own else []:
                pid, text = e.para_id.strip(), P.nfc(e.quote.strip())
                if not pid and not text:
                    continue
                if not pid and P.norm_match(text):  # 문단을 고르지 않았으면 인용문으로 찾는다
                    pid = next((x["para_id"] for x in c.execute("SELECT para_id, text FROM paragraphs WHERE case_pk=? ORDER BY seq", (cid,))
                                if P.norm_match(text) in P.norm_match(x["text"])), "")
                p = c.execute("SELECT * FROM paragraphs WHERE case_pk=? AND para_id=?", (cid, pid)).fetchone()
                ev.append({"para_id": pid, "quote": text, "found": bool(p and P.norm_match(text) and P.norm_match(text) in P.norm_match(p["text"])),
                           "pdf_page": p["pdf_page"] if p else None, "print_page": p["print_page"] if p else None, "section": p["section"] if p else None})
            c.execute("UPDATE reviews SET active=0 WHERE run_id=? AND code=? AND active=1", (body.run_id, code))
            c.execute("INSERT INTO reviews(run_id,code,action,reason,rationale,evidence,reviewer,reviewer_name,at,active) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (body.run_id, code, body.action, body.reason.strip(), body.rationale.strip() if own else None,
                       json.dumps(ev, ensure_ascii=False) if own else None, u["username"], u["name"], now(), int(body.action != "clear")))
            audit(c, u["username"], ip_of(request), "검토", f"{r['case_id']}/{code}", {"run": body.run_id, "action": body.action})
        return {"ok": True}

    @app.post("/api/cases/{cid}/finalize")
    def finalize(cid: str, body: Finalize, request: Request, u=need("reviewer")):
        with db() as c, tx(c):
            r = open_for_review(c, cid, body.run_id)
            if body.undo:
                if not r["finalized_at"]:
                    raise HTTPException(409, "등록된 사건이 아닙니다.")
                if u["role"] != "admin" and r["finalized_by"] != u["name"]:
                    raise HTTPException(403, "등록한 사람이나 관리자만 취소할 수 있습니다.")
                c.execute("UPDATE cases SET finalized_at=NULL, finalized_by=NULL WHERE id=?", (cid,))
            else:
                if r["finalized_at"]:
                    raise HTTPException(409, "이미 등록된 사건입니다.")
                left = pending_of(detail(c, r))
                if left:
                    raise HTTPException(409, f"검토하지 않은 후보가 있습니다: {', '.join(left)}")
                c.execute("UPDATE cases SET finalized_at=?, finalized_by=? WHERE id=?", (now(), u["name"], cid))
            audit(c, u["username"], ip_of(request), "목록 등록 취소" if body.undo else "목록 등록", r["case_id"], {"run": body.run_id})
        return {"ok": True}

    # ------------------------------------------------------------ 결과·엑셀
    @app.get("/api/results")
    def results(u=need("viewer")):
        with db() as c:
            return [{**{k: s[k] for k in ("id", "case_id", "event_date", "plant", "unit", "title", "finalized_at", "finalized_by")},
                     "model": s["run"]["model_label"], "items": excel.final_items(s),
                     "dropped": [a["code"] for a in s["attributes"] if a["review"] and a["review"]["action"] == "drop"]} for s in finalized(c)]

    @app.get("/api/results.xlsx")
    def results_xlsx(request: Request, u=need("viewer")):
        with db() as c:
            data = excel.results_book(finalized(c), PRINCIPLES)
            with tx(c):
                audit(c, u["username"], ip_of(request), "전체 목록 엑셀")
        return xlsx(data, f"취약속성_분석결과목록_{datetime.now():%Y%m%d_%H%M}.xlsx")

    @app.get("/api/cases/{cid}/export.xlsx")
    def case_xlsx(cid: str, request: Request, u=need("viewer")):
        with db() as c:
            st = detail(c, get_case(c, cid))
            left = pending_of(st)
            if st["run"]["status"] != "done" or left:
                raise HTTPException(409, f"검토가 끝나지 않았습니다: {', '.join(left) or '분석 중'}")
            data = excel.case_book(st, now())
            with tx(c):
                audit(c, u["username"], ip_of(request), "사건 엑셀", st["case_id"])
        return xlsx(data, f"취약속성_{st['case_id']}_{datetime.now():%Y%m%d_%H%M}.xlsx")

    # ------------------------------------------------------------ 관리자
    @app.get("/api/stats")
    def stats(u=need("admin")):
        """등록된 사건에서 모델 판정과 사람 검토가 얼마나 맞았는지. 모델별·속성별."""
        out = {}
        with db() as c:
            for s in finalized(c):
                m = out.setdefault(s["run"]["model_label"], {"cases": 0, "kept": 0, "dropped": 0, "added": 0, "attributes": {}})
                m["cases"] += 1
                for a in s["attributes"]:
                    if a["review"]:
                        k = {"confirm": "kept", "modify": "kept", "drop": "dropped", "add": "added"}[a["review"]["action"]]
                        m[k] += 1
                        m["attributes"].setdefault(a["code"], {"name": a["name"], "kept": 0, "dropped": 0, "added": 0})[k] += 1
        return out

    @app.get("/api/feedback.jsonl")
    def feedback(request: Request, u=need("admin")):
        rows = []
        with db() as c:
            for s in finalized(c):
                for a in s["attributes"]:
                    rv = a["review"]
                    rows.append({"case_id": s["case_id"], "report_sha256": s["sha256"], "attribute": a["code"],
                                 "vulnerable": bool(rv and rv["action"] != "drop"), "label_source": "human" if rv else "unreviewed_negative",
                                 "action": rv["action"] if rv else None, "rationale": next((i["rationale"] for i in excel.final_items(s) if i["code"] == a["code"]), ""),
                                 "evidence": next((i["evidence"] for i in excel.final_items(s) if i["code"] == a["code"]), []),
                                 "reason": rv["reason"] if rv else "", "reviewer": rv["reviewer"] if rv else None,
                                 "model": s["run"]["model_key"], "p_weak": a["p_weak"]})
            with tx(c):
                audit(c, u["username"], ip_of(request), "검토 결과 내보내기", "", {"rows": len(rows)})
        return Response("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), media_type="application/x-ndjson",
                        headers={"Content-Disposition": f"attachment; filename=opis_feedback_{datetime.now():%Y%m%d_%H%M}.jsonl"})

    @app.get("/api/audit")
    def audit_log(u=need("admin"), q: str = Query("", max_length=100), limit: int = Query(100, ge=1, le=500), before: int | None = None):
        with db() as c:
            rows = c.execute("""SELECT id,at,username,ip,action,target,detail FROM audit WHERE id<? AND instr(username||' '||action||' '||target, ?)>0
                                ORDER BY id DESC LIMIT ?""", (before or 2 ** 62, q, limit)).fetchall()
            bad, n, last = verify_audit(c)
        return {"items": [dict(r) for r in rows], "ok": not bad, "problems": bad[:20], "count": n, "last_hash": last}

    @app.get("/api/users")
    def users(u=need("admin")):
        with db() as c:
            return [dict(r) for r in c.execute("SELECT id,username,name,role,active,must_change,created_at FROM users ORDER BY username")]

    @app.post("/api/users")
    def add_user(body: NewUser, request: Request, u=need("admin")):
        why = S.password_problem(body.password, body.username)
        if why:
            raise HTTPException(400, why)
        with db() as c:
            try:
                with tx(c):
                    c.execute("INSERT INTO users(username,name,role,pw_hash,must_change,created_at) VALUES(?,?,?,?,1,?)",
                              (body.username, body.name.strip(), body.role, S.hash_password(body.password), now()))
                    audit(c, u["username"], ip_of(request), "사용자 추가", body.username, {"role": body.role})
            except sqlite3.IntegrityError:
                raise HTTPException(409, "이미 있는 아이디입니다.") from None
        return {"ok": True}

    @app.post("/api/users/{uid}")
    def edit_user(uid: int, body: EditUser, request: Request, u=need("admin")):
        with db() as c, tx(c):
            t = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if not t:
                raise HTTPException(404, "없는 사용자입니다.")
            new = {k: v for k, v in (("name", body.name), ("role", body.role), ("active", None if body.active is None else int(body.active))) if v is not None}
            if t["role"] == "admin" and t["active"] and (new.get("role", "admin") != "admin" or new.get("active", 1) == 0) \
                    and c.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0] == 1:
                raise HTTPException(409, "마지막 관리자는 바꾸거나 막을 수 없습니다.")
            if body.password is not None:
                why = S.password_problem(body.password, t["username"])
                if why:
                    raise HTTPException(400, why)
                c.execute("UPDATE users SET pw_hash=?, must_change=1 WHERE id=?", (S.hash_password(body.password), uid))
            for k, v in new.items():
                c.execute(f"UPDATE users SET {k}=? WHERE id=?", (v, uid))  # k 는 위의 고정된 세 이름뿐
            S.end_user_sessions(c, uid)
            audit(c, u["username"], ip_of(request), "사용자 수정", t["username"], {**new, "password_reset": body.password is not None})
        return {"ok": True}

    return app
