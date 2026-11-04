output "app_server_public_ip" {
  description = "Public IP of the POLARGRID application server"
  value       = aws_instance.app_server.public_ip
}

output "monitoring_server_public_ip" {
  description = "Public IP of the Nagios monitoring server"
  value       = aws_instance.monitoring_server.public_ip
}

output "app_url" {
  description = "POLARGRID application URL"
  value       = "http://${aws_instance.app_server.public_ip}"
}

output "db_endpoint" {
  description = "RDS PostgreSQL endpoint"
  value       = aws_db_instance.postgres.endpoint
  sensitive   = true
}
