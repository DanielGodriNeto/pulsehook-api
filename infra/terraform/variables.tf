variable "aws_region" {
  type        = string
  description = "AWS region for Free Tier deployment."
  default     = "us-east-1"
}

variable "project_name" {
  type        = string
  description = "Resource prefix for PulseHook infrastructure."
  default     = "pulsehook-api"
}

variable "github_owner" {
  type        = string
  description = "GitHub username or organization allowed to assume the OIDC role."
  default     = "DanielGodriNeto"
}

variable "github_repo" {
  type        = string
  description = "GitHub repository name allowed to assume the OIDC role."
  default     = "pulsehook-api"
}

variable "create_oidc_provider" {
  type        = bool
  description = "Set to false if the AWS account already has the GitHub OIDC provider registered."
  default     = true
}

variable "create_ec2" {
  type        = bool
  description = "Provision an optional Free Tier EC2 instance running Docker Compose."
  default     = false
}

variable "ec2_instance_type" {
  type        = string
  description = "EC2 instance type (Free Tier eligible)."
  default     = "t3.micro"
}
