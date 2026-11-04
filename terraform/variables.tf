variable "aws_region" {
  description = "AWS region to deploy POLARGRID infrastructure"
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Project name prefix for all resources"
  type        = string
  default     = "polargrid"
}

variable "app_instance_type" {
  description = "EC2 instance type for application server"
  type        = string
  default     = "t3.small"
}

variable "monitoring_instance_type" {
  description = "EC2 instance type for Nagios monitoring server"
  type        = string
  default     = "t3.micro"
}

variable "db_password" {
  description = "PostgreSQL database password"
  type        = string
  sensitive   = true
}

variable "ssh_public_key" {
  description = "SSH public key for EC2 access"
  type        = string
  default     = ""
}

variable "ami_id" {
  description = "Ubuntu 24.04 LTS AMI ID (region-specific)"
  type        = string
  default     = "ami-0f58b397bc5c1f2e8"  # Ubuntu 24.04 ap-south-1
}
