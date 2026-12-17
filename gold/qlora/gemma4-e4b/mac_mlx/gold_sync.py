#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""골드 저장소 커밋 고정·스냅샷·새 커밋 받기.

  python gold_sync.py status                       # 고정 커밋, 스냅샷 커밋, 원격 main 최신 커밋 비교
  python gold_sync.py snapshot --repo <clone>      # 필요한 파일만 gold_snapshot/ 에 복사(+COMMIT, MANIFEST.sha256)
  python gold_sync.py pull [--commit <sha>]        # ./gold_repo 에 clone/fetch → 지정 커밋(기본 origin/main) checkout
                                                   #  → 스냅샷 갱신 → gold_pin.json 갱신. 이후 ./run.sh build 로 데이터 재생성
GitHub 저장소에는 쓰지 않는다(읽기 전용 clone/fetch 만).
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gold_source as G  # noqa: E402

REMOTE = "https://github.com/worldinyj/opis-gold-benchmarks.git"
CLONE_DIR = G.HERE / "gold_repo"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def snapshot(repo: Path, commit: str) -> None:
    dst = G.SNAPSHOT_DIR
    tmp = dst.with_name("gold_snapshot.tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    files = list(G.SNAPSHOT_FILES)
    for g in G.SNAPSHOT_GLOBS:
        files += sorted(str(Path(p).relative_to(repo)) for p in glob.glob(str(repo / g)))
    lines = []
    for rel in files:
        s = repo / rel
        if not s.exists():
            raise SystemExit(f"저장소에 필요한 파일이 없음: {rel}")
        d = tmp / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, d)
        lines.append(f"{sha256(d)}  {rel}")
    (tmp / "COMMIT").write_text(commit + "\n")
    (tmp / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    if dst.exists():
        shutil.rmtree(dst)
    tmp.rename(dst)
    print(f"스냅샷 {len(files)}개 파일 → {dst} (commit {commit[:10]})")


def write_pin(commit: str, repo: Path) -> None:
    date = ""
    if (repo / ".git").exists():
        date = subprocess.check_output(["git", "-C", str(repo), "log", "-1", "--format=%cI", commit], text=True).strip()
    pin = {"repo": REMOTE, "commit": commit, "commit_date": date,
           "pinned_at": datetime.now().astimezone().isoformat(timespec="seconds")}
    G.PIN_FILE.write_text(json.dumps(pin, ensure_ascii=False, indent=2) + "\n")
    print(f"고정 커밋 → {commit} ({date})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "snapshot", "pin", "pull"])
    ap.add_argument("--repo", help="골드 저장소 clone 경로 (snapshot/pin)")
    ap.add_argument("--commit", help="pull/pin 할 커밋 (기본: origin/main 최신 / 저장소 HEAD)")
    a = ap.parse_args()

    if a.cmd == "status":
        pin = G.load_pin()
        snap = (G.SNAPSHOT_DIR / "COMMIT").read_text().strip() if (G.SNAPSHOT_DIR / "COMMIT").exists() else None
        print(f"고정: {pin.get('commit')} ({pin.get('commit_date')})\n스냅샷: {snap}")
        try:
            remote = subprocess.check_output(["git", "ls-remote", REMOTE, "refs/heads/main"], text=True, timeout=30).split()[0]
            print(f"원격 main: {remote}" + ("  (같음)" if remote == pin.get("commit") else "  ← 새 커밋 있음: python gold_sync.py pull"))
        except Exception as e:  # 오프라인
            print(f"원격 확인 실패(오프라인?): {e}")
        return

    if a.cmd in ("snapshot", "pin"):
        repo = Path(a.repo) if a.repo else G.BOX_REPO
        commit = a.commit or G.git_head(repo)
        if not commit:
            raise SystemExit("커밋을 알 수 없음(--commit 지정)")
        if G.git_head(repo) and G.git_head(repo) != commit:
            raise SystemExit(f"{repo} HEAD 가 {commit} 가 아님")
        if a.cmd == "snapshot":
            snapshot(repo, commit)
        write_pin(commit, repo)
        return

    # pull: 별도 clone(./gold_repo)만 건드린다
    if not (CLONE_DIR / ".git").exists():
        subprocess.check_call(["git", "clone", "--quiet", REMOTE, str(CLONE_DIR)])
    subprocess.check_call(["git", "-C", str(CLONE_DIR), "fetch", "--quiet", "origin"])
    target = a.commit or subprocess.check_output(["git", "-C", str(CLONE_DIR), "rev-parse", "origin/main"], text=True).strip()
    subprocess.check_call(["git", "-C", str(CLONE_DIR), "checkout", "--quiet", "--detach", target])
    commit = G.git_head(CLONE_DIR)
    snapshot(CLONE_DIR, commit)
    write_pin(commit, CLONE_DIR)
    print("다음: ./run.sh build  (splits.json 이 바뀌었으면 시험 8건도 바뀜 → 이전 결과와 직접 비교 금지)")


if __name__ == "__main__":
    main()
