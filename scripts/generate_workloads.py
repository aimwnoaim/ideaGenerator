"""Generate the repetitive, reviewable K8s Deployment and Service inventory."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "k8s" / "base"
MODULES = [
    "gateway",
    "profile",
    "orchestrator",
    "scouts",
    "tools",
    "kb",
    "analyst",
    "ideation",
    "validators",
    "scorer",
    "verdict",
    "critic",
    "agentops",
]
ALL = MODULES + ["ui"]
IMAGE = "ghcr.io/aimwnoaim/ideagenerator-{name}:__IMAGE_TAG__"


def env_block(name: str) -> str:
    values = {
        "gateway": """        - {name: REDIS_URL, value: redis://redis:6379/0}
        - {name: M2_URL, value: http://profile:8000}
        - {name: M3_URL, value: http://orchestrator:8000}
        - {name: JWT_SECRET, valueFrom: {secretKeyRef: {name: app-secrets, key: JWT_SECRET}}}
        - {name: CORS_ORIGINS, valueFrom: {configMapKeyRef: {name: app-config, key: CORS_ORIGINS}}}
""",
        "profile": """        - {name: DATABASE_URL, valueFrom: {secretKeyRef: {name: app-secrets, key: DATABASE_URL}}}
        - {name: JWT_SECRET, valueFrom: {secretKeyRef: {name: app-secrets, key: JWT_SECRET}}}
""",
        "orchestrator": """        - {name: M4_URL, value: http://scouts:8000}
        - {name: M5_URL, value: http://tools:8000}
        - {name: M6_URL, value: http://kb:8000}
        - {name: M7_URL, value: http://analyst:8000}
        - {name: M9_URL, value: http://validators:8000}
        - {name: M10_URL, value: http://scorer:8000}
        - {name: M11_URL, value: http://verdict:8000}
        - {name: M12_URL, value: http://critic:8000}
        - {name: M13_URL, value: http://agentops:8000}
        - {name: BUDGET_CONFIG, value: /app/config/budgets.json}
""",
        "scouts": """        - {name: REDIS_URL, value: redis://redis:6379/0}
        - {name: M5_URL, value: http://tools:8000}
""",
        "kb": """        - {name: REDIS_URL, value: redis://redis:6379/0}
        - {name: DATABASE_URL, valueFrom: {secretKeyRef: {name: app-secrets, key: DATABASE_URL}}}
        - {name: OLLAMA_BASE_URL, value: http://ollama:11434}
        - {name: OLLAMA_EMBEDDING_MODEL, valueFrom: {configMapKeyRef: {name: app-config, key: OLLAMA_EMBEDDING_MODEL}}}
        - {name: OLLAMA_EXTRACTION_MODEL, valueFrom: {configMapKeyRef: {name: app-config, key: OLLAMA_SMALL_MODEL}}}
""",
        "tools": """        - {name: GITHUB_TOKEN, valueFrom: {secretKeyRef: {name: app-secrets, key: GITHUB_TOKEN, optional: true}}}
        - {name: PRODUCT_HUNT_TOKEN, valueFrom: {secretKeyRef: {name: app-secrets, key: PRODUCT_HUNT_TOKEN, optional: true}}}
        - {name: REDDIT_TOKEN, valueFrom: {secretKeyRef: {name: app-secrets, key: REDDIT_TOKEN, optional: true}}}
""",
        "analyst": """        - {name: DATABASE_URL, valueFrom: {secretKeyRef: {name: app-secrets, key: DATABASE_URL}}}
        - {name: OLLAMA_BASE_URL, value: http://ollama:11434}
        - {name: OLLAMA_EXTRACTION_MODEL, valueFrom: {configMapKeyRef: {name: app-config, key: OLLAMA_SMALL_MODEL}}}
""",
        "scorer": """        - {name: SCORER_MODE, value: recorded}
        - {name: SCORER_MODEL, valueFrom: {configMapKeyRef: {name: app-config, key: OLLAMA_SMALL_MODEL}}}
        - {name: OLLAMA_FALLBACK_MODEL, valueFrom: {configMapKeyRef: {name: app-config, key: OLLAMA_FALLBACK_MODEL}}}
        - {name: OLLAMA_BASE_URL, value: http://ollama:11434}
""",
        "verdict": """        - {name: DECISION_CONFIG, value: /app/config/decision.json}
""",
        "agentops": """        - {name: DATABASE_URL, valueFrom: {secretKeyRef: {name: app-secrets, key: DATABASE_URL}}}
        - {name: TRACE_DIR, value: /traces}
        - {name: EVAL_RESULTS_DIR, value: /eval/results}
""",
        "ui": """        - {name: PUBLIC_API_BASE_URL, value: /api}
""",
    }
    return values.get(name, "")


def build() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    docs: list[str] = []
    for name in ALL:
        app_label = "m5" if name == "tools" else name
        port = 8080 if name == "ui" else 8000
        command = (
            ""
            if name != "profile"
            else """      initContainers:
      - name: database-migration
        image: """
            + IMAGE.format(name="profile")
            + """
        command: ["alembic", "upgrade", "head"]
        env:
        - {name: DATABASE_URL, valueFrom: {secretKeyRef: {name: app-secrets, key: DATABASE_URL}}}
"""
        )
        trace = (
            """      volumes:
      - name: traces
        persistentVolumeClaim: {claimName: trace-data}
      - name: eval-results
        persistentVolumeClaim: {claimName: eval-results}
"""
            if name == "agentops"
            else ""
        )
        trace_mount = (
            """        volumeMounts:
        - {name: traces, mountPath: /traces}
        - {name: eval-results, mountPath: /eval/results}
"""
            if name == "agentops"
            else ""
        )
        decision_mount = (
            """      volumes:
      - name: decision-config
        configMap: {name: decision-config}
"""
            if name == "verdict"
            else ""
        )
        budget_mount = (
            """      volumes:
      - name: budget-config
        configMap: {name: budget-config}
"""
            if name == "orchestrator"
            else ""
        )
        budget_mount_c = (
            """        volumeMounts:
        - {name: budget-config, mountPath: /app/config/budgets.json, subPath: budgets.json, readOnly: true}
"""
            if name == "orchestrator"
            else ""
        )
        decision_mount_c = (
            """        volumeMounts:
        - {name: decision-config, mountPath: /app/config/decision.json, subPath: decision.json, readOnly: true}
"""
            if name == "verdict"
            else ""
        )
        health = (
            """        readinessProbe: {httpGet: {path: /ready, port: 8080}, initialDelaySeconds: 3, periodSeconds: 5}
        livenessProbe: {httpGet: {path: /health, port: 8080}, initialDelaySeconds: 10, periodSeconds: 10}
"""
            if name == "ui"
            else """        readinessProbe: {httpGet: {path: /ready, port: 8000}, initialDelaySeconds: 3, periodSeconds: 5}
        livenessProbe: {httpGet: {path: /health, port: 8000}, initialDelaySeconds: 10, periodSeconds: 10}
"""
        )
        replicas = 2 if name == "gateway" else 1
        strategy = (
            "  strategy: {type: RollingUpdate, rollingUpdate: {maxUnavailable: 0, maxSurge: 1}}\n"
        )
        run_as = 101 if name == "ui" else 10001
        env_values = env_block(name)
        env_section = f"        env:\n{env_values}" if env_values else ""
        read_only = "false"
        docs.append(f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
  namespace: idea-validator
  annotations: {{idea-validator/resources: to-be-measured}}
spec:
  replicas: {replicas}
  selector: {{matchLabels: {{app: {app_label}}}}}
{strategy}  template:
    metadata: {{labels: {{app: {app_label}}}}}
    spec:
      securityContext: {{runAsNonRoot: true, runAsUser: {run_as}, runAsGroup: {run_as}, fsGroup: {run_as}, seccompProfile: {{type: RuntimeDefault}}}}
{command}      containers:
      - name: {name}
        image: {IMAGE.format(name=name)}
        imagePullPolicy: IfNotPresent
        ports: [{{name: http, containerPort: {port}}}]
        envFrom: [{{configMapRef: {{name: app-config}}}}]
{env_section}{health}{trace_mount}{decision_mount_c}{budget_mount_c}        securityContext: {{allowPrivilegeEscalation: false, readOnlyRootFilesystem: {read_only}, capabilities: {{drop: [ALL]}}}}
        resources:
          requests: {{cpu: 100m, memory: 128Mi}}
          limits: {{cpu: 750m, memory: 512Mi}}
{trace}{decision_mount}{budget_mount}---
apiVersion: v1
kind: Service
metadata:
  name: {name}
  namespace: idea-validator
spec:
  selector: {{app: {app_label}}}
  ports: [{{name: http, port: {port}, targetPort: {port}}}]
""")
    (BASE / "workloads.yaml").write_text("---\n".join(docs), encoding="utf-8")
    print(f"Generated {len(ALL)} Deployments and Services in {BASE / 'workloads.yaml'}")


if __name__ == "__main__":
    build()
