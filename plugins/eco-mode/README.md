# eco-mode

이 세션을 오케스트레이터로 두고, 구현·조사·수정은 herdr 새 탭에 `ccx` 로 띄운 Claude Code 에, 적대적 리뷰는 `advisor` 에 맡기는 작업 방식을 담은 스킬이다. 일꾼을 띄우는 명령, 지시문·결과 파일로 일을 주고받는 루프, 일꾼이 서브에이전트 없이 직접 처리하게 하는 규칙, 리뷰→조치 반복의 종료 조건을 담는다.

## 설치

```
/plugin install eco-mode@plugings
```

herdr 조작의 일반 절차는 `session-delegation` 플러그인에 있다.

## 실측 기준

herdr 0.9.5 · Claude Code 2.1.357 · ccx 0.7.0.

## 인자

일꾼 모델을 스킬 인자로 고른다: `bro`(기본, `deepseek-flash-high`), `eco`(`opengateway-deepseek-v4.1-flash-eco-high`), `angry`(`opengateway-deepseek-v4.1-flash-ultrafast-high`). 세 이름은 [ccx](https://github.com/Rockheung/ccx) 레지스트리에 등록된 서버여야 한다.
