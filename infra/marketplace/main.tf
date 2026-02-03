# Backtrack Marketplace - Cloud Deployment Templates
#
# This directory contains deployment templates and configurations for
# AWS Marketplace and GCP Marketplace listings.

terraform {
  required_version = ">= 1.5.0"
}

variable "deployment_name" {
  description = "Name for the Backtrack deployment"
  type        = string
  default     = "backtrack"
}

variable "region" {
  description = "Cloud region for deployment"
  type        = string
}

variable "instance_type" {
  description = "Instance type for compute resources"
  type        = string
}

variable "enable_gpu" {
  description = "Enable GPU instances for inference"
  type        = bool
  default     = false
}

variable "storage_size_gb" {
  description = "Storage size in GB"
  type        = number
  default     = 100
}

variable "replicas" {
  description = "Number of replicas for high availability"
  type        = number
  default     = 2
}

variable "enable_monitoring" {
  description = "Enable monitoring and alerting"
  type        = bool
  default     = true
}

variable "enable_backup" {
  description = "Enable automated backups"
  type        = bool
  default     = true
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default     = {}
}

# Outputs for both AWS and GCP modules
output "endpoint" {
  description = "API endpoint URL"
  value       = ""
}

output "dashboard_url" {
  description = "Admin dashboard URL"
  value       = ""
}

output "status" {
  description = "Deployment status"
  value       = "deployed"
}
