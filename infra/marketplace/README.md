# Backtrack Marketplace Deployment

Production-ready deployment templates for AWS Marketplace and GCP Marketplace.

## Overview

This directory contains Terraform modules for deploying Backtrack on cloud marketplaces:

- **AWS Marketplace**: EKS, Aurora PostgreSQL, ElastiCache, S3
- **GCP Marketplace**: GKE, Cloud SQL, Memorystore, Cloud Storage

## Quick Start

### AWS Deployment

```bash
cd aws

# Initialize
terraform init

# Configure
cat > terraform.tfvars <<EOF
deployment_name = "my-backtrack"
region          = "us-west-2"
instance_type   = "m6i.xlarge"
enable_gpu      = true
min_nodes       = 2
max_nodes       = 10
EOF

# Deploy
terraform plan
terraform apply
```

### GCP Deployment

```bash
cd gcp

# Initialize
terraform init

# Configure
cat > terraform.tfvars <<EOF
project_id      = "my-gcp-project"
deployment_name = "my-backtrack"
region          = "us-central1"
machine_type    = "n2-standard-4"
enable_gpu      = true
min_nodes       = 2
max_nodes       = 10
EOF

# Deploy
terraform plan
terraform apply
```

## Architecture

### AWS

```
                           ┌─────────────────────────────────────────────────┐
                           │                     VPC                         │
                           │  ┌─────────────────────────────────────────────┐│
                           │  │            Private Subnets                  ││
                           │  │                                             ││
┌──────────┐    ┌─────┐    │  │  ┌─────────────┐     ┌─────────────────┐  ││
│  Users   │───▶│ ALB │───▶│  │  │    EKS      │────▶│  Aurora         │  ││
└──────────┘    └─────┘    │  │  │   Cluster   │     │  PostgreSQL     │  ││
                           │  │  │             │     └─────────────────┘  ││
                           │  │  │ ┌─────────┐ │     ┌─────────────────┐  ││
                           │  │  │ │ General │ │────▶│  ElastiCache    │  ││
                           │  │  │ │  Nodes  │ │     │  Redis          │  ││
                           │  │  │ └─────────┘ │     └─────────────────┘  ││
                           │  │  │             │                          ││
                           │  │  │ ┌─────────┐ │     ┌─────────────────┐  ││
                           │  │  │ │  GPU    │ │────▶│      S3         │  ││
                           │  │  │ │  Nodes  │ │     │    Storage      │  ││
                           │  │  │ └─────────┘ │     └─────────────────┘  ││
                           │  │  └─────────────┘                          ││
                           │  └─────────────────────────────────────────────┘│
                           └─────────────────────────────────────────────────┘
```

### GCP

```
                           ┌─────────────────────────────────────────────────┐
                           │                    VPC                          │
                           │  ┌─────────────────────────────────────────────┐│
                           │  │            Private Subnet                   ││
                           │  │                                             ││
┌──────────┐    ┌─────┐    │  │  ┌─────────────┐     ┌─────────────────┐  ││
│  Users   │───▶│ LB  │───▶│  │  │    GKE      │────▶│  Cloud SQL      │  ││
└──────────┘    └─────┘    │  │  │   Cluster   │     │  PostgreSQL     │  ││
                           │  │  │             │     └─────────────────┘  ││
                           │  │  │ ┌─────────┐ │     ┌─────────────────┐  ││
                           │  │  │ │ General │ │────▶│  Memorystore    │  ││
                           │  │  │ │  Nodes  │ │     │  Redis          │  ││
                           │  │  │ └─────────┘ │     └─────────────────┘  ││
                           │  │  │             │                          ││
                           │  │  │ ┌─────────┐ │     ┌─────────────────┐  ││
                           │  │  │ │  GPU    │ │────▶│  Cloud Storage  │  ││
                           │  │  │ │  Nodes  │ │     │                 │  ││
                           │  │  │ └─────────┘ │     └─────────────────┘  ││
                           │  │  └─────────────┘                          ││
                           │  └─────────────────────────────────────────────┘│
                           └─────────────────────────────────────────────────┘
```

## Configuration Options

### Common Variables

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `deployment_name` | string | "backtrack" | Name prefix for resources |
| `enable_gpu` | bool | false | Enable GPU node pool |
| `min_nodes` | number | 2 | Minimum node count |
| `max_nodes` | number | 10 | Maximum node count |
| `enable_monitoring` | bool | true | Enable cloud monitoring |
| `enable_backup` | bool | true | Enable automated backups |

### AWS-Specific

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `region` | string | "us-west-2" | AWS region |
| `instance_type` | string | "m6i.xlarge" | EKS node instance type |
| `gpu_instance_type` | string | "g5.xlarge" | GPU node instance type |
| `db_instance_class` | string | "db.r6g.large" | RDS instance class |
| `redis_node_type` | string | "cache.r6g.large" | ElastiCache node type |

### GCP-Specific

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `project_id` | string | required | GCP project ID |
| `region` | string | "us-central1" | GCP region |
| `machine_type` | string | "n2-standard-4" | GKE node machine type |
| `gpu_type` | string | "nvidia-tesla-t4" | GPU accelerator type |
| `db_tier` | string | "db-custom-4-16384" | Cloud SQL tier |
| `redis_memory_gb` | number | 4 | Memorystore memory in GB |

## Cost Estimates

### AWS (us-west-2)

| Component | Instance Type | Monthly Cost |
|-----------|---------------|--------------|
| EKS Control Plane | - | ~$73 |
| EKS Nodes (2x) | m6i.xlarge | ~$280 |
| Aurora PostgreSQL | db.serverless | ~$150 |
| ElastiCache Redis | cache.r6g.large | ~$250 |
| S3 Storage (100GB) | - | ~$2 |
| NAT Gateway | - | ~$90 |
| **Total** | | **~$845/mo** |

### GCP (us-central1)

| Component | Instance Type | Monthly Cost |
|-----------|---------------|--------------|
| GKE Management | - | $0 |
| GKE Nodes (2x) | n2-standard-4 | ~$240 |
| Cloud SQL | db-custom-4-16384 | ~$200 |
| Memorystore Redis | 4GB HA | ~$300 |
| Cloud Storage (100GB) | - | ~$2 |
| Cloud NAT | - | ~$45 |
| **Total** | | **~$787/mo** |

## Post-Deployment

### Install Backtrack Helm Chart

```bash
# Add Backtrack Helm repository
helm repo add backtrack https://charts.backtrack.dev
helm repo update

# Get cluster credentials
# AWS
aws eks update-kubeconfig --name $(terraform output -raw eks_cluster_name)
# GCP
gcloud container clusters get-credentials $(terraform output -raw gke_cluster_name)

# Install Backtrack
helm install backtrack backtrack/backtrack \
  --namespace backtrack \
  --create-namespace \
  --set database.host=$(terraform output -raw db_endpoint) \
  --set redis.host=$(terraform output -raw redis_endpoint) \
  --set storage.bucket=$(terraform output -raw storage_bucket)
```

### Verify Deployment

```bash
# Check pods
kubectl get pods -n backtrack

# Check services
kubectl get svc -n backtrack

# Get API endpoint
kubectl get ingress -n backtrack -o jsonpath='{.items[0].status.loadBalancer.ingress[0].hostname}'
```

## Security

### Network Security

- Private subnets for all workloads
- VPC peering for database access
- TLS encryption in transit
- Encryption at rest for all storage

### Access Control

- IAM roles for service accounts
- Workload Identity (GCP) / IRSA (AWS)
- Secrets in Secrets Manager
- RBAC for Kubernetes access

### Compliance

- SOC 2 Type II ready
- HIPAA eligible (with BAA)
- GDPR compliant
- Regular security patches

## Maintenance

### Backup & Recovery

```bash
# AWS - RDS automated backups enabled
# GCP - Cloud SQL automated backups enabled

# Manual snapshot
# AWS
aws rds create-db-cluster-snapshot \
  --db-cluster-identifier backtrack-db \
  --db-cluster-snapshot-identifier manual-backup-$(date +%Y%m%d)

# GCP
gcloud sql backups create \
  --instance=backtrack-db \
  --description="Manual backup $(date +%Y%m%d)"
```

### Scaling

```bash
# Scale nodes
# AWS
aws eks update-nodegroup-config \
  --cluster-name backtrack-eks \
  --nodegroup-name general-nodes \
  --scaling-config minSize=3,maxSize=15,desiredSize=5

# GCP
gcloud container clusters resize backtrack-gke \
  --node-pool general-pool \
  --num-nodes 5
```

## Cleanup

```bash
# Destroy all resources
terraform destroy

# Note: Some resources may have deletion protection enabled
# You may need to manually disable deletion protection first
```

## Support

- Documentation: https://docs.backtrack.dev
- GitHub Issues: https://github.com/backtrack/backtrack/issues
- Enterprise Support: support@backtrack.dev

## License

MIT License - See LICENSE file for details
