#!/bin/bash
# herdr 패널 안에서 launchd 일회성 작업으로 `herdr update --handoff` 를 실행한다 (macOS).
set -euo pipefail

[ "$(uname)" = Darwin ] || { echo "macOS 전용이다" >&2; exit 1; }
herdr=$(command -v herdr) || { echo "herdr 가 PATH 에 없다" >&2; exit 1; }
sock=$("$herdr" status server | awk '/socket:/{sub(/^[ \t]*socket:[ \t]*/, ""); print}')
[ -S "$sock" ] || { echo "서버 소켓을 찾지 못했다: '$sock'" >&2; exit 1; }
pid=$(lsof -t "$sock" | head -n 1) || true
[ -n "$pid" ] || { echo "서버 PID 를 찾지 못했다" >&2; exit 1; }

label=local.herdr-update-once
domain=gui/$(id -u)
if launchctl print "$domain/$label" >/dev/null 2>&1; then
  echo "$label 이 이미 올라와 있다. 상태를 확인한 뒤 launchctl bootout $domain/$label" >&2
  exit 1
fi

dir=$(mktemp -d "${TMPDIR:-/tmp}/herdr-update.XXXXXX")
cp -p "$herdr" "$herdr-$("$herdr" --version | awk '{print $2}').bak"

# 새 서버는 이 작업의 환경을 물려받으므로 실행 중인 서버의 값을 옮긴다.
python3 -I - "$pid" "$herdr" "$label" "$dir" <<'PY'
import plistlib, re, subprocess, sys
pid, herdr, label, d = sys.argv[1:]
raw = subprocess.check_output(["ps", "eww", "-o", "command=", "-p", pid], text=True).strip()
env = dict(p.split("=", 1) for p in re.split(r" (?=[A-Za-z_][A-Za-z0-9_]*=)", raw)[1:])
keys = ("HOME", "USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "PATH",
        "TMPDIR", "SSH_AUTH_SOCK", "XDG_CONFIG_HOME", "HERDR_CONFIG_PATH")
keep = {k: env[k] for k in keys if k in env}
if "HOME" not in keep or "PATH" not in keep:
    sys.exit("서버 환경에서 HOME/PATH 를 읽지 못했다")
with open(d + "/job.plist", "wb") as f:
    plistlib.dump({
        "Label": label,
        "ProgramArguments": [herdr, "update", "--handoff"],
        "EnvironmentVariables": keep,
        "WorkingDirectory": keep["HOME"],
        "RunAtLoad": True,
        "AbandonProcessGroup": True,
        "StandardOutPath": d + "/update.log",
        "StandardErrorPath": d + "/update.log",
    }, f)
PY

: > "$dir/update.log"
echo "로그: $dir/update.log"
launchctl bootstrap "$domain" "$dir/job.plist"

# bootstrap 직후에는 아직 running 이 아닐 수 있어 종료 코드가 숫자가 될 때까지 기다린다.
code=
for _ in $(seq 150); do
  code=$(launchctl print "$domain/$label" | sed -n 's/^[[:space:]]*last exit code = \([0-9][0-9]*\).*/\1/p')
  [ -n "$code" ] && break
  sleep 2
done
cat "$dir/update.log"
if [ -z "$code" ]; then
  echo "5분 안에 끝나지 않았다. 작업($label)은 그대로 두었다" >&2
  exit 1
fi
launchctl bootout "$domain/$label"
"$herdr" status
exit "$code"
