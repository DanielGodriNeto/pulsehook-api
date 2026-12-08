# AWS Free Tier Infrastructure & GitHub OIDC

This directory provisions the cloud foundation for `pulsehook-api` without storing static `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` credentials in GitHub.

## How OIDC Authentication Works

```mermaid
sequenceDiagram
    participant GH as GitHub Actions Runner
    participant OIDC as GitHub OIDC Provider
    participant STS as AWS STS
    participant S3 as AWS S3 (Artifacts)

    GH->>OIDC: Request signed JWT (sub=repo:DanielGodriNeto/pulsehook-api:ref:refs/heads/main)
    OIDC-->>GH: Short-lived OIDC JWT
    GH->>STS: AssumeRoleWithWebIdentity(RoleArn, JWT)
    STS-->>GH: Temporary credentials (AWS_SESSION_TOKEN, 1h TTL)
    GH->>S3: Upload release manifest to releases/<tag>.json
```

## Security Controls Applied

- **Scoped Trust Policy:** Only `refs/heads/main` and `refs/tags/v*` from `DanielGodriNeto/pulsehook-api` can assume the IAM role. Pull requests from forks are denied.
- **Least-Privilege Permissions:** S3 write access is restricted to the `releases/*` prefix of the project bucket.
- **Private S3 by Default:** `BlockPublicAcls`, `BlockPublicPolicy`, `IgnorePublicAcls`, `RestrictPublicBuckets` are all enabled alongside `AES256` encryption and 30-day noncurrent version expiration (Free Tier friendly).
- **Zero Exposed SSH on EC2:** Security Group allows only `80/tcp` (redirect) and `443/tcp` (TLS 1.3); administrative shell uses AWS SSM Session Manager with IMDSv2 (`http_tokens = "required"`).

## Provisioning Options

### Option A: Terraform
```bash
cd infra/terraform
terraform init
terraform apply -var="create_ec2=false"
```

### Option B: AWS CloudFormation
Deploy `infra/cloudformation/oidc-s3-free-tier.yaml` via AWS Console or CLI, then save the output `GitHubRoleArn` as repository secret `AWS_ROLE_ARN` and optionally set repository variable `AWS_ARTIFACTS_BUCKET`.
