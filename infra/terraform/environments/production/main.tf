# Backtrack Production Environment

terraform {
  required_version = ">= 1.5.0"
  
  backend "s3" {
    bucket         = "backtrack-terraform-state"
    key            = "production/terraform.tfstate"
    region         = "us-west-2"
    encrypt        = true
    dynamodb_table = "backtrack-terraform-locks"
  }
}

provider "aws" {
  region = "us-west-2"
  
  default_tags {
    tags = {
      Project     = "backtrack"
      Environment = "production"
      ManagedBy   = "terraform"
    }
  }
}

# Variables
variable "project" {
  default = "backtrack"
}

variable "environment" {
  default = "production"
}

locals {
  name = "${var.project}-${var.environment}"
}

# VPC - Multi-AZ for HA
module "vpc" {
  source = "../../modules/vpc"
  
  name = local.name
  cidr = "10.0.0.0/16"
  
  azs              = ["us-west-2a", "us-west-2b", "us-west-2c"]
  private_subnets  = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
  public_subnets   = ["10.0.101.0/24", "10.0.102.0/24", "10.0.103.0/24"]
  database_subnets = ["10.0.201.0/24", "10.0.202.0/24", "10.0.203.0/24"]
}

# EKS - Production sized
module "eks" {
  source = "../../modules/eks"
  
  name               = local.name
  kubernetes_version = "1.29"
  vpc_id             = module.vpc.vpc_id
  subnet_ids         = module.vpc.private_subnet_ids
  enable_gpu_nodes   = true  # Enable GPU for embedding service
}

# Database - Production sized with HA
module "database" {
  source = "../../modules/database"
  
  name         = local.name
  vpc_id       = module.vpc.vpc_id
  subnet_group = module.vpc.database_subnet_group
  
  instance_class        = "db.r6g.xlarge"
  allocated_storage     = 200
  max_allocated_storage = 1000
  
  allowed_security_groups = []
}

# Cache - Production sized with HA
module "cache" {
  source = "../../modules/cache"
  
  name       = local.name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
  
  node_type       = "cache.r6g.large"
  num_cache_nodes = 3  # Multi-node for HA
  
  allowed_security_groups = []
}

# Storage - Production with full lifecycle
module "storage" {
  source = "../../modules/storage"
  
  name              = "${local.name}-storage"
  enable_versioning = true
  
  lifecycle_rules = [
    {
      id      = "archive-old-embeddings"
      prefix  = "embeddings/"
      enabled = true
      
      transition_days          = 90
      transition_storage_class = "STANDARD_IA"
    },
    {
      id      = "archive-old-images"
      prefix  = "images/"
      enabled = true
      
      transition_days          = 180
      transition_storage_class = "GLACIER"
    },
    {
      id      = "delete-temp"
      prefix  = "temp/"
      enabled = true
      
      expiration_days = 7
    }
  ]
}

# CloudWatch Alarms
resource "aws_cloudwatch_metric_alarm" "database_cpu" {
  alarm_name          = "${local.name}-database-cpu"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/RDS"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "Database CPU utilization is too high"
  
  dimensions = {
    DBInstanceIdentifier = local.name
  }
}

resource "aws_cloudwatch_metric_alarm" "cache_cpu" {
  alarm_name          = "${local.name}-cache-cpu"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/ElastiCache"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "Cache CPU utilization is too high"
  
  dimensions = {
    CacheClusterId = local.name
  }
}

# Outputs
output "vpc_id" {
  value = module.vpc.vpc_id
}

output "eks_cluster_name" {
  value = module.eks.cluster_name
}

output "eks_cluster_endpoint" {
  value     = module.eks.cluster_endpoint
  sensitive = true
}

output "database_endpoint" {
  value     = module.database.endpoint
  sensitive = true
}

output "database_secret_arn" {
  value     = module.database.secret_arn
  sensitive = true
}

output "redis_endpoint" {
  value     = module.cache.endpoint
  sensitive = true
}

output "s3_bucket" {
  value = module.storage.bucket_name
}
