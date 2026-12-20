variable "region" {
  description = "AWS region for the Inference North Star enterprise VPC deployment."
  type        = string
  default     = "us-east-1"
}

variable "vpc_cidr" {
  description = "CIDR block for the isolated private VPC."
  type        = string
  default     = "10.42.0.0/16"
}

variable "air_gapped_mode" {
  description = "Enforce strict air-gapped network isolation with internal-only VPC egress."
  type        = bool
  default     = true
}

variable "environment" {
  description = "Deployment environment label (e.g., prod, staging)."
  type        = string
  default     = "prod"
}

variable "cluster_name" {
  description = "Logical cluster name used for resource naming and tagging."
  type        = string
  default     = "inference-north-star"
}
