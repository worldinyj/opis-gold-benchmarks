"""G1a / G1b 환경 검증.

사용: python scripts/verify_env.py
  G1a: PyTorch ROCm이 RX 6600M을 인식하고 fp16 행렬곱·SDPA가 정상인지
  G1b: bitsandbytes 4-bit forward/backward가 정상인지
"""
import os
import sys
import time

# bnb Windows ROCm 휠 기본 선택(rocm72)은 gfx1032에서 실패 → 714 지정 (common.py 참고)
os.environ.setdefault("BNB_ROCM_VERSION", "714")

import torch


def bench_matmul(dtype, n=4096, iters=20):
    a = torch.randn(n, n, device="cuda", dtype=dtype)
    b = torch.randn(n, n, device="cuda", dtype=dtype)
    (a @ b)
    torch.cuda.synchronize()
    t = time.time()
    for _ in range(iters):
        c = a @ b
    torch.cuda.synchronize()
    dt = time.time() - t
    tflops = 2 * n**3 * iters / dt / 1e12
    return tflops, torch.isnan(c).any().item()


def g1a():
    print("torch:", torch.__version__, "| hip:", torch.version.hip)
    print("cuda_available:", torch.cuda.is_available(), "| device_count:", torch.cuda.device_count())
    if not torch.cuda.is_available():
        print("G1a FAIL: GPU 미인식. 드라이버(>=26.1.1) / nightly 인덱스(gfx103X) / 가시 장치를 확인하세요.")
        return False
    for i in range(torch.cuda.device_count()):
        p = torch.cuda.get_device_properties(i)
        print(f"  [{i}] {p.name} | arch: {getattr(p, 'gcnArchName', '?')} | VRAM GB: {p.total_memory / 2**30:.2f}")
    free, total = torch.cuda.mem_get_info()
    print(f"  mem_get_info: free {free / 2**30:.2f} / total {total / 2**30:.2f} GB")

    fp16_tf, fp16_nan = bench_matmul(torch.float16)
    print(f"fp16 matmul: {fp16_tf:.2f} TFLOPS | nan: {fp16_nan}")
    try:
        bf16_tf, _ = bench_matmul(torch.bfloat16)
        print(f"bf16 matmul: {bf16_tf:.2f} TFLOPS (fp16 대비 {bf16_tf / fp16_tf:.2f}x)")
    except Exception as e:  # noqa: BLE001
        print("bf16 matmul 실패:", e)

    q = torch.randn(1, 8, 512, 64, device="cuda", dtype=torch.float16)
    o = torch.nn.functional.scaled_dot_product_attention(q, q, q, is_causal=True)
    torch.cuda.synchronize()
    print("sdpa ok:", tuple(o.shape), "| nan:", torch.isnan(o).any().item())

    ok = not fp16_nan and not torch.isnan(o).any().item()
    print("G1a", "PASS" if ok else "FAIL")
    return ok


def g1b():
    try:
        import bitsandbytes as bnb

        print("bitsandbytes:", bnb.__version__)
        lin = bnb.nn.Linear4bit(1024, 1024, compute_dtype=torch.float16, quant_type="nf4").cuda()
        x = torch.randn(2, 1024, device="cuda", dtype=torch.float16, requires_grad=True)
        y = lin(x)
        y.float().sum().backward()  # QLoRA는 4-bit 층을 통과하는 입력 그래디언트가 필요
        torch.cuda.synchronize()
        bad = torch.isnan(y).any().item() or torch.isnan(x.grad).any().item()
        print("bnb 4bit forward/backward:", tuple(y.shape), "| nan:", bad)

        p = torch.nn.Parameter(torch.randn(4096, device="cuda"))
        opt = bnb.optim.AdamW8bit([p], lr=1e-3)
        p.grad = torch.randn_like(p)
        opt.step()
        print("bnb AdamW8bit step ok")
        ok = not bad
    except Exception as e:  # noqa: BLE001
        print("G1b 오류:", type(e).__name__, e)
        print("→ `python -m bitsandbytes` 진단, BNB_ROCM_VERSION 지정, 소스 빌드(gfx1032) 순으로 시도")
        ok = False
    print("G1b", "PASS" if ok else "FAIL")
    print("※ G1b 최종 통과는 4-bit 모델 로드 + 짧은 생성까지 확인해야 합니다(bench_qlora.py 2-1 단계).")
    return ok


if __name__ == "__main__":
    a = g1a()
    b = g1b() if a else False
    sys.exit(0 if (a and b) else 1)
