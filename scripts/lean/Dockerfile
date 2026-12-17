FROM python:3.12-slim
COPY lean.tar.zst /tmp/lean.tar.zst
RUN echo "6fe3ce97a58f44e2b3567d455b994eacec5bfe9ae7774f2a573444480ba813fe  /tmp/lean.tar.zst" | sha256sum -c - \
 && apt-get update && apt-get install -y --no-install-recommends zstd \
 && mkdir /opt/lean && tar --zstd -xf /tmp/lean.tar.zst --strip-components=1 -C /opt/lean \
 && rm /tmp/lean.tar.zst && /opt/lean/bin/lean --version
ENV PATH="/opt/lean/bin:${PATH}"
