# POLARGRID Terraform Infrastructure Guide

> **⚠️ IMPORTANT: No automatic apply is performed. Always review `terraform plan` output before running `terraform apply`.**

## Architecture Overview

The POLARGRID Terraform configuration provisions the following AWS resources:

| Resource | Type | Purpose |
|---|---|---|
| VPC | `aws_vpc` | Isolated network `10.0.0.0/16` |
| Public Subnet | `aws_subnet` | App and monitoring servers (`10.0.1.0/24`) |
| Private Subnets A/B | `aws_subnet` | RDS PostgreSQL (multi-AZ subnet group) |
| Internet Gateway | `aws_internet_gateway` | Internet access for public subnet |
| Route Table | `aws_route_table` | Routes public traffic to IGW |
| App Security Group | `aws_security_group` | Allows 80, 443, 22, NRPE 5666 |
| Monitoring Security Group | `aws_security_group` | Allows 22 and 80 (internal only) |
| RDS Security Group | `aws_security_group` | Allows 5432 from app SG only |
| EC2 App Server | `aws_instance` | Runs Django + Gunicorn + Nginx |
| EC2 Monitoring Server | `aws_instance` | Runs Nagios |
| RDS PostgreSQL 16 | `aws_db_instance` | Managed PostgreSQL (`db.t3.micro`) |
| SSH Key Pair | `aws_key_pair` | EC2 SSH access (optional) |

## Prerequisites

- [Terraform](https://developer.hashicorp.com/terraform/install) >= 1.9.0 installed
- AWS credentials configured:
  ```bash
  export AWS_ACCESS_KEY_ID=your_access_key
  export AWS_SECRET_ACCESS_KEY=your_secret_key
  export AWS_DEFAULT_REGION=ap-south-1
  ```
  Or configure `~/.aws/credentials` via `aws configure`
- An SSH key pair (optional but recommended)

## Required Variables

Create a `terraform.tfvars` file (never commit to git):

```hcl
db_password    = "your-secure-db-password"
ssh_public_key = "ssh-rsa AAAA..."   # optional
aws_region     = "ap-south-1"        # default
```

## Workflow

### 1. Initialize

```bash
cd terraform/
terraform init
```

Downloads the AWS provider and initialises the backend.

### 2. Plan (ALWAYS do this first)

```bash
terraform plan -var-file=terraform.tfvars -out=polargrid.tfplan
```

Review every resource that will be **created**, **modified**, or **destroyed** before proceeding.

### 3. Apply

```bash
# Only after reviewing the plan
terraform apply polargrid.tfplan
```

Note the outputs:
```
app_server_public_ip      = "x.x.x.x"
monitoring_server_public_ip = "y.y.y.y"
app_url                   = "http://x.x.x.x"
db_endpoint               = <sensitive>
```

### 4. Destroy (teardown)

```bash
terraform destroy -var-file=terraform.tfvars
```

⚠️ This will permanently delete all provisioned resources including the RDS database.

## State Management

For team environments, use an **S3 backend** to share state:

```hcl
# Add to versions.tf
terraform {
  backend "s3" {
    bucket         = "your-terraform-state-bucket"
    key            = "polargrid/terraform.tfstate"
    region         = "ap-south-1"
    encrypt        = true
    dynamodb_table = "terraform-state-lock"
  }
}
```

Create the S3 bucket and DynamoDB table before running `terraform init`.

## Required Environment Variables (CI/CD)

```bash
AWS_ACCESS_KEY_ID        # AWS access key
AWS_SECRET_ACCESS_KEY    # AWS secret key
AWS_DEFAULT_REGION       # e.g. ap-south-1
TF_VAR_db_password       # Database password
TF_VAR_ssh_public_key    # SSH public key content
```

## Security Notes

- The SSH ingress rule (`0.0.0.0/0`) should be restricted to your office/home IP in production
- The `db_password` variable is marked `sensitive = true` and will not appear in logs
- The `db_endpoint` output is `sensitive = true`
- RDS is in a private subnet and not publicly accessible
