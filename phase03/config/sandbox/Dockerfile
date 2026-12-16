# AIDSM-SWB1 code sandbox image (design 15.2). Built once by `scripts/sandbox_run.py setup`: the build is the only
# step with network (the base image and numpy); every run is offline (--network none). The image id, the base digest
# and the versions are kept in config/sandbox_lock.json, and runs refuse any other image.
ARG BASE=python:3.12-slim
FROM ${BASE}
ARG NUMPY=2.5.4
RUN pip install --no-cache-dir "numpy==${NUMPY}" \
 && useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin runner
COPY sitecustomize.py /usr/local/lib/python3.12/site-packages/sitecustomize.py
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PIP_NO_INDEX=1 HOME=/tmp
USER 10001:10001
WORKDIR /scratch
