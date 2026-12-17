r"""큐 결과를 docs/진행현황_및_결과기록.md §7 에 누적 기록한다(덧붙이기 전용).

사용: python scripts/record_queue.py <큐 실행기 PID>
  C:\ft\queue\status.log 를 30초마다 읽어 새 '완료/실패' 단계를 기록한다. 기록한 줄은 recorded.txt 에 남겨 중복을 막는다.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "진행현황_및_결과기록.md"
QUEUE = Path(r"C:\ft\queue")
SEEN = QUEUE / "recorded.txt"
KEY = re.compile(r"seq=\d+|분 steps=|OOM|\[data\]|\[resume\]|train_runtime|'loss'|예제/|정답셋 커밋|^(name|base|checkpoint-\d+|final_adapter)\s+[\d.]|Error|Traceback|완료")


def summary(stage):
    log = QUEUE / f"{stage}.log"
    if not log.exists():
        return ["(로그 없음)"]
    lines = [l.rstrip() for l in log.read_text(encoding="utf-8", errors="replace").splitlines() if KEY.search(l)]
    if len(lines) > 16:  # 긴 로그는 앞 4줄과 뒤 12줄만
        lines = lines[:4] + ["..."] + lines[-12:]
    return [l[:200] for l in lines] or ["(요약할 줄 없음)"]


def append(text):
    with open(DOC, "a", encoding="utf-8", newline="") as f:
        f.write(text)


def alive(pid):
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True).stdout
    return str(pid).encode() in out


def main():
    pid = int(sys.argv[1])
    while True:
        running = alive(pid)
        seen = SEEN.read_text(encoding="utf-8").splitlines() if SEEN.exists() else []
        status = QUEUE / "status.log"
        finished = False
        for line in status.read_text(encoding="utf-8").splitlines() if status.exists() else []:
            m = re.match(r"(\S+ \S+) \[(\w+)\] (완료|실패)", line)
            if m and line not in seen:
                when, stage, result = m.groups()
                body = "\n".join(summary(stage))
                append(f"\n### {when} · {stage} · {'✅ 완료' if result == '완료' else '❌ 실패'}\n\n```text\n{body}\n```\n")
                with open(SEEN, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            if "큐 전체 완료" in line or "실패" in line:
                finished = True
        if finished:
            break
        if not running:
            append("\n> ⚠️ 큐 실행기가 완료 표시 없이 종료됨(충돌·재부팅 가능성). `C:\\ft\\queue\\status.log` 확인.\n")
            break
        time.sleep(30)


if __name__ == "__main__":
    main()
