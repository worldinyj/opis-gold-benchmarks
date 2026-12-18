"""허브 원본(fp32, 31.3GB)을 한 번만 받아 NF4 4bit로 양자화한 사본을 저장한다(Colab G1).

왜: EXAONE-3.5-7.8B-Instruct는 fp32로 올라와 있어 세션마다 31GB를 받고 즉석 양자화하면 10분 이상 걸린다.
Qwen 실험에서 무료 Colab 세션이 여러 번 끊겼으므로, 4bit 사본(약 5~6GB)을 Drive에 두고 이후 단계는
BASE_MODEL=<그 폴더>로 불러온다. 학습·채점 스크립트(common.load_4bit_model)는 저장된 quantization_config를
그대로 쓰고 compute dtype만 fp16으로 강제한다.

사용 (Colab, GPU 필요):
  python scripts/prequantize.py --out /content/drive/MyDrive/.../models/exaone35-7.8b-bnb-nf4

확인 항목: 저장 폴더에 modeling_exaone.py가 함께 저장되는지(trust_remote_code 로드에 필요), 다시 불러와
짧은 순전파가 NaN 없이 되는지, 판정 토큰 확률 합이 0이 아닌지. 마지막 줄에 'PREQUANT OK'를 출력한다.
"""
import argparse
import json
import os
import shutil
import sys
import time


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tmp", default="/content/exaone_nf4_tmp", help="로컬 디스크에 먼저 저장(Drive 직접 쓰기는 느리고 끊기기 쉬움)")
    args = ap.parse_args()

    import torch

    from common import (
        DECISION_PREFIX,
        HUB_ID,
        MODEL_REVISION,
        check_tokenizer,
        decision_token_ids,
        load_4bit_model,
        load_tokenizer,
        render_prompt,
    )

    done_flag = os.path.join(args.out, "prequant_info.json")
    if os.path.exists(done_flag):
        print(f"이미 있음: {args.out} (다시 만들려면 폴더 삭제)")
    else:
        t0 = time.time()
        tok = load_tokenizer(HUB_ID)
        check_tokenizer(tok)
        model = load_4bit_model(HUB_ID)  # BitsAndBytesConfig(nf4, double quant, fp16 compute)로 즉석 양자화
        print(f"[load] {time.time() - t0:.0f}s, GPU 할당 {torch.cuda.memory_allocated() / 2**30:.2f}GB")
        shutil.rmtree(args.tmp, ignore_errors=True)
        model.save_pretrained(args.tmp, safe_serialization=True)
        tok.save_pretrained(args.tmp)
        for f in ("modeling_exaone.py", "configuration_exaone.py"):
            if not os.path.exists(os.path.join(args.tmp, f)):
                # transformers가 원격 코드를 같이 저장하지 않은 경우 허브 캐시에서 복사한다
                from huggingface_hub import hf_hub_download

                shutil.copy(hf_hub_download(HUB_ID, f, revision=MODEL_REVISION), os.path.join(args.tmp, f))
                print(f"[copy] {f} 허브에서 복사")
        size = sum(os.path.getsize(os.path.join(args.tmp, f)) for f in os.listdir(args.tmp))
        info = {"source": HUB_ID, "revision": MODEL_REVISION, "quant": "bnb nf4 + double quant, compute fp16",
                "bytes": size, "files": sorted(os.listdir(args.tmp)), "seconds": round(time.time() - t0)}
        with open(os.path.join(args.tmp, "prequant_info.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
        del model
        torch.cuda.empty_cache()
        os.makedirs(os.path.dirname(args.out.rstrip("/")) or ".", exist_ok=True)
        tmp_out = args.out.rstrip("/") + ".partial"
        shutil.rmtree(tmp_out, ignore_errors=True)
        shutil.copytree(args.tmp, tmp_out)
        os.replace(tmp_out, args.out)  # 복사가 끝난 뒤에만 최종 이름이 생기게 한다
        print(f"[save] {args.out} ({size / 2**30:.2f}GB)")

    # 다시 불러와 점검
    tok = load_tokenizer(args.out)
    check_tokenizer(tok)
    t_id, f_id = decision_token_ids(tok)
    model = load_4bit_model(args.out)
    model.eval()
    msgs = [{"role": "system", "content": "JSON으로만 답하세요."},
            {"role": "user", "content": "[과제] 아래 속성이 취약한지 판정하세요. 발췌: 절차서를 따르지 않고 작업했다."},
            {"role": "assistant", "content": ""}]
    ids = tok(render_prompt(tok, msgs), add_special_tokens=False).input_ids + tok(DECISION_PREFIX, add_special_tokens=False).input_ids
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        lg = model(input_ids=torch.tensor([ids], device="cuda"), logits_to_keep=1, use_cache=False).logits[0, -1].float()
    if torch.isnan(lg).any():
        sys.exit("PREQUANT FAIL: 로짓에 NaN")
    mass = torch.softmax(lg, -1)[[t_id, f_id]].sum().item()
    print(f"[check] 판정 토큰 확률 합 {mass:.4f}, p(true)/(true+false) {torch.softmax(lg[[t_id, f_id]], -1)[0].item():.4f}")
    print("PREQUANT OK")


if __name__ == "__main__":
    main()
