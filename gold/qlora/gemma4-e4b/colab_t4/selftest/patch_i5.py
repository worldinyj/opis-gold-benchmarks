p='train_colab.py'; s=open(p).read()
old='''            lr_now = sched.get_last_lr()[0]
            scaler.step(opt)
            scaler.update()
            sched.step()
'''
new='''            lr_now = sched.get_last_lr()[0]
            scale_before = scaler.get_scale()
            scaler.step(opt)
            scaler.update()
            # I5: fp16 GradScaler 가 overflow 로 optimizer 갱신을 건너뛰면(scale 이 줄어듦) 학습률도 진행하지 않는다.
            # 단, 건너뛴 갱신의 lr 이 0 이면(첫 갱신, warmup 시작) 맥에서도 가중치가 바뀌지 않으므로 진행한다.
            skipped = scaler.is_enabled() and scaler.get_scale() < scale_before
            if skipped:
                skipped_updates.append((it, lr_now, scale_before, scaler.get_scale()))
            if (not skipped) or lr_now == 0.0:
                sched.step()
            if skipped:
                log(f"[scaler] iter {it}  갱신 건너뜀 (overflow)  lr={lr_now:.3e}  scale {scale_before:.0f}->{scaler.get_scale():.0f}  "
                    f"scheduler {'진행(lr 0)' if lr_now == 0.0 else '유지'}  누적 {len(skipped_updates)}회")
'''
assert old in s; s=s.replace(old,new,1)
old2='''    done_since_save = 0
'''
assert old2 in s; s=s.replace(old2, old2+'''    skipped_updates = []
''',1)
old3='''        (adir / "DONE").write_text(time.strftime("%Y-%m-%d %H:%M:%S") + "\\n")
'''
assert old3 in s, 'done'
s=s.replace(old3, old3+'''        log(f"[scaler] 건너뛴 갱신 {len(skipped_updates)}회: {[(i, f'{lr:.3e}') for i, lr, _, _ in skipped_updates]}")
''',1)
old4='''    ap.add_argument("--model", default="google/gemma-4-E4B-it")'''
assert old4 in s
s=s.replace(old4, '''    ap.add_argument("--model", "--base-model", dest="model", default=C.DEFAULT_BASE_MODEL,
                    help=f"기반 모델 HF id (기본 {C.DEFAULT_BASE_MODEL}: 맥 mlx-community/gemma-4-E4B-it-qat-4bit 와 같은 QAT 가중치)")''',1)
open(p,'w').write(s)

p='score_colab.py'; s=open(p).read()
assert old4 in s
s=s.replace(old4, '''    ap.add_argument("--model", "--base-model", dest="model", default=C.DEFAULT_BASE_MODEL,
                    help=f"기반 모델 HF id (기본 {C.DEFAULT_BASE_MODEL}). 학습 때 쓴 기반 모델과 같아야 함")''',1)
open(p,'w').write(s)

p='colab_qlora_lib.py'; s=open(p).read()
if 'DEFAULT_BASE_MODEL' not in s:
    s=s.replace('import numpy as np\n', 'import numpy as np\n\n# 기본 기반 모델: Google QAT(q4_0) 의 양자화 전 bf16 가중치. 맥 mlx-community/gemma-4-E4B-it-qat-4bit 의 원본과 같은 가중치.\nDEFAULT_BASE_MODEL = "google/gemma-4-E4B-it-qat-q4_0-unquantized"\n',1)
open(p,'w').write(s)
print('patched')
