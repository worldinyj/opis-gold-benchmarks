"""I5 점검: train_colab.py 와 같은 규칙으로 GradScaler 건너뜀과 학습률 스케줄러를 흉내 낸다 (CPU GradScaler)."""
import sys
sys.path.insert(0, "/workspace/colab_qlora")
import torch
import colab_qlora_lib as C

def run(skip_at, new_rule, updates=68, warm=3):
    p = torch.nn.Parameter(torch.zeros(1))
    opt = torch.optim.SGD([p], lr=2e-5)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda u: C.mlx_lr(u, 2e-5, updates, warm) / 2e-5)
    scaler = torch.amp.GradScaler("cpu")
    applied = []
    for u in range(updates):
        lr_now = sched.get_last_lr()[0]
        scaler.scale(p.sum()).backward()
        if u in skip_at:
            p.grad[0] = float('inf')
        before = scaler.get_scale()
        if not (u in skip_at):
            applied.append(lr_now)
        scaler.step(opt); scaler.update()
        skipped = scaler.get_scale() < before
        assert skipped == (u in skip_at)
        if new_rule:
            if (not skipped) or lr_now == 0.0:
                sched.step()
        else:
            sched.step()
        opt.zero_grad(set_to_none=True)
    return applied

mac = [C.mlx_lr(u, 2e-5, 68, 3) for u in range(68)]
print('mac lr seq[:4]', [f'{x:.3e}' for x in mac[:4]])
for skip in [set(), {0}, {5}, {0, 5}, {10, 11}]:
    old = run(skip, False); new = run(skip, True)
    eff = [x for x in mac if x != 0.0]
    # 건너뛴 갱신 뒤 실제로 적용된 lr 이 맥의 (lr 0 제외) 순서와 맞는지
    print(f"skip={sorted(skip)}: old applied[:4]={[f'{x:.3e}' for x in old[:4]]} match_mac_seq={old == mac[:len(old)]}; "
          f"new applied[:4]={[f'{x:.3e}' for x in new[:4]]} match_mac_seq={new == mac[:len(new)]}; real updates old={len(old)} new={len(new)}")
