# Cloud Deployment Architecture & Cost Estimate (GCP)

> **Status Note**: This document specifies the production Google Cloud Platform (GCP) target architecture and Terraform/gcloud deployment instructions. Cloud deployment is **not yet provisioned or verified** in this local repository; all local verification was performed against the local runtime and Docker Compose stack.

## Local-to-Cloud Service Mapping

| Local Service | Managed GCP Equivalent | Purpose |
|---|---|---|
| Next.js Frontend (`:3000`) | **Cloud Run** (Serverless Container) | Auto-scaling HTTPS web UI with Cloud CDN |
| FastAPI Backend (`:8000`) | **Cloud Run** (Min 1 instance) | Low-latency REST, SSE & WebSocket API |
| Apache Kafka | **Pub/Sub** or **Managed Service for Apache Kafka** | High-throughput vehicle telemetry ingestion |
| MinIO Bronze Lake | **Google Cloud Storage (GCS)** | Immutable partitioned Parquet/JSONL Bronze/Silver lake |
| PostgreSQL (OLTP + DW) | **Cloud SQL for PostgreSQL** + **BigQuery** | Cloud SQL for low-latency OLTP/alerts; BigQuery for petabyte-scale analytical warehouse & dbt |
| Apache Airflow | **Cloud Composer** (or Cloud Run Jobs + Cloud Scheduler) | Managed DAG orchestration |
| PySpark Processing | **Dataproc Serverless** | Auto-scaling Spark Bronze-to-Silver jobs |
| Logging & Metrics | **Cloud Logging & Cloud Monitoring** | Centralized logs, alert SLAs, and uptime checks |

## Deployment Steps (GCP Cloud Run + Cloud SQL + Artifact Registry)

1. Enable APIs: `run.googleapis.com`, `sqladmin.googleapis.com`, `artifactregistry.googleapis.com`, `pubsub.googleapis.com`, `bigquery.googleapis.com`, `secretmanager.googleapis.com`.
2. Store secrets (`JWT_SECRET_KEY`, `DATABASE_URL`, `SMTP_PASSWORD`, `SLACK_WEBHOOK_URL`) in **GCP Secret Manager**.
3. Build & push containers via GitHub Actions (`.github/workflows/ci.yml`):
   ```bash
   gcloud builds submit --tag us-central1-docker.pkg.dev/$PROJECT_ID/autocare/backend:latest -f docker/Dockerfile.backend .
   gcloud builds submit --tag us-central1-docker.pkg.dev/$PROJECT_ID/autocare/frontend:latest -f docker/Dockerfile.frontend .
   ```
4. Deploy Cloud Run services:
   ```bash
   gcloud run deploy autocare-backend \
     --image us-central1-docker.pkg.dev/$PROJECT_ID/autocare/backend:latest \
     --add-cloudsql-instances $PROJECT_ID:us-central1:autocare-pg \
     --set-secrets JWT_SECRET_KEY=autocare-jwt:latest,DATABASE_URL=autocare-db-url:latest \
     --region us-central1 --min-instances 1 --max-instances 10
   ```

## Estimated Monthly Cloud Cost (Assumptions Stated)

Assumptions for a **mid-size connected fleet pilot (5,000–25,000 active vehicles, ~5M telemetry events/month, 1M API requests/month, 100GB lakehouse storage)**:

| GCP Service | Sizing / Usage Assumption | Est. Monthly Cost (USD) |
|---|---|---:|
| **Cloud Run (Backend + Frontend)** | 2 vCPU / 2 GB RAM, min 1 instance warm, ~1M requests | \$65 – \$95 |
| **Cloud SQL (PostgreSQL 16)** | `db-custom-2-7680` (2 vCPU, 7.5 GB RAM), 50 GB SSD | \$95 – \$120 |
| **BigQuery** | 50 GB active storage + 500 GB/mo queried (dbt + BI) | \$10 – \$15 |
| **Google Cloud Storage** | 200 GB Standard/Nearline Bronze/Silver objects | \$5 |
| **Pub/Sub** | ~15 GB/month telemetry & diagnostic messages | \$8 – \$12 |
| **Cloud Scheduler + Cloud Run Jobs** | Hourly DQ + 4-hour ETL/ML batch (instead of full Cloud Composer) | \$15 – \$25 |
| **Cloud Monitoring & Secret Manager** | Logs (< 50 GB) + metrics + 10 secrets | \$10 – \$20 |
| **Total Estimated Monthly Cost** | *(Using Cloud Run Jobs + Scheduler)* | **\$208 – \$292 / month** |

> **Cost Optimization Note**: Using Cloud Composer (managed Airflow) adds ~\$300+/mo minimum for a small environment; for cost-sensitive deployments, scheduling containerized DAG steps via Cloud Scheduler + Cloud Run Jobs cuts orchestration cost by >90%.
