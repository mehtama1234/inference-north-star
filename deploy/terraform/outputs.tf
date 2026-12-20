output "vpc_id" {
  description = "ID of the isolated private Inference North Star VPC."
  value       = aws_vpc.north_star.id
}

output "private_subnet_ids" {
  description = "IDs of the two private subnets across availability zones."
  value       = [aws_subnet.private_a.id, aws_subnet.private_b.id]
}

output "gateway_security_group_id" {
  description = "ID of the air-gapped gateway security group."
  value       = aws_security_group.gateway_sg.id
}

output "kms_key_arn" {
  description = "ARN of the customer-managed KMS key for evidence receipts and SQLite state volumes."
  value       = aws_kms_key.evidence_store.arn
}
