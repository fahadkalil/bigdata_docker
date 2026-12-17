FROM flink:1.20.0

LABEL org.opencontainers.image.authors="Fahad Kalil <fahadkalil@gmail.com>"

# Install python + other Linux tools
RUN set -ex; \
  apt-get update; \
  apt-get install -y --no-install-recommends \
    python3 python3-pip python3-dev kafkacat netcat-traditional \
    iputils-ping nano vim less gzip zip unzip; \
  ln -s /usr/bin/python3 /usr/bin/python; \
  rm -rf /var/lib/apt/lists/*

# Install pyflink
RUN set -ex; \
  python -m pip install --no-cache-dir --upgrade pip; \
  pip install --no-cache-dir apache-flink==1.20.0 redis confluent-kafka boto3

WORKDIR /opt/flink
COPY --chown=flink:flink ./connectors/*.jar ./lib
COPY --chown=flink:flink ./formats/*.jar ./lib

ARG FLINK_CDC_VERSION=3.7.0-1.20
ENV FLINK_CDC_HOME=/opt/flink-cdc
ENV PATH="${FLINK_CDC_HOME}/bin:${PATH}"

ADD --chown=flink:flink ./binaries/flink-cdc-${FLINK_CDC_VERSION}-bin.tar.gz /opt/
RUN ln -s /opt/flink-cdc-${FLINK_CDC_VERSION} ${FLINK_CDC_HOME}

EXPOSE 8081
