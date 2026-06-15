# 🏭 Production Deployment Guide

> **Read this first.** The repository as shipped is a **demo**: a single-host
> `docker compose` stack with seeded data and weak demo credentials. It is great
> for development and showcasing, but it is **not safe to put real patient data
> (PHI) into as-is.** This guide explains, concretely, how to take it to a
> production-grade deployment and *why* each change matters.

---

## 1. The gap: demo vs production

| Concern | Demo (this repo) | Production target |
|---------|------------------|-------------------|
| Hosting | one machine, `docker compose` | Orchestrated, multi-replica (Kubernetes / Azure Container Apps / ECS) |
| Database | Postgres container + local volume | **Managed** Postgres (Azure DB for PostgreSQL, RDS) — HA, backups, encryption |
| Keycloak | `start-dev`, realm auto-imported with demo users | `start` (prod mode), external DB, HTTPS, realm via IaC, no demo users |
| Secrets | `.env` file in the repo folder | **Secret manager** (Azure Key Vault / AWS Secrets Manager), injected at runtime |
| LLM (Azure OpenAI) | API key in `.env` | Key in vault, **BAA signed**, **data-retention disabled**, private networking |
| TLS | none (plain HTTP) | TLS everywhere (ingress / gateway + managed certs) |
| Networking | all ports published to host | Private subnets; only the frontend/ingress is public; DB + MCP internal-only |
| Observability | local Prometheus/Tempo/Grafana | Managed metrics/traces + **alerting** on-call |
| Passwords | `Boss`, `admin/admin` | Strong, unique, rotated; **MFA** for admins |
| CI/CD | manual `docker compose up` | Pipeline: build → test → **eval** → scan → deploy |

---

## 2. Target production architecture

```mermaid
flowchart TD
    User["👤 Users (browser)"]
    CDN["🌐 CDN / WAF"]
    ING["🔀 Ingress / API Gateway<br/>(TLS, rate-limit, routing)"]

    subgraph CLUSTER["☸️ Container platform (K8s / Container Apps)"]
        FE["Frontend (N replicas)"]
        BE["Backend (N replicas)<br/>autoscaled"]
        MCP["MCP server (N replicas)"]
    end

    KC["🔐 Keycloak (prod mode, HA)"]
    VAULT["🔑 Secret manager"]
    DB[("🗄 Managed PostgreSQL<br/>HA · backups · encrypted")]
    LLM["🧠 Azure OpenAI<br/>BAA · no-retention · private endpoint"]
    OBS["📊 Managed observability<br/>metrics · traces · alerts"]

    User --> CDN --> ING
    ING --> FE
    ING --> KC
    FE --> ING --> BE
    BE --> KC
    BE --> MCP
    BE --> DB
    MCP --> DB
    BE --> LLM
    BE -.metrics/traces.-> OBS
    BE -. reads secrets .-> VAULT
    KC --> DB
```

Everything that touches PHI (backend, MCP, DB, Keycloak) lives in **private
networking**; only the ingress is internet-facing.

---

## 3. Compliance — before any real PHI

Handling Protected Health Information triggers legal obligations (HIPAA in the
US, GDPR in the EU/UK, etc.). At minimum:

1. **Sign a BAA** (Business Associate Agreement) with every processor that can
   see PHI — including your cloud provider and **Azure OpenAI** (Microsoft offers
   this under their HIPAA/BAA coverage).
2. **Disable LLM data retention.** Azure OpenAI logs prompts/completions for
   abuse monitoring by default; for PHI you must apply for the
   **"limited/no data logging"** exception so your prompts are **not stored or
   human-reviewed**. Until approved, do not send real PHI.
3. **Encryption** — at rest (DB, backups, storage) and in transit (TLS 1.2+).
4. **Data lifecycle** — define retention periods, and implement **erasure**
   (right-to-be-forgotten) and export workflows.
5. **Audit** — keep the `audit_log` immutable and retained per policy; log access
   to PHI.
6. **DPIA / risk assessment** and an incident-response / breach-notification plan.
7. **Least privilege** — staff and services only access the minimum PHI needed
   (this app already masks per role; enforce the same at the org level).

> ⚠️ Don't send real PHI to any LLM until the BAA **and** no-retention are in place.

---

## 4. Step-by-step path to production

### Step 1 — Externalize configuration & secrets
- Remove all secrets from `.env`; store them in a **secret manager**.
- Inject at runtime (env vars from vault, or mounted secret files).
- Rotate the Azure key, Keycloak admin password, and DB password.

### Step 2 — Managed PostgreSQL
- Provision a managed instance (HA, automated backups + PITR, encryption).
- Run `schema.sql` via a **migration tool** (Alembic / Flyway) — not the
  demo init-script mount. **Do not load `seed.sql`** (demo data).
- Put a pooler (PgBouncer) in front if you scale the backend widely.

### Step 3 — Harden Keycloak
- Run in production mode: `kc.sh start` (not `start-dev`).
- Use the managed Postgres as Keycloak's store; set `KC_HOSTNAME`, `KC_PROXY=edge`,
  and serve over HTTPS.
- Manage the realm via IaC (Terraform `keycloak` provider) — **remove demo users**,
  enforce password policy + **MFA** for `admin`/`agent` roles.

### Step 4 — Containerize for orchestration
- Pin image digests (no `:latest`), run as **non-root**, read-only root FS.
- Add **liveness/readiness probes** (use `/health`).
- Scan images (Trivy/Grype) in CI; fail on high/critical CVEs.
- Backend: run with multiple workers (e.g. `uvicorn`/`gunicorn` workers) and set
  request **timeouts**.

### Step 5 — Deploy to a platform
Pick one:
- **Kubernetes** (AKS/EKS/GKE) — Deployments + HPA (autoscaling) + Services +
  Ingress (nginx/Traefik) + cert-manager for TLS + NetworkPolicies.
- **Azure Container Apps** / **AWS ECS Fargate** — simpler managed containers with
  built-in scaling and ingress.

Expose **only** the frontend/ingress publicly; keep backend, MCP, DB, Keycloak
on the private network.

### Step 6 — Edge: TLS, gateway, WAF
- Terminate **TLS** at the ingress/gateway.
- Add **rate limiting**, request-size limits, and security headers.
- Restrict **CORS** to your real frontend origin (currently `localhost:3000`).
- Optionally a **WAF** in front.

### Step 7 — Observability + alerting
- Ship metrics/traces to a managed backend (Azure Monitor, Grafana Cloud, Datadog)
  or run the Prometheus/Tempo/Grafana stack with persistent storage + auth.
- Add **alerts**: high 5xx rate, p95 latency, LLM error/timeout rate, DB
  saturation, pod restarts.
- Centralize logs as **structured JSON**; ensure **no PII is logged**.

### Step 8 — CI/CD
A pipeline on every PR/merge:
```
build → unit tests → image scan → deploy to staging
      → run evals/run_eval.py (must pass 5/5) → manual approval → production
```
The eval already exits non-zero on failure, so it gates releases out of the box.

---

## 5. Application changes for production

These are concrete code/config edits to make before go-live:

- **CORS**: in `backend/app/main.py`, replace `allow_origins=["http://localhost:3000"]`
  with your production domain(s).
- **API docs**: disable or protect Swagger (`/docs`, `/redoc`) in prod, or put it
  behind auth.
- **Frontend env**: set `NEXT_PUBLIC_*` to the production URLs (HTTPS).
- **Rate limiting**: add per-IP/user limits (gateway, or `slowapi` in FastAPI).
- **LLM resilience**: timeouts, retries with backoff, and a circuit breaker around
  Azure OpenAI; fall back to a graceful message (the agent already refuses safely
  on filter/error — extend this to timeouts).
- **Remove demo data path**: drop the `./database:/docker-entrypoint-initdb.d`
  mount; use migrations instead.
- **Logging**: switch to structured logs; scrub PII; set `LOG_LEVEL=info` or higher.

---

## 6. Reliability & scaling

- The **backend, MCP, and frontend are stateless** → scale horizontally behind a
  load balancer. Agent conversation state lives in Postgres (checkpointer), so any
  replica can serve any request.
- Size Postgres connections (pool) for your replica count; add PgBouncer if needed.
- Define **backups + tested restores** and a **DR runbook** (RTO/RPO targets).
- Add graceful shutdown (drain in-flight requests on deploy).

---

## 7. Go-live checklist (condensed)

- [ ] BAA signed; Azure OpenAI **no-retention** approved
- [ ] All demo creds replaced; secrets in a vault; MFA for admins
- [ ] Managed Postgres (HA, backups, encryption); migrations, no seed data
- [ ] Keycloak in prod mode, HTTPS, realm via IaC, demo users removed
- [ ] TLS everywhere; CORS locked down; rate limiting + WAF
- [ ] Private networking (only ingress public)
- [ ] Images pinned, non-root, scanned; probes configured
- [ ] Observability + **alerting** live; structured logs, no PII
- [ ] CI/CD with eval + tests gating production
- [ ] Backups tested; DR runbook; incident-response plan

---

When the boxes above are checked, the same codebase you built here runs as a
hardened, compliant, horizontally-scalable service. The architecture doesn't
change — you're swapping demo plumbing (compose, local volumes, `.env`, demo
users) for managed, secured, automated equivalents.