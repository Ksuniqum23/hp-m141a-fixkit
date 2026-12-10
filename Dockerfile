FROM debian:bookworm-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
        cups-client cups-ipp-utils fonts-dejavu-core gir1.2-gtk-3.0 \
        python3 python3-gi systemd \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /run/systemd/system

WORKDIR /opt/hp-m141a-fixkit
ENV LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
USER 65534:65534
ENTRYPOINT ["python3", "run.py"]

FROM base AS app
COPY run.py ./
COPY hp_m141a_fixkit/ ./hp_m141a_fixkit/

FROM base AS test
USER root
RUN apt-get update && apt-get install -y --no-install-recommends xvfb xauth \
    && rm -rf /var/lib/apt/lists/*
COPY --from=app /opt/hp-m141a-fixkit/ ./
COPY tests/ ./tests/
USER 65534:65534
ENTRYPOINT ["xvfb-run", "-a", "python3", "-m", "unittest", "discover", "-s", "tests", "-v"]

FROM app AS runtime
