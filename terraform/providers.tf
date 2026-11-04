provider "aws" {
  region = var.aws_region
  # Credentials via environment: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
  # Or via ~/.aws/credentials
}
