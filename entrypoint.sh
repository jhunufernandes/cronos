#!/bin/sh
set -eu

# Optional per-app preparation hook: if the child image drops /app/prestart.sh,
# run it (e.g. to mkdir/chown mounted volumes) as root before the cron setup.
if [ -f /app/prestart.sh ]; then
    /bin/sh /app/prestart.sh
fi

# Commands required from the environment.
: "${COMMAND:?COMMAND is required (the command cron runs on schedule)}"
: "${CRON_SCHEDULE:?CRON_SCHEDULE is required}"

if [ "$(set -f; set -- $CRON_SCHEDULE; echo $#)" -ne 5 ]; then
    echo "CRON_SCHEDULE must be a 5-field cron expression, got: $CRON_SCHEDULE" >&2
    exit 1
fi

# Cron jobs do not inherit container environment variables, so persist every
# variable that is set into a file the scheduled command sources before each
# run. Python + shlex.quote keep multi-line values safely shell-quoted.
/usr/local/bin/python - > /app/env.sh <<'PYEOF'
import os
import shlex

for name, value in os.environ.items():
    print(f"export {name}={shlex.quote(value)}")
PYEOF
chown app:app /app/env.sh
chmod 0600 /app/env.sh

# Generate the cron schedule running COMMAND as the unprivileged app user,
# logging to the container's stdout. The whole shell string is strong-quoted
# ('...' with embedded '\'' escapes) so any COMMAND — spaces, quotes,
# dollar signs — reaches /bin/sh -c exactly as configured.
/usr/local/bin/python - > /etc/cron.d/cronos <<'PYEOF'
import os

def strong_quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"

inner = "[ -f /app/env.sh ] && . /app/env.sh; exec " + os.environ["COMMAND"]
line = (
    f"{os.environ['CRON_SCHEDULE']} root setpriv --reuid=app --regid=app "
    f"--init-groups /bin/sh -c {strong_quote(inner)} >> /proc/1/fd/1 2>&1\n"
)
print(line, end="")
PYEOF
chmod 0644 /etc/cron.d/cronos

exec "$@"
