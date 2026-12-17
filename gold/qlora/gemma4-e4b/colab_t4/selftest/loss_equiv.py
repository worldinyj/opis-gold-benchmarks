"""balanced 판정 손실: MLX(decision_loss.py) 와 PyTorch 구현이 같은 값인지 무작위 로짓으로 비교 + 데이터 순서/학습률 재현 확인."""
import sys, json, math
sys.path.insert(0, "/workspace/colab_qlora"); sys.path.insert(0, "/workspace/all_test/kit")
import numpy as np, torch
import mlx.core as mx
import decision_loss
import colab_qlora_lib as C

fn = decision_loss.make_loss(2.0, 4, 1847, 2416, "balanced")
class Fake:
    def __init__(self, lg): self.lg = lg
    def __call__(self, x): return self.lg[:, :x.shape[1]]
rng = np.random.default_rng(0)
worst = 0
for trial in range(30):
    L = int(rng.integers(30, 80)); off = int(rng.integers(10, L - 8))
    toks = rng.integers(0, 3000, size=L)
    toks[off + 4] = 1847 if trial % 2 else 2416
    if trial % 7 == 0: toks[off + 4] = 55   # 판정 토큰이 아닌 경우
    lg = rng.normal(size=(1, L, 3000)).astype(np.float32) * 3
    lm, nt = fn(Fake(mx.array(lg)), mx.array(toks[None].astype(np.int32)), mx.array([[off, L]]))
    # torch: 전체 위치 로짓에서 targets = toks[1:]
    t_logits = torch.tensor(lg[0, :-1]); targets = torch.tensor(toks[1:].astype(np.int64))
    tl, tn, nd = C.balanced_loss_from_logits(t_logits, targets, offset=off, weight=2.0)
    # torch: 학습 코드처럼 정답 위치만 잘라 offset=1 로
    sel = torch.tensor(lg[0, off - 1: L - 1]); tsel = torch.tensor(toks[off:].astype(np.int64))
    ts, _, _ = C.balanced_loss_from_logits(sel, tsel, offset=1, weight=2.0)
    d = max(abs(float(lm.item()) - float(tl)), abs(float(lm.item()) - float(ts)))
    worst = max(worst, d)
    assert int(nt.item()) == int(tn)
print(f"loss equivalence: 30 trials, max |mlx - torch| = {worst:.2e}")

# 데이터 순서: mlx iterate_batches 와 비교
from mlx_lm.tuner.trainer import iterate_batches
class DS:
    def __init__(self, seqs): self.s = seqs
    def __len__(self): return len(self.s)
    def __getitem__(self, i): return (self.s[i], 1)
for seed in (0, 1):
    seqs = [list(range(int(n))) for n in rng.integers(5, 60, size=50)]
    it = iterate_batches(DS(seqs), 1, 2048, loop=True, seed=seed)
    ref = []
    for k in range(120):
        b, l = next(it)
        ref.append(b[0, : int(l[0, 1])].tolist())
    mine = C.mlx_training_order([len(s) for s in seqs], seed, 120)
    ok = all(seqs[m] == r for m, r in zip(mine, ref))
    print(f"order seed {seed}: match={ok}")

for n, exp in [(269, (544, 68, 3)), (327, (656, 82, 4)), (340, (680, 85, 4))]:
    got = C.plan_iters(n); print(n, got, "OK" if got == exp else "MISMATCH")
import mlx.optimizers as opt
from mlx_lm.tuner.utils import build_schedule
for updates, warm in [(68, 3), (82, 4), (85, 4)]:
    s = build_schedule({"name": "cosine_decay", "arguments": [2e-5, max(1, updates - warm), 0.0], "warmup": warm, "warmup_init": 0.0})
    d = max(abs(float(s(u)) - C.mlx_lr(u, 2e-5, updates, warm)) for u in range(updates + 1))
    print(f"lr schedule updates={updates} warm={warm}: max diff {d:.2e}; lr at updates 0..5 =", [f"{C.mlx_lr(u,2e-5,updates,warm):.3e}" for u in range(6)])
