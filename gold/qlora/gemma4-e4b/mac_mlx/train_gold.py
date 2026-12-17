#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mlx_lm.lora 와 같은 학습 + 로그에 메모리·학습률·정답 tok/s 를 명시적으로 남긴다.

  python train_gold.py -c logs/foo.config.yaml

mlx-lm 0.32 의 TrainUI 는 Peak mem 을 출력하지 않는다. 다만 trainer 가 이미
mx.get_peak_memory() 를 TrainingCallback 으로 넘기므로, 그 값을 [mem] 줄로 찍는다.
시스템 설정(sysctl)은 바꾸지 않는다.
로그의 tok/s 는 정답(마스킹되지 않은) 토큰만 센 값이다. 시간 어림은 estimate_time.py 참고.
"""
from __future__ import annotations

import os
import sys


class TrainingCallback:  # mlx 가 없을 때(박스 테스트)용 얇은 기본형. main() 에서 mlx 버전으로 교체.
    def on_train_loss_report(self, train_info: dict):
        pass

    def on_val_loss_report(self, val_info: dict):
        pass


def _mx():
    import mlx.core as mx
    return mx


def _gb(n: int | float) -> float:
    return float(n) / 1e9


def current_memory_gb() -> tuple[float, float | None]:
    """(peak GB, active GB or None)."""
    mx = _mx()
    peak = _gb(mx.get_peak_memory())
    active = None
    fn = getattr(mx, "get_active_memory", None)
    if callable(fn):
        active = _gb(fn())
    return peak, active


class MemCallback(TrainingCallback):
    def __init__(self, wrapped: TrainingCallback | None = None):
        self.wrapped = wrapped

    def on_train_loss_report(self, train_info: dict):
        peak = train_info.get("peak_memory")
        active = None
        if peak is None:
            try:
                peak, active = current_memory_gb()
            except Exception:
                peak = float("nan")
        else:
            try:
                active = current_memory_gb()[1]
            except Exception:
                active = None
        act = f"  active={active:.2f}GB" if active is not None else ""
        print(
            f"[mem] iter {train_info.get('iteration')}  train_loss={train_info.get('train_loss', float('nan')):.4f}  "
            f"lr={train_info.get('learning_rate', float('nan')):.3e}  "
            f"tok/s={train_info.get('tokens_per_second', float('nan')):.1f} (정답 토큰만)  "
            f"peak_mem={float(peak):.2f}GB{act}",
            flush=True,
        )
        if self.wrapped is not None:
            self.wrapped.on_train_loss_report(train_info)

    def on_val_loss_report(self, val_info: dict):
        try:
            peak, active = current_memory_gb()
        except Exception:
            peak, active = float("nan"), None
        act = f"  active={active:.2f}GB" if active is not None else ""
        print(
            f"[mem] iter {val_info.get('iteration')}  val_loss={val_info.get('val_loss', float('nan')):.4f}  "
            f"val_time={val_info.get('val_time', float('nan')):.1f}s  peak_mem={peak:.2f}GB{act}",
            flush=True,
        )
        if self.wrapped is not None:
            self.wrapped.on_val_loss_report(val_info)


def main(argv=None) -> int:
    # mlx_lm.lora.run() 은 넘겨받은 callback 을 report_to 결과로 덮어쓴다(report_to 가 없으면 None).
    # 그래서 get_reporting_callbacks 를 감싸 우리 콜백을 끼운다.
    import mlx_lm.lora as lora
    from mlx_lm.tuner.callbacks import TrainingCallback as _TC
    global TrainingCallback
    TrainingCallback = _TC  # noqa: F811

    w = float(os.environ.get("GOLD_DECISION_WEIGHT") or 1.0)
    if w != 1.0 or (os.environ.get("GOLD_DECISION_MODE") or "token") == "balanced":
        import decision_loss
        print(decision_loss.install(lora, w, mode=os.environ.get("GOLD_DECISION_MODE") or "token"), flush=True)

    orig = lora.get_reporting_callbacks

    def hooked(*args, **kwargs):
        return MemCallback(orig(*args, **kwargs))

    lora.get_reporting_callbacks = hooked
    if argv is not None:
        sys.argv = [sys.argv[0], *argv]
    lora.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
