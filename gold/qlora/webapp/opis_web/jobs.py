"""분석 작업. 한 번에 한 건씩, 속성 하나가 끝날 때마다 저장하므로 중단돼도 이어서 한다."""
from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
import uuid

from . import backends as B
from . import pipeline as P
from .db import now, open_db, tx
from .prompting import Prompter

log = logging.getLogger("opis.jobs")
TAX = P.load_taxonomy()
MIN_MASS, WARN_MASS = 0.5, 0.9


class Cancelled(Exception):
    pass


class SingleInstance:
    """같은 자료 폴더에 앱이 두 개 떠서 같은 작업을 두 번 하지 않게 한다."""

    def __init__(self, path):
        self.f = open(path, "a+")  # noqa: SIM115  프로세스가 끝날 때까지 열어 둔다
        try:
            if os.name == "nt":
                import msvcrt

                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.f.close()
            raise SystemExit("이 자료 폴더를 쓰는 앱이 이미 실행 중입니다.") from None

    def release(self):
        self.f.close()


class Worker:
    def __init__(self, settings):
        self.s, self.wake, self.stop = settings, threading.Event(), threading.Event()
        self.thread = threading.Thread(target=self._loop, name="opis-worker", daemon=True)

    def start(self):
        with open_db(self.s.db_path) as c, tx(c):
            c.execute("UPDATE runs SET status='queued' WHERE status='running'")
        self.thread.start()

    def close(self):
        self.stop.set()
        self.wake.set()
        self.thread.join(timeout=10)

    def _loop(self):
        while not self.stop.is_set():
            try:
                rid = self._claim()
                if rid is None:
                    self.wake.wait(5)
                    self.wake.clear()
                else:
                    self.process(rid)
            except Exception:
                log.exception("작업 처리기 오류")
                self.stop.wait(5)

    def _claim(self):
        with open_db(self.s.db_path) as c, tx(c):
            r = c.execute("SELECT id FROM runs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
            if r:
                c.execute("UPDATE runs SET status='running', error=NULL WHERE id=?", (r["id"],))
            return r["id"] if r else None

    # ------------------------------------------------------------ 한 건 처리
    def process(self, rid):
        with open_db(self.s.db_path) as c:
            try:
                self._run(c, rid)
                status, err = "done", None
            except Cancelled:
                if self.stop.is_set():
                    status, err = "queued", None  # 앱 종료: 다음에 켜지면 이어서 한다
                else:
                    status, err = "cancelled", None
            except P.PdfProblem as e:
                status, err = "error", str(e)
            except B.BackendDown as e:
                status, err = "error", f"{e}. 모델 서버를 확인한 뒤 '이어서 다시 시도'를 누르세요."
            except (B.BackendBad, ValueError) as e:
                status, err = "error", str(e)
            except Exception:
                ref = uuid.uuid4().hex[:8]
                log.exception("run %s 실패 [%s]", rid, ref)
                status, err = "error", f"내부 오류가 발생했습니다(오류 번호 {ref}). 관리자에게 알려 주세요."
            with tx(c):
                c.execute("UPDATE runs SET status=?, error=?, cancel=0, finished_at=? WHERE id=?",
                          (status, err, None if status == "queued" else now(), rid))
                if status == "done":
                    c.execute("UPDATE cases SET current_run=? WHERE id=(SELECT case_pk FROM runs WHERE id=?) AND finalized_at IS NULL", (rid, rid))
            log.info("run %s → %s", rid, status)

    def _check(self, c, rid):
        if self.stop.is_set() or c.execute("SELECT cancel FROM runs WHERE id=?", (rid,)).fetchone()[0]:
            raise Cancelled

    def _phase(self, c, rid, name, done, total):
        with tx(c):
            c.execute("UPDATE runs SET phase=?, done=?, total=?, phase_started=? WHERE id=?", (name, done, total, time.time(), rid))

    def _call(self, c, rid, fn, *a, **kw):
        for wait in (*self.s.retry_waits, None):
            self._check(c, rid)
            try:
                return fn(*a, **kw)
            except B.BackendDown as e:
                if wait is None:
                    raise
                log.warning("run %s: %s → %s초 뒤 다시 시도", rid, e, wait)
                self.stop.wait(wait)

    def _run(self, c, rid):
        run = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
        case = c.execute("SELECT * FROM cases WHERE id=?", (run["case_pk"],)).fetchone()
        profile = json.loads(run["profile"])
        backend = B.make(profile)
        self._check(c, rid)
        if not c.execute("SELECT 1 FROM paragraphs WHERE case_pk=? LIMIT 1", (case["id"],)).fetchone():
            self._extract(c, rid, case)
        paras = [dict(r) for r in c.execute("SELECT * FROM paragraphs WHERE case_pk=? ORDER BY seq", (case["id"],))]
        pmap = {p["para_id"]: p for p in paras}

        info = {k: v for k, v in self._call(c, rid, backend.health).items() if k != "status"}
        done = {r["code"] for r in c.execute("SELECT code FROM judgments WHERE run_id=?", (rid,))}
        old = json.loads(run["model_info"]) if run["model_info"] else None
        if done and old is not None and old != info:
            raise ValueError("중단된 뒤 모델이 바뀌어 이어서 할 수 없습니다. '다시 분석'으로 처음부터 실행하세요.")
        with tx(c):
            c.execute("UPDATE runs SET model_info=? WHERE id=?", (json.dumps(info, ensure_ascii=False), rid))

        self._phase(c, rid, "판정", len(done), len(TAX))
        prompter = self._call(c, rid, Prompter, profile, backend, case["case_id"], paras)
        for a in TAX:
            if a["code"] in done:
                continue
            msgs, ids = self._call(c, rid, prompter.build, a)
            p, mass, ntok = self._call(c, rid, backend.decide, msgs)
            if not (math.isfinite(p) and math.isfinite(mass) and 0 <= p <= 1) or mass < MIN_MASS:
                raise B.BackendBad(f"{a['code']}: 모델이 true/false로 답하지 않았습니다(두 답의 확률 합 {mass:.3f}). 모델과 프로필이 맞는지 확인하세요.")
            if ntok and ntok > profile["max_prompt_tokens"]:
                raise B.BackendBad(f"{a['code']}: 입력이 {ntok}토큰으로 한도 {profile['max_prompt_tokens']}를 넘었습니다. 발췌 설정을 확인하세요.")
            warn = ["모델 답의 형식이 불안정합니다"] if mass < WARN_MASS else []
            with tx(c):
                c.execute("INSERT INTO judgments VALUES(?,?,?,?,?,?,?,?,NULL)",
                          (rid, a["code"], p, mass, ntok, int(p >= run["threshold"]), json.dumps(ids), json.dumps(warn, ensure_ascii=False)))
                c.execute("UPDATE runs SET done=done+1 WHERE id=?", (rid,))

        todo = [r["code"] for r in c.execute("SELECT code FROM judgments WHERE run_id=? AND vulnerable=1 AND gen IS NULL", (rid,))]
        total = c.execute("SELECT COUNT(*) FROM judgments WHERE run_id=? AND vulnerable=1", (rid,)).fetchone()[0]
        self._phase(c, rid, "사유·근거 생성", total - len(todo), total)
        for a in TAX:
            if a["code"] not in todo:
                continue
            msgs, _ = self._call(c, rid, prompter.build, a)
            raw = self._call(c, rid, backend.generate, msgs, profile["max_tokens"])
            gen = P.parse_generated(raw, pmap)
            for e in gen["evidence"]:
                e.pop("para_text", None)
            with tx(c):
                c.execute("UPDATE judgments SET gen=? WHERE run_id=? AND code=?", (json.dumps({"raw": raw, **gen}, ensure_ascii=False), rid, a["code"]))
                c.execute("UPDATE runs SET done=done+1 WHERE id=?", (rid,))

    def _extract(self, c, rid, case):
        self._phase(c, rid, "문단 분리", 0, 0)

        def on_page(i, n):
            self._check(c, rid)
            with tx(c):
                c.execute("UPDATE runs SET done=?, total=? WHERE id=?", (i, n, rid))

        paras, meta = P.pdf_to_paragraphs(self.s.files_dir / f"{case['id']}.pdf", case["case_id"], ocr=self.s.ocr,
                                          max_pages=self.s.max_pages, timeout=self.s.tool_timeout, on_page=on_page)
        if not paras:
            raise P.PdfProblem("PDF에서 글자를 찾지 못했습니다." + ("" if P.ocr_available() else " 스캔본이면 서버에 OCR 프로그램이 필요합니다."))
        with tx(c):
            c.executemany("INSERT INTO paragraphs VALUES(?,?,?,?,?,?,?,?,?)",
                          [(case["id"], i, p["para_id"], p["pdf_page"], p["print_page"], p["section"], p["header"], p["text"], p["method"])
                           for i, p in enumerate(paras)])
            c.execute("UPDATE cases SET meta=? WHERE id=?", (json.dumps(meta, ensure_ascii=False), case["id"]))
