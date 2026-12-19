"""Kaggle 노트북 흐름 검사(GPU·네트워크 불필요): 번들의 실제 셀을 임시 폴더에서 실행한다. 마지막 줄 'KAGGLE FLOW OK'.

  <venv>/bin/python tests/kaggle_flow_check.py

/kaggle 경로만 임시 폴더로 바꾸고 nvidia-smi·설치 셀·GPU 스크립트(train/score/prequantize)는 가짜로 대신한다. 요약 스크립트는 실제 것을 쓴다.
확인: 정상 완주 / 학습 중 실패 시 예외 없이 끝나고 뒤 단계 건너뜀·체크포인트 보존 / 이전 Output을 붙이면 이어감 /
      zip이 안 풀린 Input 처리 / 파일 손상·P100이면 멈춤 / 결과 zip에 어댑터·원문 없음
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

TOP = Path(__file__).resolve().parent.parent
FAKE = {
    "prequantize.py": 'import sys,os\nos.makedirs(sys.argv[sys.argv.index("--local")+1],exist_ok=True)\nprint("PREQUANT OK")\n',
    "train_gc.py": '''import sys,os
from pathlib import Path
a=sys.argv; root=Path(a[a.index("--root")+1]); smoke="--max-iters" in a
d=root/"adapters"/("smoke_x" if smoke else "v_colab_exaone_s0-fold_0"); had=(d/"ckpt_0000024").exists()
(d/"ckpt_0000024").mkdir(parents=True,exist_ok=True); (d/"adapter_model.safetensors").write_bytes(b"x")
if not smoke: print("RESUMED" if had else "FRESH")
if not smoke and os.environ.get("FAKE_FAIL"): sys.exit("가짜 실패")
print("===== train 종료")
''',
    "score_gc.py": '''import sys,json
from pathlib import Path
a=sys.argv; root=Path(a[a.index("--root")+1]); base="--base-only" in a
src=(root/"refs"/"gemma4-e4b_qat_colab_s0-fold_0.jsonl").read_text()
(root/"preds"/(("base" if base else "final")+"-score-fold_0-fp32.jsonl")).write_text(src)
print("점수 파일: x")
''',
}


def execute(nb, kg, env):
    """셀을 실행하고 (출력, 예외)를 돌려준다."""
    buf, g, err = io.StringIO(), {"__name__": "__main__"}, None
    old = dict(os.environ); os.environ.update(env)
    try:
        with contextlib.redirect_stdout(buf):
            for c in nb["cells"]:
                src = "".join(c["source"])
                if c["cell_type"] != "code" or src.startswith("!pip"):
                    continue
                src = src.replace('("/kaggle/tmp", "/tmp")', f'("{kg}/tmp",)').replace('"/kaggle/', f'"{kg}/').replace("free > 40", "True")
                exec(compile(src, "cell", "exec"), g)
                if "ROOT, QLOCAL" in src:
                    for n, t in FAKE.items():
                        (Path(g["ROOT"]) / "scripts" / n).write_text(t)
    except BaseException as e:  # noqa: BLE001
        err = e
    finally:
        os.environ.clear(); os.environ.update(old)
    return buf.getvalue(), err


with tempfile.TemporaryDirectory() as td:
    td = Path(td).resolve()
    subprocess.run([sys.executable, str(TOP / "kaggle/make_bundle.py"), str(td)], check=True, stdout=subprocess.DEVNULL)
    b = td / "exaone-gemmacond-kaggle"
    nb = json.load(open(b / "exaone_gemmacond_qlora_kaggle.ipynb", encoding="utf-8"))
    (td / "bin").mkdir(); smi = td / "bin/nvidia-smi"

    def gpu(name):
        smi.write_text(f"#!/bin/sh\necho '{name}, 15360 MiB'\n"); smi.chmod(0o755)
    gpu("Tesla T4")
    env = {"PATH": f"{td}/bin:{os.environ['PATH']}"}

    def fresh(name, unzip=True):
        kg = td / name
        (kg / "working").mkdir(parents=True); (kg / "tmp").mkdir(); d = kg / "input/datasets/user/exaone-gemmacond-bundle"; d.mkdir(parents=True)
        if unzip:
            zipfile.ZipFile(b / "exaone-gemmacond-bundle.zip").extractall(d)
        else:
            shutil.copy(b / "exaone-gemmacond-bundle.zip", d)
        return kg

    k = fresh("k1"); out, e = execute(nb, k, env)
    assert e is None and "결과: 모든 단계 성공" in out and "Qwen3-8B s0" in out and "FRESH" in out, (e, out[-1500:])
    names = zipfile.ZipFile(k / "working/results_exaone3.5-7.8b_gemmacond.zip").namelist()
    assert any("summary" in n for n in names) and not any("safetensors" in n or n.startswith("data") for n in names), names
    k = fresh("k2", unzip=False); out, e = execute(nb, k, {**env, "FAKE_FAIL": "1"})
    assert e is None and "[실패] 3_train" in out and "[건너뜀] 4_score_final" in out and "실패한 단계 ['3_train']" in out, (e, out[-1500:])
    k3 = fresh("k3"); shutil.copytree(k / "working/gc_run", k3 / "input/notebooks/user/prev/gc_run"); out, e = execute(nb, k3, env)
    assert e is None and "이어받음" in out and "[건너뜀] 1_smoke" in out and "RESUMED" in out and "모든 단계 성공" in out, (e, out[-1500:])
    k = fresh("k4"); p = next(k.glob("input/**/fold_0/train.jsonl")); p.write_text(p.read_text()[:-5]); out, e = execute(nb, k, env)
    assert isinstance(e, AssertionError) and "train.jsonl" in str(e), e
    gpu("Tesla P100-PCIE-16GB"); out, e = execute(nb, fresh("k5"), env)
    assert isinstance(e, AssertionError) and "T4" in str(e), e
print("KAGGLE FLOW OK")
