#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EXAONE 4bit 사본 준비: 이미 있는 사본을 로컬 디스크로 가져오고, 없으면 허브 원본(fp32 31GB)으로 만든다.

  python scripts/prequantize.py --local /content/models/exaone35-7.8b-bnb-nf4 --drive <새로 만들 때 저장할 폴더> [--find <기존 사본 폴더> ...]

T-A 실험(colab_t4/scripts/prequantize.py)이 만든 사본과 같은 설정(NF4, double quant, fp16)이라 그대로 쓸 수 있다.
사본의 prequant_info.json 에 적힌 원본·리비전·총 바이트가 맞을 때만 쓴다. 마지막 줄 'PREQUANT OK'.
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gc_lib as C  # noqa: E402

INFO = "prequant_info.json"


def problem(d: Path) -> str:
    """사본을 쓸 수 없는 이유(빈 문자열이면 정상)."""
    if not (d / INFO).is_file():
        return f"{INFO} 없음"
    info = json.load(open(d / INFO, encoding="utf-8"))
    if (info.get("source"), info.get("revision")) != (C.PROFILE["base"], C.PROFILE["revision"]):
        return f"원본·리비전이 다름: {info.get('source')} {info.get('revision')}"
    miss = [f for f in info["files"] if not (d / f).is_file()]
    if miss:
        return f"없는 파일 {miss}"
    size = sum((d / f).stat().st_size for f in info["files"])
    return "" if size == info["bytes"] else f"크기 불일치 {size} != {info['bytes']}(복사가 덜 됨)"


def copy_dir(src: Path, dst: Path):
    tmp = dst.with_name(dst.name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, tmp)
    os.replace(tmp, dst)  # 복사가 끝난 뒤에만 최종 이름이 생긴다


def build(dst: Path):
    from huggingface_hub import hf_hub_download
    t0 = time.time()
    print("[make] 허브 원본 31GB를 받아 양자화합니다", flush=True)
    model, tok, _ = C.load_quantized_model(C.PROFILE["base"])
    tmp = dst.with_name(dst.name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    model.save_pretrained(str(tmp), safe_serialization=True)
    tok.save_pretrained(str(tmp))
    for f in ("modeling_exaone.py", "configuration_exaone.py"):
        if not (tmp / f).exists():
            shutil.copy(hf_hub_download(C.PROFILE["base"], f, revision=C.PROFILE["revision"]), tmp / f)
    files = sorted(p.name for p in tmp.iterdir() if p.is_file())
    info = {"source": C.PROFILE["base"], "revision": C.PROFILE["revision"], "quant": "bnb nf4 + double quant, compute fp16",
            "bytes": sum((tmp / f).stat().st_size for f in files), "files": files, "seconds": round(time.time() - t0)}
    json.dump(info, open(tmp / INFO, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    os.replace(tmp, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", required=True)
    ap.add_argument("--drive", default="", help="새로 만든 사본을 보관할 폴더(Colab Drive). 비우면 보관하지 않음(Kaggle)")
    ap.add_argument("--find", nargs="*", default=[])
    a = ap.parse_args()
    local, drive = Path(a.local), Path(a.drive) if a.drive else None
    if local.exists() and problem(local):
        print(f"[local] 다시 가져옴: {problem(local)}")
        shutil.rmtree(local)
    if not local.exists():
        for src in [drive, *map(Path, a.find)]:
            if src is None or not src.is_dir():
                continue
            why = problem(src)
            if why:
                print(f"[건너뜀] {src}: {why}")
                continue
            t0 = time.time()
            copy_dir(src, local)
            print(f"[copy] {src} → {local} ({time.time()-t0:.0f}초)", flush=True)
            break
        else:
            build(local)
            if drive is not None and not drive.exists():
                copy_dir(local, drive)
                print(f"[save] {drive}", flush=True)
    why = problem(local)
    if why:
        sys.exit(f"PREQUANT FAIL: {why}")
    print(f"[확인] {local} {json.load(open(local / INFO, encoding='utf-8'))['bytes']/2**30:.2f}GB, 원본 {C.PROFILE['base']}@{C.PROFILE['revision'][:8]}")
    print("PREQUANT OK")


if __name__ == "__main__":
    main()
