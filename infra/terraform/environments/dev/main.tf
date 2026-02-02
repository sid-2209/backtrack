# Backtrack Development Environment

terraform {
  required_version = ">= 1.5.0"
  
  backend "s3" {
    bucket         = "backtrack-terraform-state"
    key            = "dev/terraform.tfstate"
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
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }
}

# Variables
variable "project" {
  default = "backtrack"
}

variable "environment" {
  default = "dev"
}

locals {
  name = "${var.project}-${var.environment}"
}

# VPC
module "vpc" {
  source = "../../modules/vpc"
  
  name = local.name
  cidr = "10.0.0.0/16"
  
  azs              = ["us-west-2a", "us-west-2b"]
  private_subnets  = ["10.0.1.0/24", "10.0.2.0/24"]
  public_subnets   = ["10.0.101.0/24", "10.0.102.0/24"]
  database_subnets = ["10.0.201.0/24", "10.0.202.0/24"]
}

# EKS
module "eks" {
  source = "../../modules/eks"
  
  name               = local.name
  kubernetes_version = "1.29"
  vpc_id             = module.vpc.vpc_id
  subnet_ids         = module.vpc.private_subnet_ids
  enable_gpu_nodes   = false  # No GPU in dev
}

# Database (smaller instance for dev)
module "database" {
  source = "../../modules/database"
  
  name         = local.name
  vpc_id       = module.vpc.vpc_id
  subnet_group = module.vpc.database_subnet_group
  
  instance_class        = "db.t4g.medium"
  allocated_storage     = 20
  max_allocated_storage = 100
  
  allowed_security_groups = []  # Will be updated after EKS
}

# Cache (smaller for dev)
module "cache" {
  source = "../../modules/cache"
  
  name       = local.name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
  
  node_type       = "cache.t4g.micro"
  num_cache_nodes = 1
  
  allowed_security_groups = []
}

# Storage
module "storage" {
  source = "../../modules/storage"
  
  name              = "${local.name}-storage"
  enable_versioning = false  # Disable in dev to save costs
}

# Outputs
output "vpc_id" {
  value = module.vpc.vpc_id
}

output "eks_cluster_name" {
  value = module.eks.cluster_name
}

output "eks_cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "database_endpoint" {
  value     = module.database.endpoint
  sensitive = true
}

output "redis_endpoint" {
  value = module.cache.endpoint
}

output "s3_bucket" {
  value = module.storage.bucket_name
}
