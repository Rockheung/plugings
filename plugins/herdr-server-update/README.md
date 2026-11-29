# herdr-server-update

herdr 패널 안에서는 `herdr update` 가 거부된다. 이 스킬은 launchd 일회성 작업으로 herdr 밖에서 `herdr update --handoff` 를 실행해, 열린 패널을 새 서버로 넘기며 올린다.

## 설치

```
/plugin install herdr-server-update@plugings
```

## 실측 기준

2026-11-29, macOS 27.0.1 · herdr 0.9.0 → 0.9.5. macOS 전용이고 `python3` 가 필요하다.
