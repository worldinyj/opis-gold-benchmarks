"""공통 유틸리티(EXAONE-3.5-7.8B-Instruct판): 모델 로드, compute dtype 강제, T-A 예제 렌더링·토큰화.

Qwen3-8B판(gold/qlora/qwen3-8b/colab_t4/scripts/common.py)에서 바꾼 점
  - 종료 토큰 <|im_end|> → [|endofturn|], enable_thinking 인자 제거(EXAONE 3.5는 추론 모드 없음)
  - 모델 코드가 허브에 있어 trust_remote_code=True, 대신 리비전을 고정(MODEL_REVISION)
  - Windows ROCm 우회(BNB_ROCM_VERSION, chunked attention) 제거: Colab T4(CUDA) 전용, 기본 SDPA

scripts/ 아래 스크립트들이 `from common import ...`로 사용한다.
(python scripts/xxx.py 로 실행하면 scripts/ 가 sys.path에 자동 포함된다.)
"""
import os

def _stub_dtensor():
    """torch.distributed가 없는 빌드(Windows ROCm nightly)에서 Trainer가 DTensor를 import하다 죽는 것을 막는다.

    Trainer는 isinstance 검사에만 쓰므로, 단일 GPU에서는 빈 클래스로 대체해도 결과가 같다(항상 False).
    """
    try:
        import torch
    except ImportError:  # 순수 함수 테스트는 torch 없이도 돈다
        return
    if torch.distributed.is_available():
        return
    import sys
    import types

    mod = types.ModuleType("torch.distributed.tensor")
    mod.DTensor = type("DTensor", (), {})
    sys.modules["torch.distributed.tensor"] = mod
    torch.distributed.tensor = mod


_stub_dtensor()  # Colab(CUDA)에서는 torch.distributed가 있어 아무것도 하지 않는다

END_TOKEN = "[|endofturn|]"
DEFAULT_BASE = os.environ.get("BASE_MODEL") or "LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct"
# 허브 원본의 커밋(2026-12-18 확인). trust_remote_code로 실행되는 modeling_exaone.py를 이 판으로 고정한다.
# 로컬 경로(사전 양자화본)를 BASE_MODEL로 줄 때는 리비전을 쓰지 않는다.
HUB_ID = "LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct"
MODEL_REVISION = "553ea250b9a5317231459279d5847d6cf955b9aa"
# T-A 정답 JSON은 항상 이 접두로 시작한다(키 순서 고정). 바로 다음 토큰이 판정(true/false) 토큰이다.
DECISION_PREFIX = '{"vulnerable":'
# LoRA 대상: EXAONE 3.5의 attention(q/k/v/out_proj)과 MLP(c_fc_0=gate, c_fc_1=up, c_proj=down) 7개 projection.
# Qwen 기본값(o_proj, gate_proj, up_proj, down_proj)은 EXAONE에 없는 이름이라 그대로 쓰면 attention 일부만 학습된다.
DEFAULT_TARGETS = "q_proj,k_proj,v_proj,out_proj,c_fc_0,c_fc_1,c_proj"


def _attn_impl():
    """기본 SDPA. ATTN=eager 로 바꿀 수 있다(디버깅용)."""
    return os.environ.get("ATTN", "sdpa")


def hub_kwargs(base):
    """from_pretrained 공통 인자: 원격 코드 허용 + 허브 원본이면 리비전 고정."""
    kw = {"trust_remote_code": True}
    if base == HUB_ID:
        kw["revision"] = MODEL_REVISION
    return kw


def patch_exaone_classes(base):
    """EXAONE 원격 코드(리비전 553ea250)의 빠진 부분을 보정한다. 모델을 만들기 전에 부른다.

    - ExaoneModel은 입력 임베딩을 `wte`라는 이름으로 두는데 get_input_embeddings를 정의하지 않아,
      transformers 5.x의 자동 처리(기본 이름 embed_tokens)가 NotImplementedError를 낸다.
      → enable_input_require_grads()(QLoRA + 그래디언트 체크포인팅)와 임베딩 CPU 이동이 실패한다.
      transformers가 제공하는 `_input_embed_layer` 클래스 속성으로 `wte`를 가리키게 한다(가중치·연산은 그대로).
    """
    from transformers.dynamic_module_utils import get_class_from_dynamic_module

    kw = {"revision": MODEL_REVISION} if base == HUB_ID else {}
    cls = get_class_from_dynamic_module("modeling_exaone.ExaoneModel", base, **kw)
    cls._input_embed_layer = "wte"
    return cls


def load_tokenizer(base):
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(base, **hub_kwargs(base))


def env(name, default, cast=str):
    v = os.environ.get(name)
    return cast(v) if v not in (None, "") else default


# ---------------------------------------------------------------------------
# 모델 로드
# ---------------------------------------------------------------------------
def _dtype_kwarg():
    """transformers 4.56+는 `dtype=`, 이전 버전은 `torch_dtype=`."""
    import transformers
    from packaging import version

    if version.parse(transformers.__version__) >= version.parse("4.56.0"):
        return "dtype"
    return "torch_dtype"


def load_4bit_model(base: str, embed_on_cpu: bool = False):
    """4-bit 모델을 GPU 0에 로드한다.

    - 사전 양자화 모델(config에 quantization_config 존재)에는 BitsAndBytesConfig를 넘기지 않는다.
      넘겨도 transformers는 bnb 설정을 병합하지 않고 저장된 설정을 그대로 쓰기 때문이다.
      compute dtype은 로드 후 force_compute_dtype()로 강제한다.
    - 원본(fp16/bf16) 모델이면 NF4로 즉석 양자화한다.
    - embed_on_cpu=True: 입력 임베딩(EXAONE 7.8B는 약 0.78GB)을 CPU로 옮겨 VRAM을 확보한다(실험적).
    - 허브 원본은 fp32 저장(31GB)이라 매 세션 받기 무겁다 → scripts/prequantize.py로 4bit 사본을 Drive에 만들어 쓴다.
    """
    import torch
    from transformers import AutoConfig, AutoModelForCausalLM, BitsAndBytesConfig

    cfg = AutoConfig.from_pretrained(base, **hub_kwargs(base))
    kwargs = {
        **hub_kwargs(base),
        "device_map": {"": 0},
        "attn_implementation": _attn_impl(),
        _dtype_kwarg(): torch.float16,
        # transformers 5.x는 기본으로 허브의 사전 컴파일 커널(liger 등)을 내려받아 적용한다.
        # 검토되지 않은 외부 바이너리 실행이라 끈다(Qwen판과 같음).
        "use_kernels": False,
    }
    if getattr(cfg, "quantization_config", None) is None:
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
    patch_exaone_classes(base)
    model = AutoModelForCausalLM.from_pretrained(base, **kwargs)
    force_compute_dtype(model, torch.float16)
    if embed_on_cpu:
        offload_input_embeddings(model)
    return model


def force_compute_dtype(model, dtype):
    """모든 bnb Linear4bit의 compute dtype을 강제한다.

    사전 양자화본에 bnb_4bit_compute_dtype=bfloat16이 저장되어 있어도 T4는 bf16을 지원하지 않으므로 fp16으로 맞춘다.
    """
    import bitsandbytes as bnb

    qc = getattr(model.config, "quantization_config", None)
    if isinstance(qc, dict):
        stored = qc.get("bnb_4bit_compute_dtype")
    else:
        stored = getattr(qc, "bnb_4bit_compute_dtype", None)

    n = 0
    for m in model.modules():
        if isinstance(m, bnb.nn.Linear4bit):
            m.compute_dtype = dtype
            n += 1
    if n == 0:
        raise RuntimeError("Linear4bit 모듈이 없습니다. 4-bit 로드가 되지 않았습니다.")
    print(f"[compute_dtype] 저장된 설정={stored} -> Linear4bit {n}개를 {dtype}로 강제")
    return n


def offload_input_embeddings(model):
    """입력 임베딩을 CPU로 옮기고, 입력은 CPU로·출력은 GPU로 옮기는 훅을 단다.

    EXAONE-3.5-7.8B는 임베딩(transformer.wte)과 lm_head가 분리(tie=False)되어 있어 임베딩만 옮겨도 약 0.78GB를 아낀다.
    임베딩은 동결되어 있고 조회 연산뿐이라 속도 영향이 작다. lm_head는 GPU에 둔다.
    주의: attention_mask가 없는 배치 1 학습을 전제로 한다(train_qlora.py의 collator가 그렇게 만든다).
    """
    import torch

    emb = model.get_input_embeddings()
    gpu = model.get_output_embeddings().weight.device
    emb.to("cpu")

    def pre_hook(_m, args):
        return tuple(a.to("cpu") if torch.is_tensor(a) else a for a in args)

    def post_hook(_m, _args, out):
        return out.to(gpu)

    emb.register_forward_pre_hook(pre_hook)
    emb.register_forward_hook(post_hook)
    torch.cuda.empty_cache()
    print(f"[embed] 입력 임베딩 {emb.weight.numel() * emb.weight.element_size() / 2**30:.2f}GB를 CPU로 이동")


def ensure_trainable_fp32(model):
    """학습 파라미터(LoRA)는 fp32여야 fp16 AMP(GradScaler)가 동작한다.

    PEFT 0.12+는 기본(autocast_adapter_dtype=True)으로 fp32 어댑터를 만들지만,
    버전 차이에 대비해 확인 후 필요 시 캐스팅한다.
    """
    import torch

    cast = 0
    for p in model.parameters():
        if p.requires_grad and p.dtype != torch.float32:
            p.data = p.data.float()
            cast += 1
    if cast:
        print(f"[lora] 학습 파라미터 {cast}개를 fp32로 캐스팅")


def completion_loss(model, input_ids, completion_len, token_weights):
    """completion 위치의 로짓만 계산해 가중 교차엔트로피를 구한다(배치 1).

    - logits_to_keep=C+1: 마지막 C+1개 위치의 로짓만 만든다. 프롬프트 약 2,500토큰 × 어휘 102,400의
      전체 로짓(fp32 약 1.5GB+)을 만들지 않아 seq 3,072에서도 로짓 메모리가 수십 MB로 줄어든다.
    - 위치 L-C-1의 로짓이 첫 completion 토큰(위치 L-C)을 예측하므로 logits[:, :-1] ↔ input_ids[:, -C:].
    - token_weights: [1, C]. 판정 토큰에 큰 가중을 준다(train_qlora.py의 DECISION_WEIGHT).
    반환: (가중 평균 손실, 토큰별 ce [1, C])
    """
    import torch.nn.functional as F

    C = int(completion_len)
    out = model(input_ids=input_ids, logits_to_keep=C + 1, use_cache=False)
    logits = out.logits[:, :-1, :].float()
    targets = input_ids[:, -C:]
    ce = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1), reduction="none").view(1, C)
    w = token_weights.to(ce.dtype)
    return (ce * w).sum() / w.sum(), ce


# ---------------------------------------------------------------------------
# 렌더링·토큰화 (build_dataset.py / train_qlora.py / eval_pweak.py 가 공유)
# ---------------------------------------------------------------------------
def check_tokenizer(tok):
    if END_TOKEN not in tok.get_vocab():
        raise RuntimeError(f"토크나이저에 {END_TOKEN} 토큰이 없습니다. EXAONE 계열 모델이 맞는지 확인하세요.")
    if len(tok(END_TOKEN, add_special_tokens=False).input_ids) != 1:
        raise RuntimeError(f"{END_TOKEN}이 토큰 1개로 인코딩되지 않습니다(특수 토큰 등록 확인).")


def render_prompt(tok, messages):
    """마지막 assistant 이전까지를 채팅 템플릿으로 렌더링 + 생성 프롬프트.

    EXAONE 3.5 형식: [|system|]…[|endofturn|]\n[|user|]…\n[|assistant|]
    (토크나이저가 BOS를 붙이지 않으므로 add_special_tokens=False로 토큰화해도 추론과 같다.)
    """
    return tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True)


def decision_token_ids(tok):
    """(true 토큰 id, false 토큰 id). 접두 '{"vulnerable":' 뒤에 오는 토큰을 실제 토큰화로 확인한다."""
    ids = {}
    base = tok(DECISION_PREFIX, add_special_tokens=False).input_ids
    for word in ("true", "false"):
        full = tok(f"{DECISION_PREFIX} {word}", add_special_tokens=False).input_ids
        if full[: len(base)] != base or len(full) != len(base) + 1:
            raise RuntimeError(
                f"토크나이저가 '{DECISION_PREFIX} {word}'를 [접두 + 판정 토큰 1개]로 나누지 않습니다: {full}"
            )
        ids[word] = full[-1]
    return ids["true"], ids["false"]


def tokenize_example(tok, messages):
    """T-A 예제를 학습용 토큰으로 만든다.

    반환: dict(input_ids, completion_len, decision_index)
      - prompt와 completion을 따로 토큰화해 이어 붙인다(추론 시 프롬프트 토큰화와 일치).
      - completion = 정답 JSON + [|endofturn|]
      - decision_index: completion 안에서 판정 토큰의 위치(없으면 -1)
    """
    prompt_ids = tok(render_prompt(tok, messages), add_special_tokens=False).input_ids
    answer = messages[-1]["content"]
    comp_ids = tok(answer + END_TOKEN, add_special_tokens=False).input_ids

    decision_index = -1
    if answer.startswith(DECISION_PREFIX):
        pre = tok(DECISION_PREFIX, add_special_tokens=False).input_ids
        if comp_ids[: len(pre)] == pre:
            decision_index = len(pre)
    return {
        "input_ids": prompt_ids + comp_ids,
        "completion_len": len(comp_ids),
        "decision_index": decision_index,
    }
