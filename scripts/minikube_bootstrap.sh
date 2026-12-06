#!/usr/bin/env sh
set -eu
minikube start --driver=docker --cpus=8 --memory=10240 --cni=calico
minikube addons enable ingress
minikube addons enable metrics-server
kubectl wait --for=condition=Ready nodes --all --timeout=180s
printf 'NetworkPolicy enforcement: Calico CNI enabled. Namespace bootstrap is in k8s/base.\n'
