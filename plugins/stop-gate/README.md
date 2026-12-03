# stop-gate

턴이 끝나려는 순간 별도 모델이 대화 transcript 를 읽고, **사용자 입력 없이 지금 실행할 수 있는데 실행하지 않은 일이 남아 있으면** `Stop` 을 막는 Claude Code 플러그인(prompt hook).

assistant 가 "다 됐다"·"나중에 하겠다"라고 적은 사유를 믿지 않고, 사용자의 지시와 실제 도구 호출·결과로 대조한다.

## 설치

```
/plugin install stop-gate@plugings
```

## 판정

`hooks/hooks.json` 의 `Stop` 훅 하나(`type: "prompt"`)가 판정한다.

> 이 턴의 끝에, 사용자 입력 없이 지금 실행할 수 있는데 실행하지 않은 일이 남아 있는가?

멈춤을 허용하는 근거는 넷뿐이다.

1. 사용자에게 던진 질문이 답을 기다린다.
2. 승인이 필요한 작업이다(병합·destructive·비가역·외부 게시·설정 변경 등, 사용자 지시나 `CLAUDE.md` 가 승인 대상으로 정한 것).
3. 실제로 돌고 있는 백그라운드 작업의 완료 알림을 기다린다(`background_tasks` 가 비어 있지 않다).
4. 요청받은 일이 모두 끝났다.

근거가 없으면 `ok: false` 로 막고, `reason` 에 남은 일과 지금 실행하라는 지시를 적는다. `hook` 입력의 `stop_hook_active` 가 `true` 면 무한 반복을 막기 위해 통과시킨다.

## 전달되는 것

prompt 훅은 대화 transcript 를 모델 메시지로 받고, `$ARGUMENTS` 자리에 Stop 훅 입력 JSON 이 들어간다. 그래서 판정 모델은 transcript 와 함께 `stop_hook_active`·`last_assistant_message`·`background_tasks`·`session_crons`·`cwd` 를 본다.

## 한계

- 판정은 모델의 추론이다. 근거가 transcript 에 없으면 막는 쪽으로 기울지만, "지금 실행할 수 있는 일"의 판단은 틀릴 수 있다.
- transcript 가 길면 evaluator 컨텍스트에 맞게 앞부분이 잘릴 수 있다. 그때는 최근 대화 기준으로 판정한다.
- `stop_hook_active` 통과는 프롬프트 지시다. 하네스가 막는 하드 게이트가 아니다.
- Claude Code 는 Stop 훅이 연속으로 턴을 이어간 횟수가 8회를 넘으면 다음 block 을 무시한다.

## 검증

```
claude plugin validate plugins/stop-gate
```

prompt 훅은 `claude plugin test`(mod 테스트) 대상이 아니다. 실제 세션에서 `Stop` 이벤트가 발생할 때만 돈다.
