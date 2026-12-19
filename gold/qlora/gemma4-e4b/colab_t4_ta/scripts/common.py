"""공통 유틸리티(Gemma 4 E4B판): 모델 로드, compute dtype 강제, T-A 예제 렌더링·토큰화.

EXAONE-3.5판(gold/qlora/exaone3.5-7.8b/colab_t4/scripts/common.py)을 바탕으로, Qwen·EXAONE과 같은 데이터·레시피·채점으로
Gemma 4 E4B를 학습하기 위해 모델 부분만 바꿨다.
  - 종료 토큰 [|endofturn|] → <turn|>, 원격 코드 없음(transformers 내장), 리비전 고정
  - 멀티모달 모델을 텍스트 전용으로 축소, 층별 임베딩(PLE)을 CPU에 두어 T4 메모리 확보(기존 Gemma Colab 실험의 해결책)
  - LoRA 대상을 language_model 층의 7개 projection으로 한정(lora_target_spec)
  - 판정 토큰 ' true'=1847, ' false'=2416(맥 키트와 같음)

scripts/ 아래 스크립트들이 `from common import ...`로 사용한다.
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

END_TOKEN = "<turn|>"
# 기본 모델: Google QAT(q4_0)의 양자화 전 bf16 가중치(맥 mlx-community/gemma-4-E4B-it-qat-4bit의 원본과 같은 가중치,
# 기존 Gemma Colab 실험의 QAT 베이스와 같음). Apache-2.0, gated 아님. 리비전 고정(2026-12-18 확인).
HUB_ID = "google/gemma-4-E4B-it-qat-q4_0-unquantized"
MODEL_REVISION = "476025a01dbf99361c062bbeca3d6a76bb4c4566"
DEFAULT_BASE = os.environ.get("BASE_MODEL") or HUB_ID
# T-A 정답 JSON은 항상 이 접두로 시작한다(키 순서 고정). 바로 다음 토큰이 판정(true/false) 토큰이다.
DECISION_PREFIX = '{"vulnerable":'
# LoRA 대상: 언어 모델 층의 attention(q/k/v/o_proj)과 MLP(gate/up/down_proj) 7개 projection(Qwen과 같은 이름).
# Gemma 4는 비전·오디오 타워에도 같은 이름이 있어, lora_target_spec()이 language_model 층으로 한정하는 정규식을 만든다.
DEFAULT_TARGETS = "q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj"


def lora_target_spec(names):
    """PEFT target_modules에 넘길 정규식: language_model.layers.N 아래의 해당 이름 모듈만."""
    alt = "|".join(sorted(set(names)))
    return rf".*language_model\.layers\.\d+\..*\.({alt})$"


def _attn_impl():
    """attention 구현을 하위 설정별로 준다. 언어 모델은 SDPA(ATTN=eager로 바꿀 수 있음, 디버깅용).
    Gemma 4 오디오 모델은 SDPA를 지원하지 않아 하나의 문자열로 "sdpa"를 주면 로드가 실패한다 → eager.
    (오디오·비전 타워는 로드 직후 지우므로 계산에는 쓰이지 않는다.)"""
    return {"text_config": os.environ.get("ATTN", "sdpa"), "vision_config": "eager", "audio_config": "eager"}


def hub_kwargs(base):
    """from_pretrained 공통 인자: 허브 원본이면 리비전 고정(Gemma 4는 transformers 내장 코드라 원격 코드 불필요)."""
    return {"revision": MODEL_REVISION} if base == HUB_ID else {}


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


def load_4bit_model(base: str, embed_on_cpu=None):
    """Gemma 4 E4B를 4-bit(NF4)로 GPU 0에 로드하고 텍스트 전용으로 줄인다.

    - Gemma 4는 멀티모달 모델(Gemma4ForConditionalGeneration)이라 AutoModelForImageTextToText로 읽은 뒤
      비전·오디오 타워와 멀티모달 투영을 지운다(텍스트 입력만 쓰므로 결과는 같고 약 0.9GB 절약).
    - 층별 임베딩 표 embed_tokens_per_layer(PLE, fp16 약 5.25GB)는 VRAM이 20GB 미만이면 CPU에 두고 조회 결과만
      GPU로 옮긴다(기존 Gemma Colab 실험 I4 해결책과 같음). embed_on_cpu=True/False로 강제할 수 있다.
    - 허브 원본은 bf16 15.9GB. 4bit 사본을 Drive에 두면 PLE 때문에 약 10GB라 무료 Drive에 부담이 커서,
      매 세션 허브에서 받아(로컬 HF_HOME) 즉석 양자화한다.
    - prepare_model_for_kbit_training은 쓰지 않는다(PLE를 fp32 10.5GB로 바꿔 T4에서 OOM, 기존 실험 I4).
    """
    import torch
    from transformers import AutoConfig, AutoModelForImageTextToText, BitsAndBytesConfig

    cfg = AutoConfig.from_pretrained(base, **hub_kwargs(base))
    kwargs = {
        **hub_kwargs(base),
        "device_map": {"": 0},
        "attn_implementation": _attn_impl(),
        _dtype_kwarg(): torch.float16,
        # transformers 5.x는 기본으로 허브의 사전 컴파일 커널을 내려받아 적용한다. 검토되지 않은 외부 바이너리라 끈다.
        "use_kernels": False,
    }
    if getattr(cfg, "quantization_config", None) is None:
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
    model = AutoModelForImageTextToText.from_pretrained(base, **kwargs)
    drop_multimodal(model)
    force_compute_dtype(model, torch.float16)
    if embed_on_cpu is None:
        embed_on_cpu = torch.cuda.get_device_properties(0).total_memory < 20 * 2**30
    if embed_on_cpu:
        offload_ple_to_cpu(model)
    import gc
    gc.collect()
    torch.cuda.empty_cache()
    print(f"[mem] 로드 후 GPU 할당 {torch.cuda.memory_allocated() / 2**30:.2f}GB")
    return model


def _inner(model):
    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    return base.model if hasattr(base, "model") else base


def drop_multimodal(model):
    inner = _inner(model)
    dropped = [n for n in ("vision_tower", "audio_tower", "embed_vision", "embed_audio") if getattr(inner, n, None) is not None]
    for n in dropped:
        setattr(inner, n, None)
    print(f"[mem] 텍스트 전용: 제거한 모듈 {dropped}")


def offload_ple_to_cpu(model):
    """embed_tokens_per_layer를 CPU로 옮기고, 입력 id를 CPU에서 조회한 뒤 결과만 원래 장치로 돌려보내는 훅을 단다.
    학습하지 않는 표(동결)라 값은 같고 속도 영향은 작다."""
    import torch

    inner = _inner(model)
    lm = getattr(inner, "language_model", inner)
    emb = getattr(lm, "embed_tokens_per_layer", None)
    if emb is None:
        print("[mem] embed_tokens_per_layer 없음: CPU 이동 생략")
        return
    target = lm.embed_tokens.weight.device
    emb.to("cpu")
    # 고정: 이후 model.to(cuda)(Trainer/accelerate의 prepare_model 등)가 이 표를 GPU로 되돌리지 못하게 한다.
    # Colab 스모크에서 accelerate가 모델 전체를 .to(cuda) 하면서 표만 GPU로 돌아가 장치 불일치가 났다.
    emb._apply = lambda fn, recurse=True: emb
    state = {"dev": target}

    def pre_hook(m, args, kwargs):
        dev = m.weight.device
        for v in list(args) + list(kwargs.values()):
            if torch.is_tensor(v):
                state["dev"] = v.device   # 결과는 입력이 있던 장치로 돌려준다
                break
        args = tuple(a.to(dev) if torch.is_tensor(a) else a for a in args)
        kwargs = {k: (v.to(dev) if torch.is_tensor(v) else v) for k, v in kwargs.items()}
        return args, kwargs

    def post_hook(_m, _args, out):
        return out.to(state["dev"])

    emb.register_forward_pre_hook(pre_hook, with_kwargs=True)
    emb.register_forward_hook(post_hook)
    torch.cuda.empty_cache()
    print(f"[mem] embed_tokens_per_layer {emb.weight.numel() * emb.weight.element_size() / 2**30:.2f}GB를 CPU에 둠")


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

    - logits_to_keep=C+1: 마지막 C+1개 위치의 로짓만 만든다. 프롬프트 약 3,000토큰 × 어휘 262,144의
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
        raise RuntimeError(f"토크나이저에 {END_TOKEN} 토큰이 없습니다. Gemma 4 계열 모델이 맞는지 확인하세요.")
    if len(tok(END_TOKEN, add_special_tokens=False).input_ids) != 1:
        raise RuntimeError(f"{END_TOKEN}이 토큰 1개로 인코딩되지 않습니다(특수 토큰 등록 확인).")


def render_prompt(tok, messages):
    """마지막 assistant 이전까지를 채팅 템플릿으로 렌더링 + 생성 프롬프트.

    Gemma 4 형식: <bos><|turn>system\n…<turn|>\n<|turn>user\n…<turn|>\n<|turn>model\n
    (템플릿 문자열에 <bos>가 들어 있으므로 add_special_tokens=False로 토큰화해야 BOS가 한 번만 붙는다.)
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
      - completion = 정답 JSON + <turn|>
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
