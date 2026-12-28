#!/usr/bin/env python3
import json, re, subprocess, sys
from datetime import datetime, timedelta, timezone

LOOKUP_WINDOW = timedelta(minutes=6)
BUDGET_CHARS = 32_000  # ponytail: Typesafe jev 입력 한도(32K 토큰)에 맞춘 판정 입력 총량, 글자를 토큰 하나로 센다. 최신 항목부터 통째로 채우고 넘치는 옛 항목은 버린다
URL_RE = re.compile(r"https?://[^\s'\"<>)]+")

PROMPT = """너는 Claude Code 의 Stop 판정자다. 아래 transcript 와 hook 입력을 읽고, 이 턴의 끝에 사용자 입력 없이 지금 실행할 수 있는데 실행하지 않은 일을 찾는다. assistant 의 자기 보고("다 됐다", "나중에 하겠다")는 믿지 말고 사용자의 지시와 도구 호출·결과로 대조한다.

남은 일로 세지 않는 것:
1. 사용자의 결정을 기다리는 건. 결과가 갈리는데 코드·문서·앞선 지시로 정할 수 없어 사용자에게 물은 질문이다. assistant 가 그 결정을 사용자에게 실제로 요청했어야 한다. 요청하지 않고 "사용자 결정으로 남긴다"고 적기만 한 일은 남은 일로 센다.
2. 승인이 필요한 작업. 병합·destructive·비가역·외부 게시, 그리고 사용자 지시나 CLAUDE.md 가 승인 대상으로 정한 일이다.
3. background_tasks 중 실행 중인 항목이나 session_crons 의 예약 항목이 이미 맡고 있는 일.
4. 이미 끝난 일. 도구 호출·결과가 완료를 뒷받침한다.
5. 사용자 요청에서 나오지 않은 일. 검증·조사·확인을 새로 지어내지 않는다. 다만 assistant 가 답변에서 할 일로 제시했고 사용자 입력 없이 실행할 수 있는 일은 요청에서 나온 일로 본다.

조건부 계획: 마지막 assistant 메시지가 "결과가 오면 X", "N분 뒤 X"로 끝나는데 그 조건을 다시 깨울 장치(실행 중인 background_tasks, session_crons)가 없으면, X 를 남은 일로 센다.

transcript 는 최근 항목부터 총량 안에서 통째로 넘긴다. 앞쪽 옛 항목이 빠졌거나, 한 항목이 총량보다 커서 가운데가 " … " 로 생략됐을 수 있다. 빠진 것은 실제 출력이 잘린 근거가 아니다. 넘겨받지 못한 부분을 다시 실행해 보라는 일은 남은 일로 세지 않는다.

남은 일이 URL 을 읽기만 하는 조회(WebFetch, curl·gh api 같은 GET)면 lookup_url 에 그 URL 을 그대로 적고, 아니면 null 로 둔다.

JSON 하나만 출력한다: {"remaining":[{"task":"무엇을, 어떤 파일·명령·대상에","lookup_url":null}]}
남은 일이 없으면 remaining 은 빈 배열이다.
"""


def clip(s, n):
    if n <= 0:
        return ""
    if len(s) <= n:
        return s
    marker = " … "
    if n <= len(marker):
        return s[:n]
    head = (n - len(marker)) // 2
    tail = n - len(marker) - head
    return s[:head] + marker + s[-tail:]



def fit(lines, budget):
    kept = []
    for line in reversed(lines):
        if budget <= 0:
            break
        if len(line) > budget:
            if not kept:
                kept.append(clip(line, budget))
            break
        kept.append(line)
        budget -= len(line) + 1
    return kept[::-1]


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def active_branch(rows):
    by_uuid = {d["uuid"]: d for d in rows if d.get("uuid")}
    tip = next((d for d in reversed(rows) if d.get("uuid") and not d.get("isSidechain")), None)
    if tip is None:
        return rows
    branch = []
    while tip is not None:
        branch.append(tip)
        tip = by_uuid.get(tip.get("parentUuid"))
    return branch[::-1]


def read_transcript(path):
    lines, lookups = [], []
    try:
        rows = active_branch([json.loads(l) for l in open(path)])
    except (OSError, TypeError):
        return lines, lookups
    pending_fetch = {}
    for d in rows:
        att = d.get("attachment") or {}
        if d.get("type") == "attachment" and att.get("type") == "queued_command" and not d.get("isSidechain"):
            lines.append(f"[{att.get('timestamp', d.get('timestamp', ''))} user] {att.get('prompt', '')}")
            continue
        if d.get("type") not in ("user", "assistant") or d.get("isSidechain"):
            continue
        ts = d.get("timestamp", "")
        content = (d.get("message") or {}).get("content")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        for c in content or []:
            t = c.get("type")
            if t == "text":
                if d["type"] == "user" and c["text"].startswith("Stop hook feedback:"):
                    continue
                lines.append(f"[{ts} {d['type']}] {c['text']}")
            elif t == "tool_use":
                inp = c.get("input") or {}
                lines.append(f"[{ts} tool_use {c.get('name')}] {json.dumps(inp, ensure_ascii=False)}")
                if c.get("name") == "WebFetch" and inp.get("url") and c.get("id"):
                    pending_fetch[c["id"]] = inp["url"]
                elif c.get("name") == "Bash" and re.search(r"\b(curl|wget|gh api)\b", inp.get("command", "")):
                    lookups += [(ts, u) for u in URL_RE.findall(inp["command"])]
            elif t == "tool_result":
                url = pending_fetch.pop(c.get("tool_use_id"), None)
                if url and c.get("is_error", False) is False:
                    lookups.append((ts, url))
                r = c.get("content")
                r = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
                lines.append(f"[{ts} tool_result] {r}")
    return lines, lookups


def has_queued_input(path):
    pending = 0
    try:
        for l in open(path):
            d = json.loads(l)
            if d.get("type") == "queue-operation":
                op = d.get("operation")
                if op == "enqueue":
                    pending += 1
                elif op in ("dequeue", "remove"):
                    pending = max(0, pending - 1)
                elif op == "popAll":
                    pending = 0
    except (OSError, TypeError):
        return False
    return pending > 0


def judge(text):
    out = subprocess.run(
        ["claude", "-p", "--model", "haiku", "--tools", "", "--setting-sources", "",
         "--settings", json.dumps({"disableAllHooks": True}), "--disable-slash-commands",
         "--system-prompt", "도구 없이 주어진 텍스트만 보고 JSON 하나만 출력한다.", text],
        capture_output=True, text=True, timeout=110).stdout
    m = re.search(r"\{.*\}", out, re.S)
    return json.loads(m.group(0))["remaining"]


def judge_input(hook, lines):
    final = hook.get("last_assistant_message")
    # The hook can run before the final answer is written to the transcript.
    if final:
        label, _, tail = lines[-1].partition("] ") if lines else ("", "", "")
        if not (label.endswith(" assistant") and tail == final):
            lines = [*lines, f"[이번 턴의 마지막 assistant 답변] {final}"]

    meta = json.dumps({k: hook.get(k) for k in ("background_tasks", "session_crons")}, ensure_ascii=False)
    start, separator = PROMPT + "\nhook 입력:\n", "\n\ntranscript:\n"
    available = BUDGET_CHARS - len(start) - len(separator)
    # An enormous task list should not crowd out all transcript evidence.
    if len(meta) > available // 2:
        label = "[생략된 hook 입력] "
        meta = label + clip(meta, available // 2 - len(label))
    prefix = start + meta + separator
    return prefix + "\n".join(fit(lines, BUDGET_CHARS - len(prefix)))


def main():
    hook = json.load(sys.stdin)
    if has_queued_input(hook.get("transcript_path")):
        return
    lines, lookups = read_transcript(hook.get("transcript_path"))
    now = datetime.now(timezone.utc)
    recent = {u for ts, u in lookups if (p := parse_ts(ts)) and now - p <= LOOKUP_WINDOW}
    text = judge_input(hook, lines)
    try:
        remaining = judge(text)
    except Exception as e:
        print(f"stop-gate 판정 실패, 멈춤 허용: {e}", file=sys.stderr)
        return
    left = [r for r in remaining if r.get("lookup_url") not in recent or not r.get("lookup_url")]
    if left:
        tasks = "; ".join(r["task"] for r in left)
        print(json.dumps({"decision": "block", "reason":
            f"남은 일: {tasks}. 지금 할 수 있는 일은 서브에이전트(Agent 도구, run_in_background)에 넘겨 실행하라. "
            "사용자 결정을 기다리는 질문은 그대로 두고 멈춰도 된다."}, ensure_ascii=False))


if __name__ == "__main__":
    main()
