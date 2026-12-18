"""Drive 업로드용 번들 폴더 만들기: python colab/make_bundle.py <출력 상위 폴더>

<출력>/gemma-ta-qlora/ 를 새로 만들고(있으면 지우고) 다음을 넣는다. 이 폴더를 Drive `내 드라이브/02_Dev/sLLM/`에
폴더째 올리면 된다.
  gemma_ta_qlora_colab.ipynb   ← Drive에서 Colab으로 여는 노트북
  scripts/                   ← 학습·채점 스크립트(Colab에서 실행되는 것만)
  data/                      ← build_dataset.py 결과(train/valid/test + build_report.json)
  data_bm25/                 ← build_bm25only.py 결과(운영 조건 valid)
  data_windows/              ← build_windows.py 결과(조각 valid)
  bundle_manifest.json       ← 위 파일들의 SHA-256(노트북 2번 셀이 대조)
  업로드_안내.txt
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # colab_t4/
SCRIPTS = ["common.py", "train_qlora.py", "eval_pweak.py", "eval_windows.py", "metrics.py",
           "verify_env.py", "bench_qlora.py", "check_load.py"]
DATA = {"data": ["train.jsonl", "valid.jsonl", "test.jsonl", "build_report.json"],
        "data_bm25": ["valid_bm25only.jsonl"],
        "data_windows": ["valid_windows.jsonl"]}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = os.path.join(os.path.abspath(sys.argv[1]), "gemma-ta-qlora")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "scripts"))
    for s in SCRIPTS:
        shutil.copy(os.path.join(ROOT, "scripts", s), os.path.join(out, "scripts", s))
    for d, files in DATA.items():
        os.makedirs(os.path.join(out, d))
        for f in files:
            src = os.path.join(ROOT, d, f)
            if not os.path.exists(src):
                sys.exit(f"없음: {src} (README의 데이터 빌드 순서를 먼저 실행)")
            shutil.copy(src, os.path.join(out, d, f))
    subprocess.run([sys.executable, os.path.join(HERE, "make_notebook.py"), os.path.join(out, "gemma_ta_qlora_colab.ipynb")],
                   check=True)

    files = [f"scripts/{s}" for s in SCRIPTS] + [f"{d}/{f}" for d, fs in DATA.items() for f in fs if f != "build_report.json"]
    rep = json.load(open(os.path.join(out, "data", "build_report.json"), encoding="utf-8"))
    try:
        commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "."], capture_output=True, text=True).stdout.strip())
    except Exception:  # noqa: BLE001
        commit, dirty = None, None
    manifest = {"created": datetime.now().isoformat(timespec="seconds"), "code_commit": commit, "code_dirty": dirty,
                "gold_commit": rep["gold"]["commit"], "sha256": {f: sha(os.path.join(out, f)) for f in files}}
    with open(os.path.join(out, "bundle_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "업로드_안내.txt"), "w", encoding="utf-8") as f:
        f.write("이 gemma-ta-qlora 폴더를 Google Drive '내 드라이브/02_Dev/sLLM/' 에 폴더째 업로드하세요(새로 만들기 → 폴더 업로드).\n"
                "업로드가 끝나면 Drive에서 gemma_ta_qlora_colab.ipynb를 더블클릭 → Google Colaboratory로 열고,\n"
                "런타임 유형을 T4 GPU로 바꾼 뒤 위에서부터 실행합니다. 이후 runs/ logs/ models/ 폴더는 노트북이 만듭니다.\n")
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(out) for f in fs)
    print(f"번들: {out} ({size / 2**20:.1f}MB, 파일 {len(files) + 3}개) | 정답셋 {rep['gold']['commit'][:8]} | 코드 {str(commit)[:8]}{' (커밋 안 된 변경 있음)' if dirty else ''}")


if __name__ == "__main__":
    main()
