"""운영 명령:  python -m opis_web <명령>

  create-admin            첫 관리자 만들기(비밀번호는 화면에서 입력)
  serve                   앱 실행
  check                   실행 환경·모델·자료·감사 기록 점검
  backup  <폴더>          자료 전체를 zip 하나로 백업(실행 중에도 가능)
  restore <zip> <새폴더>  백업을 새 폴더에 복원(기존 자료는 덮어쓰지 않음)
  import-v1 <v1 자료폴더> v1 사건과 검토 결과 가져오기
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import logging
import re
import shutil
import sqlite3
import sys
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from . import __version__
from . import backends as B
from . import pipeline as P
from . import security as S
from .config import Settings
from .db import MIGRATIONS, audit, migrate, now, open_db, tx, verify_audit


def create_admin(cfg, username, name, password):
    why = S.password_problem(password, username)
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,40}", username):
        why = "아이디는 영문·숫자·._- 3~40자여야 합니다."
    if why:
        raise SystemExit(why)
    migrate(cfg.prepare().db_path)
    with open_db(cfg.db_path) as c:
        try:
            with tx(c):
                c.execute("INSERT INTO users(username,name,role,pw_hash,created_at) VALUES(?,?,'admin',?,?)", (username, name, S.hash_password(password), now()))
                audit(c, "(명령)", "", "관리자 추가", username)
        except sqlite3.IntegrityError:
            raise SystemExit("이미 있는 아이디입니다.") from None


def _sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def backup(cfg, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"opis_backup_{datetime.now():%Y%m%d_%H%M%S}.zip"
    part = out.with_suffix(".part")
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "opis.db"
        with open_db(cfg.db_path) as src:
            dst = sqlite3.connect(snap)
            src.backup(dst)  # 실행 중이어도 한 시점의 자료를 복사
            dst.close()
        with open_db(snap) as c:
            c.execute("DELETE FROM sessions")
            ids = [r[0] for r in c.execute("SELECT id FROM cases")]
            _, n, last = verify_audit(c)
            c.execute("PRAGMA journal_mode=DELETE")
        files = {"opis.db": snap, **{f"files/{i}.pdf": cfg.files_dir / f"{i}.pdf" for i in ids}}
        man = {"app": __version__, "schema": len(MIGRATIONS), "at": now(), "audit_count": n, "audit_last_hash": last,
               "files": {k: _sha(p) for k, p in files.items()}}
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            for k, p in files.items():
                z.write(p, k)
            z.writestr("manifest.json", json.dumps(man, ensure_ascii=False, indent=1))
    part.chmod(0o600)
    part.replace(out)
    return out


def restore(archive: Path, target: Path):
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"비어 있지 않은 폴더입니다: {target}. 새 폴더를 지정하세요.")
    with zipfile.ZipFile(archive) as z:
        man = json.loads(z.read("manifest.json"))
        want = set(man["files"])
        if not all(k == "opis.db" or re.fullmatch(r"files/[0-9a-f]{32}\.pdf", k) for k in want) or set(z.namelist()) != want | {"manifest.json"}:
            raise SystemExit("백업 파일의 구성이 올바르지 않습니다.")
        (target / "files").mkdir(parents=True, exist_ok=True)
        for k, h in man["files"].items():
            with z.open(k) as src, open(target / k, "wb") as dst:
                shutil.copyfileobj(src, dst)
            if _sha(target / k) != h:
                raise SystemExit(f"백업이 손상되었습니다: {k}")
    migrate(target / "opis.db")
    with open_db(target / "opis.db") as c:
        bad, n, last = verify_audit(c)
        if bad or (n, last) != (man["audit_count"], man["audit_last_hash"]):
            raise SystemExit(f"복원한 감사 기록이 백업 때와 다릅니다: {bad[:3]}")
    return man


def import_v1(cfg, src: Path):
    """v1 의 cases/<id>/{state.json, report.pdf, paragraphs.jsonl}. 원본은 읽기만 하고, 이미 가져온 사건은 건너뛴다."""
    from .jobs import TAX

    migrate(cfg.prepare().db_path)
    done = skipped = 0
    for d in sorted((src / "cases").iterdir()):
        if not (d / "state.json").is_file():
            continue
        st = json.loads((d / "state.json").read_text(encoding="utf-8"))
        pdf, judged = d / "report.pdf", {a["code"]: a for a in st["attributes"] if a.get("p_weak") is not None}
        if st["status"] != "검토 대기" or set(judged) != {t["code"] for t in TAX} or not pdf.is_file() or _sha(pdf) != st["sha256"]:
            print(f"건너뜀(분석이 끝나지 않았거나 파일이 다름): {st.get('case_id')} {st.get('status')}")
            skipped += 1
            continue
        with open_db(cfg.db_path) as c:
            if c.execute("SELECT 1 FROM cases WHERE case_id=?", (st["case_id"],)).fetchone():
                print(f"건너뜀(이미 있음): {st['case_id']}")
                skipped += 1
                continue
            cid = uuid.uuid4().hex
            shutil.copy2(pdf, cfg.files_dir / f"{cid}.pdf")
            try:
                with tx(c):
                    c.execute("""INSERT INTO cases(id,case_id,event_date,plant,unit,title,filename,sha256,size,uploaded_at,uploaded_by,meta,finalized_at,finalized_by)
                                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                              (cid, st["case_id"], st.get("event_date", ""), st.get("plant", ""), st.get("unit", ""), st["title"], st["filename"] or "report.pdf",
                               st["sha256"], pdf.stat().st_size, st["uploaded_at"], "(v1)", json.dumps(st["meta"], ensure_ascii=False),
                               st.get("finalized_at"), st.get("finalized_by")))
                    rid = c.execute("""INSERT INTO runs(case_pk,model_key,model_label,profile,threshold,status,done,total,created_by,created_at,finished_at)
                                       VALUES(?,'v1',?,'{}',?,'done',40,40,'(v1)',?,?)""",
                                    (cid, st["model"], st["threshold"], st["uploaded_at"], st.get("finished_at"))).lastrowid
                    c.execute("UPDATE cases SET current_run=? WHERE id=?", (rid, cid))
                    for i, line in enumerate((d / "paragraphs.jsonl").read_text(encoding="utf-8").splitlines()):
                        p = json.loads(line)
                        c.execute("INSERT INTO paragraphs VALUES(?,?,?,?,?,?,?,?,?)",
                                  (cid, i, p["para_id"], p["pdf_page"], p["print_page"], p["section"], p["header"], p["text"], "pdftotext"))
                    for code, a in judged.items():
                        c.execute("INSERT INTO judgments VALUES(?,?,?,?,?,?,?,?,?)",
                                  (rid, code, a["p_weak"], a.get("decision_mass", 1.0), a.get("prompt_tokens"), int(a["vulnerable"]), json.dumps(a.get("excerpt_ids", [])),
                                   json.dumps(a.get("warnings", []), ensure_ascii=False), json.dumps(a["gen"], ensure_ascii=False) if a.get("gen") else None))
                        r = a.get("review")
                        if r:
                            c.execute("INSERT INTO reviews(run_id,code,action,reason,rationale,evidence,reviewer,reviewer_name,at) VALUES(?,?,?,?,?,?,'(v1)',?,?)",
                                      (rid, code, r["action"], r["reason"], r["rationale"],
                                       json.dumps(r["evidence"], ensure_ascii=False) if r["evidence"] is not None else None, r["reviewer"], r["at"]))
                    audit(c, "(명령)", "", "v1 사건 가져옴", st["case_id"])
            except BaseException:
                (cfg.files_dir / f"{cid}.pdf").unlink(missing_ok=True)
                raise
        done += 1
    print(f"가져옴 {done}건, 건너뜀 {skipped}건")
    return done, skipped


def check(cfg) -> int:
    bad = 0

    def show(ok, name, text, fatal=True):
        nonlocal bad
        bad += (not ok) and fatal
        print(f"[{'정상' if ok else '문제' if fatal else '주의'}] {name}: {text}")

    for tool in (P.PDFTOTEXT, P.PDFINFO):
        show(shutil.which(tool) is not None, Path(tool).name, shutil.which(tool) or "없음")
    show(P.ocr_available(), "OCR", "사용 가능" if P.ocr_available() else "없음(스캔본 쪽을 읽지 못함)", fatal=False)
    free = shutil.disk_usage(cfg.data_dir if cfg.data_dir.exists() else Path.home()).free / 2 ** 30
    show(free > 5, "디스크", f"여유 {free:.1f}GB", fatal=False)
    for k in cfg.models:
        p = B.load_profile(cfg.profiles_dir, k)
        try:
            show(True, f"모델 {k}", json.dumps(B.make(p).health(), ensure_ascii=False))
        except (B.BackendDown, B.BackendBad) as e:
            show(False, f"모델 {k}", str(e), fatal=False)
    if not cfg.db_path.exists():
        show(False, "자료", f"아직 없음({cfg.db_path}). create-admin 을 먼저 실행하세요.")
        return bad
    with open_db(cfg.db_path) as c:
        r = c.execute("PRAGMA integrity_check").fetchone()[0]
        show(r == "ok", "자료 파일", r)
        probs, n, last = verify_audit(c)
        show(not probs, "감사 기록", f"{n}건, 마지막 해시 {last[:16]}" + (f" — {probs[:3]}" if probs else ""))
        miss = [x["case_id"] for x in c.execute("SELECT id,case_id,sha256 FROM cases")
                if not (cfg.files_dir / f"{x['id']}.pdf").is_file() or _sha(cfg.files_dir / f"{x['id']}.pdf") != x["sha256"]]
        show(not miss, "보고서 원본", f"없거나 바뀐 파일 {miss}" if miss else "모두 일치")
        admins = c.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0]
        show(admins > 0, "관리자", f"{admins}명")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(prog="opis_web", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("create-admin")
    sp.add_parser("serve")
    sp.add_parser("check")
    sp.add_parser("backup").add_argument("folder", type=Path)
    r = sp.add_parser("restore")
    r.add_argument("archive", type=Path)
    r.add_argument("target", type=Path)
    sp.add_parser("import-v1").add_argument("folder", type=Path)
    a = ap.parse_args(argv)
    cfg = Settings()
    if a.cmd == "create-admin":
        user, name = input("아이디: ").strip(), input("이름: ").strip()
        pw = getpass.getpass(f"비밀번호({S.MIN_PASSWORD}자 이상): ")
        if pw != getpass.getpass("비밀번호 다시: "):
            raise SystemExit("두 비밀번호가 다릅니다.")
        create_admin(cfg, user, name or user, pw)
        print("관리자를 만들었습니다.")
    elif a.cmd == "serve":
        import uvicorn

        from .app import create_app
        cfg.check_exposure()
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
        uvicorn.run(create_app(cfg), host=cfg.host, port=cfg.port, server_header=False, proxy_headers=cfg.https, forwarded_allow_ips="127.0.0.1")
    elif a.cmd == "check":
        sys.exit(1 if check(cfg) else 0)
    elif a.cmd == "backup":
        print(backup(cfg, a.folder))
    elif a.cmd == "restore":
        man = restore(a.archive, a.target)
        print(f"복원 완료: {a.target} (백업 시각 {man['at']}). OPIS_DATA={a.target} 로 실행하세요.")
    elif a.cmd == "import-v1":
        import_v1(cfg, a.folder)


if __name__ == "__main__":
    main()
