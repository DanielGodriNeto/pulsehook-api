output "artifacts_bucket_name" {
  description = "Private S3 bucket for release manifests and build artifacts."
  value       = aws_s3_bucket.artifacts.id
}

output "github_oidc_role_arn" {
  description = "Set this ARN as the GitHub repository secret AWS_ROLE_ARN."
  value       = aws_iam_role.github_deploy.arn
}

output "ec2_public_ip" {
  description = "Public IP of the optional EC2 host when create_ec2 = true."
  value       = var.create_ec2 ? aws_instance.app[0].public_ip : null
}
