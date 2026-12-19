"""Drive 업로드용 번들: python colab/make_bundle.py <출력 상위 폴더> [--data <sft_data/single_s2048_sample_v2_inf>]

<출력>/exaone-gemmacond-qlora/ 를 새로 만들고(있으면 지우고) 다음을 넣는다. 폴더째 Drive `내 드라이브/02_Dev/sLLM/`에 올린다.
  exaone_gemmacond_qlora_colab.ipynb, scripts/, refs/, data/single_s2048_sample_v2_inf/fold_0..2/, bundle_manifest.json(SHA-256)
데이터는 Gemma 실험(gold_bench)이 만든 것을 그대로 쓴다(정답셋 619ed32ee7). 기본 위치는 저장소 안의 data/ 사본.
data_manifest.json(저장소에 커밋)의 해시와 다르면 멈춘다 → Gemma가 학습한 데이터와 같은 파일임을 보장.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
VARIANT = "single_s2048_sample_v2_inf"
FILES = ["train.jsonl", "valid.jsonl", "test.jsonl", "meta_train.jsonl", "meta_valid.jsonl", "meta_test.jsonl", "stats.json"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--data", default=os.path.join(TOP, "data", VARIANT))
    a = ap.parse_args()
    want = json.load(open(os.path.join(TOP, "data_manifest.json"), encoding="utf-8"))["files"]
    out = os.path.join(os.path.abspath(a.out), "exaone-gemmacond-qlora")
    if os.path.exists(out):
        shutil.rmtree(out)
    man = {}
    for fold in ["fold_0", "fold_1", "fold_2"]:
        for f in FILES:
            src = os.path.join(a.data, fold, f)
            rel = f"data/{VARIANT}/{fold}/{f}"
            h = sha(src)
            if want.get(rel) != h:
                sys.exit(f"데이터 해시가 data_manifest.json과 다릅니다: {rel}")
            os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
            shutil.copy2(src, os.path.join(out, rel))
            man[rel] = h
    for d, names in [("scripts", ["gc_lib.py", "train_gc.py", "score_gc.py", "summarize_gc.py", "prequantize.py"]),
                     ("refs", sorted(f for f in os.listdir(os.path.join(TOP, "refs")) if f.endswith(".jsonl")))]:
        os.makedirs(os.path.join(out, d), exist_ok=True)
        for n in names:
            shutil.copy2(os.path.join(TOP, d, n), os.path.join(out, d, n))
            man[f"{d}/{n}"] = sha(os.path.join(out, d, n))
    nb = os.path.join(out, "exaone_gemmacond_qlora_colab.ipynb")
    subprocess.run([sys.executable, os.path.join(HERE, "make_notebook.py"), nb], check=True)
    man[os.path.basename(nb)] = sha(nb)
    rev = subprocess.run(["git", "-C", TOP, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", TOP, "status", "--porcelain", "."], capture_output=True, text=True).stdout.strip()
    json.dump({"code_commit": rev, "uncommitted_changes": bool(dirty), "gold_commit": "619ed32ee74ba2c98c2062f185a41154975c3886",
               "files": man}, open(os.path.join(out, "bundle_manifest.json"), "w"), indent=1)
    with open(os.path.join(out, "업로드_안내.txt"), "w", encoding="utf-8") as f:
        f.write("이 exaone-gemmacond-qlora 폴더를 Google Drive '내 드라이브/02_Dev/sLLM/' 에 폴더째 업로드하세요.\n"
                "Drive에서 exaone_gemmacond_qlora_colab.ipynb → Google Colaboratory로 열기 → 런타임 유형 T4 GPU → 위에서부터 실행.\n"
                "기존 exaone-qlora 폴더(4bit 사본이 들어 있음)는 지우거나 옮기지 마세요.\n")
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(out) for f in fs)
    print(f"번들: {out} ({size/1e6:.1f}MB, 파일 {len(man)+2}개) | 코드 {rev[:8]}{' (커밋 안 된 변경 있음)' if dirty else ''}")


if __name__ == "__main__":
    main()
