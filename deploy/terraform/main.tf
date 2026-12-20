terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

locals {
  common_tags = {
    Project     = var.cluster_name
    Environment = var.environment
    AirGapped   = tostring(var.air_gapped_mode)
    ManagedBy   = "terraform"
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_vpc" "north_star" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-vpc"
  })
}

resource "aws_subnet" "private_a" {
  vpc_id                  = aws_vpc.north_star.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 1)
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = false

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-private-a"
    Tier = "private"
  })
}

resource "aws_subnet" "private_b" {
  vpc_id                  = aws_vpc.north_star.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 2)
  availability_zone       = data.aws_availability_zones.available.names[1]
  map_public_ip_on_launch = false

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-private-b"
    Tier = "private"
  })
}

resource "aws_kms_key" "evidence_store" {
  description             = "CMK for encrypting ${var.cluster_name} evidence receipts and SQLite state volumes at rest."
  deletion_window_in_days = 30
  enable_key_rotation     = true

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-evidence-kms"
  })
}

resource "aws_kms_alias" "evidence_store" {
  name          = "alias/${var.cluster_name}-${var.environment}-evidence-store"
  target_key_id = aws_kms_key.evidence_store.key_id
}

resource "aws_security_group" "gateway_sg" {
  name        = "${var.cluster_name}-${var.environment}-gateway-sg"
  description = "Air-gapped security group for Inference North Star gateway (port 8765 internal-only)."
  vpc_id      = aws_vpc.north_star.id

  ingress {
    description = "Gateway API ingress strictly from private VPC CIDR"
    from_port   = 8765
    to_port     = 8765
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    description = "Strict VPC-internal egress only (no public internet egress)"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [var.vpc_cidr]
  }

  lifecycle {
    precondition {
      condition     = var.air_gapped_mode == true || var.air_gapped_mode == false
      error_message = "air_gapped_mode must be a valid boolean."
    }
  }

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-gateway-sg"
  })
}

resource "aws_security_group" "vpce_sg" {
  name        = "${var.cluster_name}-${var.environment}-vpce-sg"
  description = "Security group for private AWS VPC Interface Endpoints (ECR API and S3)."
  vpc_id      = aws_vpc.north_star.id

  ingress {
    description = "HTTPS ingress from private VPC CIDR to AWS interface endpoints"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    description = "Return traffic strictly within private VPC CIDR"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [var.vpc_cidr]
  }

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-vpce-sg"
  })
}

resource "aws_vpc_endpoint" "ecr_api" {
  vpc_id              = aws_vpc.north_star.id
  service_name        = "com.amazonaws.${var.region}.ecr.api"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [aws_subnet.private_a.id, aws_subnet.private_b.id]
  security_group_ids  = [aws_security_group.vpce_sg.id]
  private_dns_enabled = true

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-vpce-ecr-api"
  })
}

resource "aws_vpc_endpoint" "s3" {
  vpc_id              = aws_vpc.north_star.id
  service_name        = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [aws_subnet.private_a.id, aws_subnet.private_b.id]
  security_group_ids  = [aws_security_group.vpce_sg.id]
  private_dns_enabled = false

  tags = merge(local.common_tags, {
    Name = "${var.cluster_name}-${var.environment}-vpce-s3"
  })
}
