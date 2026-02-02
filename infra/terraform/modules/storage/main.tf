# S3 Storage Module for Backtrack

variable "name" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}

variable "enable_versioning" {
  type    = bool
  default = true
}

variable "lifecycle_rules" {
  type = list(object({
    id      = string
    prefix  = string
    enabled = bool
    
    transition_days          = optional(number)
    transition_storage_class = optional(string)
    
    expiration_days = optional(number)
  }))
  
  default = [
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
    }
  ]
}

# S3 Bucket
resource "aws_s3_bucket" "main" {
  bucket = var.name
  
  tags = var.tags
}

# Block public access
resource "aws_s3_bucket_public_access_block" "main" {
  bucket = aws_s3_bucket.main.id
  
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Versioning
resource "aws_s3_bucket_versioning" "main" {
  bucket = aws_s3_bucket.main.id
  
  versioning_configuration {
    status = var.enable_versioning ? "Enabled" : "Disabled"
  }
}

# Encryption
resource "aws_s3_bucket_server_side_encryption_configuration" "main" {
  bucket = aws_s3_bucket.main.id
  
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

# Lifecycle rules
resource "aws_s3_bucket_lifecycle_configuration" "main" {
  bucket = aws_s3_bucket.main.id
  
  dynamic "rule" {
    for_each = var.lifecycle_rules
    
    content {
      id     = rule.value.id
      status = rule.value.enabled ? "Enabled" : "Disabled"
      
      filter {
        prefix = rule.value.prefix
      }
      
      dynamic "transition" {
        for_each = rule.value.transition_days != null ? [1] : []
        
        content {
          days          = rule.value.transition_days
          storage_class = rule.value.transition_storage_class
        }
      }
      
      dynamic "expiration" {
        for_each = rule.value.expiration_days != null ? [1] : []
        
        content {
          days = rule.value.expiration_days
        }
      }
    }
  }
}

# CORS configuration for direct uploads
resource "aws_s3_bucket_cors_configuration" "main" {
  bucket = aws_s3_bucket.main.id
  
  cors_rule {
    allowed_headers = ["*"]
    allowed_methods = ["GET", "PUT", "POST", "HEAD"]
    allowed_origins = ["*"]  # Restrict in production
    expose_headers  = ["ETag"]
    max_age_seconds = 3000
  }
}

# IAM policy for EKS pods
resource "aws_iam_policy" "s3_access" {
  name        = "${var.name}-s3-access"
  description = "Allow access to Backtrack S3 bucket"
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket",
        ]
        Resource = [
          aws_s3_bucket.main.arn,
          "${aws_s3_bucket.main.arn}/*",
        ]
      }
    ]
  })
  
  tags = var.tags
}

# Outputs
output "bucket_name" {
  value = aws_s3_bucket.main.id
}

output "bucket_arn" {
  value = aws_s3_bucket.main.arn
}

output "bucket_regional_domain" {
  value = aws_s3_bucket.main.bucket_regional_domain_name
}

output "access_policy_arn" {
  value = aws_iam_policy.s3_access.arn
}
