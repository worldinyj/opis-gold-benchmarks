"""쿼리 청크 attention: 메모리 효율 SDPA가 없는 ROCm Windows 빌드에서 seq² 메모리를 줄인다.

쿼리를 CHUNK개씩 나눠 계산하고, 청크마다 체크포인트를 걸어 역전파 때도 한 청크의 확률 행렬만 존재하게 한다.
전제: 배치 1, 패딩 없는 인과 attention(train_qlora.py의 collator가 그렇게 만든다). 그 외(디코딩 등)는 기본 SDPA로 위임한다.
사용: common.load_4bit_model()이 attn_implementation="chunked_sdpa"를 등록해 쓴다.  환경변수 ATTN_CHUNK(기본 512).
"""
import os

import torch
from torch.utils.checkpoint import checkpoint
from transformers import AttentionInterface
from transformers.integrations.sdpa_attention import repeat_kv, sdpa_attention_forward

CHUNK = int(os.environ.get("ATTN_CHUNK", "512"))


def _block(q, k, v, scale):
    s0 = k.shape[2] - q.shape[2]
    qi = torch.arange(s0, k.shape[2], device=q.device)[:, None]
    ki = torch.arange(k.shape[2], device=q.device)[None, :]
    return torch.nn.functional.scaled_dot_product_attention(q, k, v, attn_mask=(ki <= qi), scale=scale)


def chunked_sdpa_forward(module, query, key, value, attention_mask, dropout=0.0, scaling=None, is_causal=None, **kw):
    L = query.shape[2]
    if L <= CHUNK or key.shape[2] != L or query.shape[0] != 1 or not module.training:
        return sdpa_attention_forward(module, query, key, value, attention_mask, dropout=dropout, scaling=scaling, is_causal=is_causal, **kw)
    n_rep = getattr(module, "num_key_value_groups", 1)
    key, value = repeat_kv(key, n_rep), repeat_kv(value, n_rep)
    outs = []
    for s in range(0, L, CHUNK):
        e = min(s + CHUNK, L)
        outs.append(checkpoint(_block, query[:, :, s:e], key[:, :, :e], value[:, :, :e], scaling, use_reentrant=False))
    out = torch.cat(outs, dim=2)
    return out.transpose(1, 2).contiguous(), None


AttentionInterface.register("chunked_sdpa", chunked_sdpa_forward)
