FROM docker:29.10.1-cli-alpine3.24 AS docker-cli
FROM alpine:3.24 AS kubectl
ARG KUBECTL_VERSION=v1.36.6
RUN apk add --no-cache ca-certificates wget && \
    wget -q "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl" \
      -O /usr/local/bin/kubectl && \
    wget -q "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/amd64/kubectl.sha256" \
      -O /tmp/kubectl.sha256 && \
    echo "$(cat /tmp/kubectl.sha256)  /usr/local/bin/kubectl" | sha256sum -c - && \
    chmod 0755 /usr/local/bin/kubectl

FROM jenkins/jenkins:2.580.3-lts-jdk21
USER root
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=kubectl /usr/local/bin/kubectl /usr/local/bin/kubectl
RUN apt-get update && \
    apt-get remove -y --purge openssh-client && \
    apt-get clean && rm -rf /var/lib/apt/lists/* && \
    chmod 0755 /usr/local/bin/docker /usr/local/bin/kubectl
COPY jenkins/plugins.txt /usr/share/jenkins/ref/plugins.txt
USER jenkins
EXPOSE 8080 50000
