# Inference North Star — Enterprise VPC Terraform Module

## What This Module Builds (Plain-English Overview)

**Terraform** is a tool that reads text configuration files and automatically creates cloud networking and security infrastructure on Amazon Web Services (AWS).

This Terraform module creates a private, isolated network foundation for **Inference North Star** (the production platform that runs AI text-generation requests and stores tamper-evident audit records). Every resource in this module is configured so that servers running inside it cannot be reached from the public internet and cannot send data out to the public internet—an isolation model called **air-gapped** (`air_gapped_mode = true`).

## Provisioned Resources

Below is what each cloud resource physically does when Terraform creates it:

- **Private VPC (`aws_vpc.north_star`)**: A **VPC** (Virtual Private Cloud) is a fenced-off private network inside AWS dedicated to your organization. Internal name lookup (DNS hostnames and DNS resolution) is enabled so servers can find each other by name, and **no public internet gateway** is attached, so there is no network path to or from the public internet.
- **Private Subnets (`private_a`, `private_b`)**: Subnets are smaller address blocks inside the private network. Creating two subnets in two separate physical data-center rooms (Availability Zones, or multi-AZ) keeps the platform running if one room loses power or connectivity. Both subnets enforce `map_public_ip_on_launch = false`, which guarantees that no server started inside them is ever given a public internet address.
- **KMS Customer-Managed Key (`aws_kms_key.evidence_store`)**: **KMS** (AWS Key Management Service) is a managed encryption vault that creates and protects secret keys. This key scrambles stored evidence receipts and SQLite database volumes on disk so the files cannot be read if storage is copied. Automatic annual key replacement is turned on (`enable_key_rotation = true`).
- **Air-Gapped Security Group (`aws_security_group.gateway_sg`)**: A Security Group is a virtual firewall wrapped around the gateway servers. It permits incoming network connections (TCP ingress) on port `8765` only from addresses inside the private network (`var.vpc_cidr`), and restricts all outgoing connections (egress) strictly to `var.vpc_cidr`. There are zero public internet (`0.0.0.0/0`) egress rules.
- **Private VPC Interface Endpoints**: Direct private links inside AWS to `com.amazonaws.${var.region}.ecr.api` (AWS container image storage) and `com.amazonaws.${var.region}.s3` (AWS file storage). These links let servers download software packages and store encrypted backups without ever sending data across the public internet.

## Usage

To include this private network module inside a larger Terraform project, pass the AWS region, private IP address range (`vpc_cidr`), air-gapped flag, environment label, and cluster name:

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

Run these four commands from the repository root to download the AWS plugin (`terraform init`), preview every resource before anything is created (`terraform plan`), and build the private network (`terraform apply`):

```bash
cd deploy/terraform
terraform init
terraform plan -var="region=us-east-1" -var="environment=prod"
terraform apply -var="region=us-east-1" -var="environment=prod"
```

## Outputs

After `terraform apply` finishes, Terraform prints these four identifiers so other deployment tools (such as Kubernetes or key-rotation scripts) can connect to the newly built resources:

| Name | Description |
| --- | --- |
| `vpc_id` | Unique AWS identifier of the isolated private network (`aws_vpc.north_star`) |
| `private_subnet_ids` | List of the two private subnet identifiers (`private_a` and `private_b`) |
| `gateway_security_group_id` | Unique identifier of the air-gapped gateway firewall (`aws_security_group.gateway_sg`) |
| `kms_key_arn` | Amazon Resource Name (unique address) of the KMS encryption key for the evidence store |
