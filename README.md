# cronos

Scheduling for unattended jobs, in two forms:

- **`cronos` Python package** — `Heartbeat` and `HeartbeatScheduler` repeat
  zero-argument jobs on a fixed interval in daemon threads.
- **Docker base image** — runs any command on a cron schedule, as an
  unprivileged user, inside a container.

## Python package

### Install

```bash
pip install cronos
```

`cronos` has no runtime dependencies beyond the Python standard library and
requires Python 3.14+.

### Heartbeat

Repeat any zero-argument job returning `None`:

```python
import cronos


def process_documents():
    ...


hb = cronos.Heartbeat(
    process_documents,
    name="documents",
    interval_seconds=300.0,
)
hb.start()  # daemon thread; the first cycle runs immediately
# ...
hb.stop()
```

`Heartbeat` has no knowledge of folders or libraries such as
[forager](https://github.com/jhunufernandes/forager); any zero-argument job
returning `None` can be scheduled. Job-level exceptions are caught and stored as
`str(exception)` in `status["last_error"]`, so they never kill the scheduling
loop. A successful cycle clears `last_error`.

Cycles run on a fixed grid: a slow cycle shortens the next pause instead of
postponing the schedule. `hb.status` is a thread-safe snapshot containing
`name`, `running`, `last_run_at`, `last_duration_seconds`, `runs`, and
`last_error`. `start()`, `stop()`, `run_once()`, and `running` remain available
for manual control and inspection. `run_once()` returns `None`.

### HeartbeatScheduler

Use `HeartbeatScheduler` when an application owns several independent jobs and
wants to manage their lifecycles together:

```python
scheduler = cronos.HeartbeatScheduler(
    {
        "documents": cronos.Heartbeat(process_documents, name="documents"),
        "cleanup": cronos.Heartbeat(cleanup, name="cleanup", interval_seconds=600.0),
    }
)
scheduler.start()
# ...
scheduler.stop(timeout=5.0)
```

The scheduler is application-agnostic: it does not build jobs or know their
configuration. `run_once(name)` executes one named cycle and returns `None`;
`status()` returns every heartbeat snapshot keyed by public job name. The input
mapping is copied during construction.

### API

- `Heartbeat(job, *, name="heartbeat", interval_seconds=300.0)` — repeat any zero-argument job returning `None`.
- `HeartbeatScheduler(heartbeats)` — start, stop, inspect, and manually run a named mapping of heartbeats.

All of these names are available directly from `cronos`. Implementation modules
are `cronos.heartbeat` and `cronos.scheduler`.

## Docker base image

The Docker image is generic: child images add their own application code and
pick whatever command they want to schedule. One well-known consumer is
[renamely](https://github.com/jhunufernandes/renamely).

### Configuration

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

### Usage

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

Requires Python ≥ 3.14.

```sh
python3 -m venv .venv
.venv/bin/pip install -e .[dev]   # coverage + ruff + ty

.venv/bin/ruff check .
.venv/bin/ty check cronos
.venv/bin/python -m unittest discover -v
```

Sanity-check the entrypoint shell script with:

```sh
sh -n entrypoint.sh
```

Images are built and pushed to GHCR by CI on every push to `main`
(see [.github/workflows/docker.yml](.github/workflows/docker.yml)), and the
Python package runs tests, lint, and releases on GitHub Actions.

## License

MIT — see [LICENSE](LICENSE).
