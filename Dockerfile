# syntax=docker/dockerfile:1.7
FROM nvcr.io/nvidia/cuda:13.0.2-cudnn-devel-ubuntu24.04@sha256:e071e85c52ad91fc9ea24158ff5330876b2d1a5c4ac83ccc6066976835873c01

ARG DEBIAN_FRONTEND=noninteractive
ARG PUFFERLIB_COMMIT=373723f10be77e175a879223d872bd92a57a8fc4
ARG UV_VERSION=0.11.28
ARG UV_INSTALLER_SHA256=b7b3fe80cad1142a2a5794050b7db7b3291d1bac1423b0732571dd9366e8ca8b
ARG NVCC_ARCH=sm_89

LABEL org.opencontainers.image.title="Puffer Drone"
LABEL org.opencontainers.image.description="PufferLib 4.0 3D quadrotor trainer"
LABEL org.opencontainers.image.source="https://github.com/YesterdaysLemon/puffer-drone"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ccache \
        clang \
        curl \
        git \
        libgl1-mesa-dev \
        libglfw3 \
        libomp-dev \
        python3.12-dev \
        unzip \
    && rm -rf /var/lib/apt/lists/*

RUN curl -LsSf \
        "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-installer.sh" \
        -o /tmp/uv-installer.sh \
    && echo "${UV_INSTALLER_SHA256}  /tmp/uv-installer.sh" | sha256sum -c - \
    && env UV_NO_MODIFY_PATH=1 sh /tmp/uv-installer.sh \
    && rm /tmp/uv-installer.sh \
    && /root/.local/bin/uv venv --python 3.12 /opt/venv

ENV PATH="/opt/venv/bin:/root/.local/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    CCACHE_DIR=/root/.cache/ccache \
    UV_HTTP_RETRIES=10 \
    UV_HTTP_TIMEOUT=120

RUN git init /opt/pufferlib \
    && git -C /opt/pufferlib remote add origin https://github.com/PufferAI/PufferLib.git \
    && git -C /opt/pufferlib fetch --depth 1 origin "${PUFFERLIB_COMMIT}" \
    && git -C /opt/pufferlib checkout --detach FETCH_HEAD \
    && test "$(git -C /opt/pufferlib rev-parse HEAD)" = "${PUFFERLIB_COMMIT}"

COPY requirements.lock /tmp/requirements.lock

RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install -r /tmp/requirements.lock \
    && uv pip install --no-deps --no-build-isolation -e /opt/pufferlib

WORKDIR /opt/pufferlib
RUN --mount=type=cache,target=/root/.cache/ccache NVCC_ARCH="${NVCC_ARCH}" bash build.sh drone

COPY config/drone.ini /opt/pufferlib/config/drone.ini

RUN mkdir -p /workspace/artifacts/checkpoints /workspace/artifacts/logs \
    && test -n "$(find pufferlib -maxdepth 1 -name '_C*.so' -print -quit)"

ENTRYPOINT ["puffer"]
CMD ["train", "drone"]
