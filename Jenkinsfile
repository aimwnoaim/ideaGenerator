pipeline {
  agent any
  triggers {
    pollSCM('H/2 * * * *')
    cron('H 2 * * *')
  }
  parameters {
    string(name: 'BASE_URL', defaultValue: 'http://idea-validator.local', description: 'Ingress base URL')
  }
  environment {
    REGISTRY = 'ghcr.io'
    IMAGE_PREFIX = 'ghcr.io/aimwnoaim/ideagenerator'
    IMAGE_TAG = ''
    DEPLOYED = 'false'
  }
  stages {
    stage('Checkout') {
      steps { checkout scm; script { env.IMAGE_TAG = sh(returnStdout: true, script: 'git rev-parse HEAD').trim() } }
    }
    stage('Build + tag by SHA') {
      steps {
        sh './scripts/build_images.sh "$IMAGE_TAG"'
        sh 'docker build -f jenkins/Dockerfile -t "$IMAGE_PREFIX-jenkins:$IMAGE_TAG" .'
      }
    }
    stage('Push') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'ghcr-credentials', usernameVariable: 'GHCR_USER', passwordVariable: 'GHCR_TOKEN')]) {
          sh 'printf "%s" "$GHCR_TOKEN" | docker login "$REGISTRY" -u "$GHCR_USER" --password-stdin'
          sh 'SKIP_BUILD=1 ./scripts/push_images.sh "$IMAGE_TAG"'
          sh 'docker push "$IMAGE_PREFIX-jenkins:$IMAGE_TAG"'
        }
      }
    }
    stage('Deploy to Minikube') {
      steps {
        withCredentials([file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG'),
                         string(credentialsId: 'app-database-url', variable: 'APP_DATABASE_URL'),
                         string(credentialsId: 'app-jwt-secret', variable: 'APP_JWT_SECRET'),
                         string(credentialsId: 'postgres-password', variable: 'PG_PASSWORD')]) {
          sh '''
            kubectl create namespace idea-validator --dry-run=client -o yaml | kubectl apply -f -
            kubectl create secret generic app-secrets -n idea-validator \\
              --from-literal=POSTGRES_PASSWORD="$PG_PASSWORD" \\
              --from-literal=DATABASE_URL="$APP_DATABASE_URL" \\
              --from-literal=JWT_SECRET="$APP_JWT_SECRET" \\
              --dry-run=client -o yaml | kubectl apply -f -
            IMAGE_TAG="$IMAGE_TAG" python scripts/render_k8s.py
          '''
          script { env.DEPLOYED = 'true' }
          sh '''
            kubectl apply -k .tmp/k8s
            for deployment in gateway profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ui; do
              kubectl rollout status "deployment/$deployment" -n idea-validator --timeout=300s
            done
          '''
        }
      }
    }
    stage('Smoke test') {
      steps {
        withCredentials([file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'BASE_URL="$BASE_URL" API_BASE_URL="$BASE_URL/api" ./scripts/smoke_test.sh'
        }
      }
    }
    stage('NetworkPolicy egress test') {
      steps {
        withCredentials([file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG')]) {
          sh './scripts/netpol_test.sh'
        }
      }
    }
    stage('Nightly Eval') {
      when { triggeredBy 'TimerTrigger' }
      steps {
        withCredentials([file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG')]) {
          sh '''
            IMAGE_TAG="$IMAGE_TAG" python scripts/render_k8s.py
            kubectl delete job evaluation -n idea-validator --ignore-not-found=true
            kubectl apply -f .tmp/k8s/jobs/evaluation.yaml
            kubectl wait --for=condition=complete job/evaluation -n idea-validator --timeout=20m
            kubectl logs job/evaluation -n idea-validator
            ./scripts/check_eval.sh
          '''
        }
      }
    }
  }
  post {
    failure {
      script {
        if (env.DEPLOYED == 'true') {
          withCredentials([file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG')]) {
            sh '''
              for deployment in gateway profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops ui; do
                kubectl rollout undo "deployment/$deployment" -n idea-validator || true
              done
            '''
          }
        }
        echo 'Pipeline failed; no failed revision is promoted.'
      }
    }
    always { sh 'docker logout "$REGISTRY" || true' }
  }
}
