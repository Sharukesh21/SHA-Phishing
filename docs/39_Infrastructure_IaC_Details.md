# 39 — Infrastructure as Code (Terraform & K8s)

## Source: `infrastructure/terraform/main.tf`

## Overview
The project is built to be deployed on AWS using Terraform for infrastructure provisioning and Kubernetes (Helm) for orchestration. The Terraform code reveals crucial architectural decisions about how the system scales.

---

## AWS VPC & Networking
```hcl
module "vpc" { ... }
```
- **CIDR Block:** `10.0.0.0/16`
- **Subnets:** Private (`10.0.1.0/24`, `10.0.2.0/24`) and Public (`10.0.101.0/24`, `10.0.102.0/24`) across two Availability Zones for high availability.
- **NAT Gateway:** A single NAT gateway is enabled, allowing resources in the private subnets (like the Celery workers and databases) to access the internet (to query VirusTotal/GSB) without being exposed to inbound internet traffic.

---

## Kubernetes (AWS EKS) Architecture
The cluster (`sha-v2-cluster`, EKS v1.27) uses two distinct Node Groups. This perfectly maps to the Celery queue architecture we saw in the backend.

### Node Group 1: `api_workers`
```hcl
api_workers = {
  instance_types = ["t3.medium"]
  min_size = 2, max_size = 10
}
```
- **Purpose:** Runs the lightweight Flask API Gateway, Redis, and the default Celery queue.
- **Why t3.medium?** API requests are mostly I/O bound (waiting for databases or APIs), requiring moderate CPU/RAM.

### Node Group 2: `browser_workers`
```hcl
browser_workers = {
  instance_types = ["t3.xlarge"]
  min_size = 1, max_size = 5
  labels = { role = "browser-worker" }
}
```
- **Purpose:** Dedicated exclusively to the `sha.visual` Celery queue running Playwright headless browsers.
- **Why t3.xlarge?** Headless Chrome instances are memory-hungry. A `t3.xlarge` has 16GB of RAM, easily supporting the `Semaphore(3)` limit per pod without OOM crashing.
- **Node Affinity:** The Kubernetes deployments (in the Helm charts) use nodeSelectors matching `role = "browser-worker"` to ensure Playwright pods ONLY schedule on these expensive, high-memory nodes, keeping the API nodes safe.

---

## Observability Infrastructure

- **ClickHouse:** `infrastructure/clickhouse/schema.sql` defines the OLAP schema for high-speed analytical queries on millions of scan events.
- **Prometheus Rules:** `infrastructure/k8s/monitoring/prometheus-rules.yaml` defines alerting thresholds (e.g., if worker queue depth > threshold, or if phishing detection rate spikes, an alert is fired).

---

## Interview Answer
> *"For production deployment, I wrote Terraform to provision an AWS EKS cluster with two separate node groups. The Flask API runs on lightweight t3.medium nodes, but the Playwright visual scanners are isolated on high-memory t3.xlarge nodes using Kubernetes Node Affinity. This infrastructure-level isolation guarantees that no matter how many headless browsers spawn, they can never consume the RAM needed by the API server."*
