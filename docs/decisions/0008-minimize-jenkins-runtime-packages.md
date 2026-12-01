# Minimize the Jenkins runtime image

**Status:** Accepted
**Context:** Trivy found a critical OpenSSH client package and an outdated Go standard library in the Jenkins image.
**Options:** (1) accept the findings, (2) retain SSH and pin it to another package version, (3) remove the unused SSH client and use a current pinned kubectl release.
**Decision:** Remove `openssh-client` from the final Jenkins image and use checksum-verified kubectl v1.36.6.
**Why:** Jenkins uses HTTPS SCM polling and does not need SSH for Phase 1; newer kubectl removes the Go finding from v1.32.0.
**Cost:** Keep Jenkins SCM on HTTPS and verify compatibility with the Minikube server version.
**AI use:** Chosen after reviewing the Trivy output and Jenkinsfile credentials; verify the new final image scan.
