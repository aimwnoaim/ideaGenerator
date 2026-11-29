FROM docker:29.10.1-cli-alpine3.24 AS docker-cli
FROM registry.k8s.io/kubectl:v1.32.0 AS kubectl

FROM jenkins/jenkins:2.580.3-lts-jdk21
USER root
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=kubectl /kubectl /usr/local/bin/kubectl
RUN chmod 0755 /usr/local/bin/docker /usr/local/bin/kubectl
COPY jenkins/plugins.txt /usr/share/jenkins/ref/plugins.txt
USER jenkins
EXPOSE 8080 50000
