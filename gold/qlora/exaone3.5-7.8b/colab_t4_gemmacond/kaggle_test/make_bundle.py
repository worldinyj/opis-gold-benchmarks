"""test 채점용 업로드 파일 만들기: python kaggle_test/make_bundle.py <출력 상위 폴더>

<출력>/stage2-test-kaggle/ 에 stage2-test-bundle.zip(scripts·refs·fold_0 valid/test)과 노트북 2개를 만든다. 폴더가 이미 있으면 멈춘다.
"""
import glob
import hashlib
import json
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
D = "data/single_s2048_sample_v2_inf/fold_0/"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", TOP, *a], capture_output=True, text=True).stdout.strip()


def main():
    out = os.path.join(os.path.abspath(sys.argv[1]), "stage2-test-kaggle")
    if os.path.exists(out):
        sys.exit(f"이미 있습니다: {out} (이름을 바꿔 보관한 뒤 다시 실행)")
    src = {D + n: D + n for n in ("valid.jsonl", "meta_valid.jsonl", "test.jsonl", "meta_test.jsonl")}
    want = json.load(open(os.path.join(TOP, "data_manifest.json"), encoding="utf-8"))["files"]
    for rel in src:
        if sha(os.path.join(TOP, rel)) != want[rel]:
            sys.exit(f"데이터 해시가 data_manifest.json과 다릅니다: {rel}")
    for n in ("gc_lib.py", "score_gc.py", "summarize_gc.py", "prequantize.py", "stage2_test.py"):
        src[f"scripts/{n}"] = f"scripts/{n}"
    for n in ("gemma4-e4b_qat_colab_s0-fold_0.jsonl", "qwen3-8b_gemmacond_colab_s0-fold_0.jsonl"):
        src[f"refs/{n}"] = f"refs/{n}"
    ex, = glob.glob(os.path.join(TOP, "results/kaggle/exaone3.5-7.8b-gemmacond/*_bal_colab_*-fp32.jsonl"))
    src["refs/exaone3.5-7.8b_gemmacond_kaggle_s0-fold_0.jsonl"] = os.path.relpath(ex, TOP)
    man = {"code_commit": git("rev-parse", "HEAD"), "uncommitted_changes": bool(git("status", "--porcelain", ".")),
           "files": {k: sha(os.path.join(TOP, v)) for k, v in src.items()}}
    os.makedirs(out)
    with zipfile.ZipFile(os.path.join(out, "stage2-test-bundle.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in src.items():
            z.write(os.path.join(TOP, v), k)
        z.writestr("stage2_manifest.json", json.dumps(man, indent=1))
    subprocess.run([sys.executable, os.path.join(HERE, "make_notebook.py"), out], check=True)
    print(f"번들: {out} | 파일 {len(src)}개 | 코드 {man['code_commit'][:8]}{' (커밋 안 된 변경 있음)' if man['uncommitted_changes'] else ''}")


if __name__ == "__main__":
    main()
