# Inference North Star — Enterprise VPC Terraform Module

Production-ready AWS Terraform module provisioning an isolated, air-gapped VPC foundation for **Inference North Star**.

## Provisioned Resources

- **Private VPC (`aws_vpc.north_star`)**: DNS hostnames and DNS resolution enabled, no public internet gateway.
- **Private Subnets (`private_a`, `private_b`)**: Multi-AZ subnets with `map_public_ip_on_launch = false`.
- **KMS Customer-Managed Key (`aws_kms_key.evidence_store`)**: Annual key rotation enabled (`enable_key_rotation = true`) for encrypting evidence receipts and SQLite state volumes at rest.
- **Air-Gapped Security Group (`aws_security_group.gateway_sg`)**: Allows TCP ingress on port `8765` exclusively from `var.vpc_cidr` and restricts all egress strictly to `var.vpc_cidr` (zero public `0.0.0.0/0` egress).
- **Private VPC Interface Endpoints**: `com.amazonaws.${var.region}.ecr.api` and `com.amazonaws.${var.region}.s3` for private container image pulls without traversing the public internet.

## Usage

```hcl
module "inference_north_star_vpc" {
  source = "./deploy/terraform"

  region          = "us-east-1"
  vpc_cidr        = "10.42.0.0/16"
  air_gapped_mode = true
  environment     = "prod"
  cluster_name    = "inference-north-star"
}
```

## Quick Start

```bash
cd deploy/terraform
terraform init
terraform plan -var="region=us-east-1" -var="environment=prod"
terraform apply -var="region=us-east-1" -var="environment=prod"
```

## Outputs

| Name | Description |
| --- | --- |
| `vpc_id` | ID of the isolated private VPC |
| `private_subnet_ids` | List of the two private subnet IDs |
| `gateway_security_group_id` | ID of the air-gapped gateway security group |
| `kms_key_arn` | ARN of the evidence store KMS key |
