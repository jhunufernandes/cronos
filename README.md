# cronos

A Docker base image that runs any command on a cron schedule, as an
unprivileged user, inside a container.

`cronos` is generic: child images add their own application code and pick
whatever command they want to schedule. One well-known consumer is
[renamely](https://github.com/jhunufernandes/renamely).

## Configuration

| Variable | Required | Description |
| --- | --- | --- |
| `COMMAND` | yes | Shell command cron runs on every scheduled tick |
| `CRON_SCHEDULE` | yes | 5-field cron expression (e.g. `0 4 * * *`) |

At container start the entrypoint:

1. Runs `/app/prestart.sh` if the child image provides one (volume prep, etc.).
2. Validates `COMMAND` and `CRON_SCHEDULE`.
3. Persists **every** environment variable into `/app/env.sh` (owned and
   readable only by the run user) — cron jobs don't inherit container env
   vars, so the scheduled command sources this file before each run.
   Configure via `docker run -e` / `--env-file` and scheduled runs pick it up.
4. Generates `/etc/cron.d/cronos` and starts cron. Runs fire as the
   unprivileged `app` user (uid 1000) via `setpriv`, logging to the
   container's stdout.

`COMMAND` may contain spaces; it is shell-quoted safely when embedded in the
cron file, but avoid single quotes inside it. Cron fires in UTC unless you
pass `-e TZ=<tz>` to `docker run`.

## Usage

```sh
docker run -d \
    -e CRON_SCHEDULE='0 4 * * *' \
    -e COMMAND='python /app/main.py' \
    ghcr.io/jhunufernandes/cronos:latest
```

Typical child-image `Dockerfile`:

```dockerfile
FROM ghcr.io/jhunufernandes/cronos:latest

# ... install your application ...
```

Needs extra setup (like `mkdir`/`chown` of mounted volumes) at container
start? Drop a `/app/prestart.sh` script — it runs as root before the cron
setup, no entrypoint override needed:

```dockerfile
COPY prestart.sh /app/prestart.sh
```

## Development

The whole project is a `Dockerfile` plus a POSIX `entrypoint.sh` — nothing
else. Sanity-check the shell script with:

```sh
sh -n entrypoint.sh
```

Images are built and pushed to GHCR by CI on every push to `main`
(see [.github/workflows/docker.yml](.github/workflows/docker.yml)).

## License

MIT — see [LICENSE](LICENSE).
