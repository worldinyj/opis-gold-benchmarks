"""test 채점 노트북 검사(GPU·네트워크 불필요). 마지막 줄 'STAGE2 TEST FLOW OK'.

  <venv>/bin/python tests/stage2_test_check.py
실제 노트북 셀과 stage2_test.py 를 임시 폴더에서 실행한다. 모델 계산(score_gc.py)·변환·설치만 가짜이고,
score_gc.py 자체는 가짜 모델로 --cases 선택과 test 저장 이름을 따로 확인한다.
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
PRE = "single_s2048_sample_v2_inf_bal_"
RUNS = {"gemma": ("colab_qat_lr2e5e2", "google/gemma-4-E4B-it-qat-q4_0-unquantized"), "qwen": ("colab_qwen3-8b_lr2e5e2", "unsloth/Qwen3-8B-unsloth-bnb-4bit"),
        "exaone": ("colab_exaone3.5-7.8b_lr2e5e2", "/tmp/models/exaone35-7.8b-bnb-nf4")}
FAKE_SCORE = '''import sys,json,os,hashlib
from pathlib import Path
a=sys.argv; g=lambda k:a[a.index(k)+1]; root=Path(g("--root")); tag=g("--tag-prefix"); test="--split" in a
run=f"single_s2048_sample_v2_inf_bal_{tag}s0-fold_0"; assert (root/"adapters"/run/"DONE").exists()
assert os.environ["GC_PROFILE"].split("-")[0][:4] in g("--model").lower().replace("_",""), (os.environ["GC_PROFILE"], g("--model"))
out=root/"preds"/f"{run}-score-fold_0-{'test' if test else 'check'}-fp32.jsonl"
if test:
    by={}
    for l in open(root/"data/single_s2048_sample_v2_inf/fold_0/meta_test.jsonl"):
        m=json.loads(l); h=int(hashlib.md5((tag+m["case_id"]+m["attributes"][0]).encode()).hexdigest(),16)%1000/1000
        by.setdefault(m["case_id"],[]).append({"attribute":m["attributes"][0],"p_weak":0.6*h+0.4*m["labels"][0]})
    rows=[{"case_id":c,"attributes":v} for c,v in by.items()]
else:
    ref=next(p for p in (root/"refs").glob("*") if p.name.startswith(os.environ["GC_PROFILE"]))
    if os.environ.get("FAKE_BAD")==os.environ["GC_PROFILE"]: ref=next(p for p in (root/"refs").glob("*") if p!=ref)
    rows=[r for r in map(json.loads,open(ref)) if r["case_id"] in g("--cases").split(",")]
with open(out,"w") as f: f.writelines(json.dumps(r)+"\\n" for r in rows)
open(os.environ["CALLS"],"a").write(f"{'test' if test else 'check'}:{tag}\\n"); print("점수 파일: x")
'''
FAKE_PREQ = 'import sys,os\nos.makedirs(sys.argv[sys.argv.index("--local")+1])\nprint("PREQUANT OK")\n'


def execute(nb, kg, env, confirm):
    buf, g, err, old = io.StringIO(), {"__name__": "__main__"}, None, dict(os.environ)
    os.environ.update(env)
    try:
        with contextlib.redirect_stdout(buf):
            for c in nb["cells"]:
                if c["cell_type"] != "code":
                    continue
                s = "".join(c["source"])
                if confirm:
                    s = s.replace("CONFIRM_TEST = False   #", "CONFIRM_TEST = True   #")
                s = s.replace('("/kaggle/tmp", "/tmp")', f'("{kg}/tmp",)').replace('"/kaggle/', f'"{kg}/')
                s = s.replace('[sys.executable, "-m", "pip"', '["fakepip"').replace("assert torch.cuda.is_available()", "pass").replace("import torch, transformers as t, bitsandbytes as b; import peft, transformers.activations;", "import types; torch=t=b=types.SimpleNamespace(__version__='x');")
                s = s.replace('"report", "--root", ROOT,', '"report", "--boot", "60", "--root", ROOT,')
                exec(compile(s, "cell", "exec"), g)
                if "lock = {" in s:
                    (Path(g["ROOT"]) / "scripts/score_gc.py").write_text(FAKE_SCORE); (Path(g["ROOT"]) / "scripts/prequantize.py").write_text(FAKE_PREQ)
    except BaseException as e:  # noqa: BLE001
        err = e
    finally:
        os.environ.clear(); os.environ.update(old)
    return buf.getvalue(), err


def adapter(d, base, data=b"w"):
    d.mkdir(parents=True); (d / "adapter_model.safetensors").write_bytes(data); (d / "DONE").write_text("x")
    (d / "adapter_config.json").write_text(json.dumps({"base_model_name_or_path": base}))


def real_score_gc():
    """진짜 score_gc.py 를 가짜 모델로 실행: --cases 는 그 사건만 -check 파일에, test 는 207건 전체를 -test 파일에."""
    code = '''
import sys,types,json,torch
sys.path.insert(0,"scripts"); import gc_lib as C
class M:
    def eval(self): return self
C.load_quantized_model=lambda m:(M(),object(),None); C.memory_report=lambda m:None
peft=types.ModuleType("peft"); peft.PeftModel=types.SimpleNamespace(from_pretrained=lambda m,p:m); sys.modules["peft"]=peft
C.decision_ids=lambda t:([1]*4,3,5); C.encode_score_prompt=lambda t,m,c:[1,2]+c
C.hidden_states=lambda m,x:torch.zeros(1,x.shape[1],2); C.project_logits=lambda m,h,force_fp32=False:torch.arange(8.).view(1,1,8)
import score_gc; score_gc.main()
'''
    with tempfile.TemporaryDirectory() as td:
        r = Path(td); (r / "data").symlink_to(TOP / "data")
        adapter(r / f"adapters/{PRE}colab_qat_lr2e5e2s0-fold_0", "x")
        base = [sys.executable, "-c", code, "--root", td, "--fold", "fold_0", "--seed", "0", "--tag-prefix", "colab_qat_lr2e5e2"]
        go = lambda *x: subprocess.run(base + list(x), cwd=TOP, capture_output=True, text=True, env=dict(os.environ, GC_PROFILE="gemma4-e4b"))
        p = go("--cases", "ROOT-001,ROOT-011"); assert p.returncode == 0, p.stderr[-800:]
        p = go("--split", "test"); assert p.returncode == 0, p.stderr[-800:]
        assert go("--split", "test", "--cases", "ROOT-004").returncode != 0 and go("--cases", "ROOT-999").returncode != 0
        rows = {f.name.rsplit("fold_0-", 1)[1]: [json.loads(l) for l in open(f)] for f in (r / "preds").glob("*")}
        assert set(rows) == {"check-fp32.jsonl", "test-fp32.jsonl"}, set(rows)
        assert sum(len(x["attributes"]) for x in rows["check-fp32.jsonl"]) == 41 and sum(len(x["attributes"]) for x in rows["test-fp32.jsonl"]) == 207
        assert rows["test-fp32.jsonl"][0]["config"]["split"] == "test"


real_score_gc(); print("[1] score_gc.py: --cases 41속성, test 207속성, 파일 이름 OK")
with tempfile.TemporaryDirectory() as td:
    td = Path(td).resolve()
    subprocess.run([sys.executable, str(TOP / "kaggle_test/make_bundle.py"), str(td)], check=True, stdout=subprocess.DEVNULL)
    b = td / "stage2-test-kaggle"; nb = json.load(open(b / "stage2_test_kaggle.ipynb", encoding="utf-8"))
    for c in json.load(open(b / "stage2_collect_adapters_colab.ipynb", encoding="utf-8"))["cells"]:
        if c["cell_type"] == "code": compile("".join(c["source"]), "colab", "exec")
    (td / "bin").mkdir(); (td / "bin/nvidia-smi").write_text("#!/bin/sh\necho 'Tesla T4, 15360 MiB'\n"); (td / "bin/nvidia-smi").chmod(0o755)
    (td / "bin/fakepip").write_text('#!/bin/sh\necho "pip:$*" >> "$CALLS.pip"\n'); (td / "bin/fakepip").chmod(0o755)

    def fresh(name, zipped=False, skip=(), prev=None):
        kg = td / name; (kg / "working").mkdir(parents=True); (kg / "tmp").mkdir(); ds = kg / "input/datasets/u/stage2-test-bundle"; ds.mkdir(parents=True)
        for k, (tag, base) in RUNS.items():
            if k in skip: continue
            run = f"{PRE}{tag}s0-fold_0"
            if k == "exaone":
                e = kg / "input/notebooks/u/exaone/gc_run/adapters"; adapter(e / run, base, b"ex"); adapter(e / run / "ckpt_0000024", base, b"old"); adapter(e / (PRE + "smoke_exaone3.5-7.8bs0-fold_0"), base, b"sm")
            elif zipped:
                adapter(td / f"{name}_{k}" / run, base, k.encode()); shutil.make_archive(str(ds / f"adapter_{k}"), "zip", td / f"{name}_{k}")
            else:
                adapter(ds / f"adapter_{k}" / run, base, k.encode())
        if zipped: shutil.copy(b / "stage2-test-bundle.zip", ds)
        else: zipfile.ZipFile(b / "stage2-test-bundle.zip").extractall(ds / "stage2-test-bundle")
        if prev: shutil.copytree(prev / "working/gc_test", kg / "input/notebooks/u/prev/gc_test")
        return kg, {"PATH": f"{td}/bin:{os.environ['PATH']}", "CALLS": str(kg / "calls")}
    calls = lambda kg: (kg / "calls").read_text().split() if (kg / "calls").exists() else []

    k1, env = fresh("k1"); o, e = execute(nb, k1, env, False)
    assert e is None and "재현 확인까지 성공" in o and len(calls(k1)) == 3 and not any(c.startswith("test") for c in calls(k1)), (e, o[-2000:])
    print("[2] CONFIRM_TEST=False: 재현 확인만, test 열지 않음")
    k2, env = fresh("k2", prev=k1); o, e = execute(nb, k2, env, True)
    assert e is None and "비교표까지 성공" in o and sorted(c[:5] for c in calls(k2)) == ["test:"] * 3, (e, o[-2000:])
    names = zipfile.ZipFile(k2 / "working/results_stage2_test.zip").namelist()
    assert "logs/summary_test.json" in names and not any("safetensors" in n or n.startswith("data") for n in names), names
    k3, env = fresh("k3", prev=k2); o, e = execute(nb, k3, env, True)
    assert e is None and calls(k3) == [] and "비교표까지 성공" in o, (e, o[-1500:])
    for k in (k1, k2):   # 5.1.0 설치 바로 뒤에는 kernels 제거가 와야 한다(2026-12-19 첫 실행 실패 원인)
        pip = (k / "calls.pip").read_text().splitlines(); i = [n for n, l in enumerate(pip) if "transformers==5.1.0" in l]
        assert i and all("uninstall" in pip[n + 1] and "kernels" in pip[n + 1] for n in i), pip
    print("[3] 이어서 test 1회 채점, 다시 실행해도 재채점 없음")
    k4, env = fresh("k4", zipped=True); o, e = execute(nb, k4, {**env, "FAKE_BAD": "qwen3-8b"}, True)
    assert e is None and "재현 확인 실패" in o and "실패한 단계 ['2_repro_qwen']" in o and not any(c.startswith("test") for c in calls(k4)), (e, o[-2000:])
    print("[4] 한 모델이라도 재현 실패면 test 열지 않음, 안 풀린 zip 처리")
    k5, env = fresh("k5", skip=("gemma",)); o, e = execute(nb, k5, env, True)
    assert isinstance(e, AssertionError) and "gemma: 찾지 못함" in str(e), e
    k6, env = fresh("k6", prev=k2); next(k6.glob("input/datasets/**/adapter_qwen/*/adapter_model.safetensors")).write_bytes(b"other"); o, e = execute(nb, k6, env, True)
    assert isinstance(e, AssertionError) and "1회 원칙" in str(e) and calls(k6) == [], e
    print("[5] 어댑터 누락·교체 차단")
# 허용값이 학습 전/후 차이를 잡아내는지 실제 점수로 확인
R = TOP / "results/kaggle/exaone3.5-7.8b-gemmacond"; fin, base = next(R.glob("*_bal_colab_*")), next(R.glob("*_base_*"))
chk = lambda n: subprocess.run([sys.executable, str(TOP / "scripts/stage2_test.py"), "check", "--ref", str(fin), "--new", str(n)], capture_output=True, text=True)
assert chk(fin).returncode == 0 and chk(base).returncode != 0
print("[6] 같은 점수는 통과, 어댑터가 빠진 점수는 실패")
print("STAGE2 TEST FLOW OK")
