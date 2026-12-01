# Jenkins local delivery

1. Start Docker Desktop's Linux engine and run `docker compose -f jenkins/compose.yml up --build -d`.
2. Open `http://localhost:8081`, retrieve the initial administrator password from the Jenkins container log, finish the setup wizard, and install the pinned plugins listed in `plugins.txt`.
3. Add credentials with these IDs: `ghcr-credentials` (username/password), `minikube-kubeconfig` (secret file), `app-database-url` (full SQLAlchemy DSN), `app-jwt-secret` (long random secret), and `postgres-password` (same password used in the DSN).
4. Create a **Pipeline from SCM** job pointing at this GitHub repository and the `Jenkinsfile`. The Jenkinsfile polls SCM every two minutes; no inbound webhook or tunnel is needed. Set `BASE_URL` to the Ingress address.
5. Confirm the Jenkins host can reach Docker Engine and the Minikube API using the supplied kubeconfig.

The Jenkins image includes a pinned Docker CLI and kubectl binary; it uses the host Docker socket. Never store credentials in the repository or in job text. A failure before deployment leaves the current release in place. A failure after deployment triggers a gateway rollout undo.
