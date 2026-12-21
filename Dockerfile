FROM python:3.14-slim-bookworm

ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends cron tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app

WORKDIR /app

COPY pyproject.toml README.md ./
COPY cronos ./cronos
RUN pip install --no-cache-dir --no-compile --root-user-action=ignore .

COPY entrypoint.sh /usr/local/bin/cronos-entrypoint
RUN chmod 0755 /usr/local/bin/cronos-entrypoint /app \
    && chown -R app:app /app

ENTRYPOINT ["/usr/local/bin/cronos-entrypoint"]
CMD ["cron", "-f"]
