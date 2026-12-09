# stop-gate

턴이 끝나려는 순간 별도 모델이 대화 transcript 를 읽고, **사용자 입력 없이 지금 실행할 수 있는데 실행하지 않은 일이 남아 있으면** `Stop` 을 막는 Claude Code 플러그인(command hook).

assistant 가 "다 됐다"·"나중에 하겠다"라고 적은 사유를 믿지 않고, 사용자의 지시와 실제 도구 호출·결과로 대조한다.

## 설치

```
/plugin install stop-gate@plugings
```

## 판정

transcript 의 `queue-operation` 기록으로 보아 사용자가 큐에 넣은 입력이 아직 전달되지 않았으면 판정 없이 바로 멈춤을 허용한다. 막으면 턴이 이어져 큐의 입력이 계속 전달되지 않기 때문이다.

훅이 앞서 낸 피드백(`Stop hook feedback:` 으로 시작하는 user 항목)은 판정 입력에서 뺀다. 훅 입력의 `last_assistant_message` 는 transcript 끝에 붙여 넘긴다. 판정 모델에는 tool_result·텍스트가 잘려 넘어간다는 것을 알리고, 넘겨받지 못한 부분을 다시 실행하라는 일은 남은 일로 세지 않게 한다.

`hooks/stop_gate.py` 가 transcript 를 요약해 `claude -p --model haiku` 에 넘기고, 판정 모델은 남은 일 목록을 JSON 으로 낸다. 남은 일로 세지 않는 것은 다음과 같다.

1. 사용자의 결정을 기다리는 질문. 마지막 답변에 물음표로 끝나는 질문이나 `AskUserQuestion` 호출이 있어야 하고, 묻지 않고 "사용자 결정으로 남긴다"고 적기만 한 일은 남은 일로 센다.
2. 승인이 필요한 작업(병합·destructive·비가역·외부 게시, 그리고 사용자 지시나 `CLAUDE.md` 가 승인 대상으로 정한 것).
3. `background_tasks` 의 실행 중인 항목이나 `session_crons` 의 예약 항목이 맡고 있는 일.
4. 도구 호출·결과로 끝난 것이 확인되는 일.
5. 사용자 요청에서 나오지 않은 일. 다만 assistant 가 답변에서 할 일로 제시했고 사용자 입력 없이 실행할 수 있는 일은 요청에서 나온 일로 본다.

조건이 붙은 계획("결과가 오면 X", "N분 뒤 X")으로 끝났는데 다시 깨울 장치가 없으면 X 를 남은 일로 센다.

남은 일이 URL 을 읽기만 하는 조회이고, 쿼리스트링까지 같은 URL 을 6분 안에 이미 조회했다면 스크립트가 그 항목을 뺀다. 조회 기록은 transcript 의 WebFetch `url` 과, `curl`·`wget`·`gh api` 가 든 Bash 명령의 URL 이다.

남은 일이 있으면 `decision: "block"` 으로 막고, 사유에 남은 일과 함께 "지금 할 수 있는 일은 서브에이전트(run_in_background)에 넘겨 실행하고, 사용자 결정을 기다리는 질문은 그대로 두고 멈춰도 된다"를 적는다.

## 한계

- 판정은 모델의 추론이라 틀릴 수 있다.
- 판정 모델에는 transcript 의 최근 60개 항목만 넘어간다. 긴 세션에서는 초반 요청을 놓칠 수 있다.
- `claude -p` 호출이 실패하거나 시간을 넘기면 멈춤을 허용한다.
- 턴이 끝날 때마다 Haiku 호출이 한 번 생긴다.
- Claude Code 는 Stop 훅이 연속으로 턴을 이어간 횟수가 8회(`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`)를 넘으면 다음 block 을 무시한다.

## 검증

```
claude plugin validate plugins/stop-gate
```
