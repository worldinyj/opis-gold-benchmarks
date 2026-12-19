"""Kaggle 업로드 파일 만들기: python kaggle/make_bundle.py <출력 상위 폴더>

<출력>/exaone-gemmacond-kaggle/
  exaone-gemmacond-bundle.zip            ← 비공개 Dataset으로 올림(scripts, refs, data, bundle_manifest.json)
  exaone_gemmacond_qlora_kaggle.ipynb    ← Kaggle 노트북으로 가져오기
데이터 해시가 data_manifest.json 과 다르면 멈춘다. 출력 폴더가 이미 있으면 덮어쓰지 않고 멈춘다.
"""
import hashlib
import json
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
SCRIPTS = ["gc_lib.py", "train_gc.py", "score_gc.py", "summarize_gc.py", "prequantize.py"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", TOP, *a], capture_output=True, text=True).stdout.strip()


def main():
    out = os.path.join(os.path.abspath(sys.argv[1]), "exaone-gemmacond-kaggle")
    if os.path.exists(out):
        sys.exit(f"이미 있습니다: {out} (이름을 바꿔 보관한 뒤 다시 실행)")
    files = dict(json.load(open(os.path.join(TOP, "data_manifest.json"), encoding="utf-8"))["files"])
    for rel, want in files.items():
        if sha(os.path.join(TOP, rel)) != want:
            sys.exit(f"데이터 해시가 data_manifest.json과 다릅니다: {rel}")
    for rel in [f"scripts/{n}" for n in SCRIPTS] + [f"refs/{n}" for n in sorted(os.listdir(os.path.join(TOP, "refs"))) if n.endswith(".jsonl")]:
        files[rel] = sha(os.path.join(TOP, rel))
    man = {"code_commit": git("rev-parse", "HEAD"), "uncommitted_changes": bool(git("status", "--porcelain", ".")),
           "gold_commit": "619ed32ee74ba2c98c2062f185a41154975c3886", "files": files}
    os.makedirs(out)
    with zipfile.ZipFile(os.path.join(out, "exaone-gemmacond-bundle.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(os.path.join(TOP, rel), rel)
        z.writestr("bundle_manifest.json", json.dumps(man, indent=1))
    subprocess.run([sys.executable, os.path.join(HERE, "make_notebook.py"), os.path.join(out, "exaone_gemmacond_qlora_kaggle.ipynb")], check=True)
    print(f"번들: {out} | 파일 {len(files)}개 | 코드 {man['code_commit'][:8]}{' (커밋 안 된 변경 있음)' if man['uncommitted_changes'] else ''}")


if __name__ == "__main__":
    main()
