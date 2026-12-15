output "ec2_instance_id" {
  description = "EC2 instance running the Django demo."
  value       = aws_instance.app.id
}

output "public_ip" {
  description = "Public IPv4 address of the EC2 demo instance."
  value       = aws_instance.app.public_ip
}

output "app_url" {
  description = "HTTP URL for the Django demo."
  value       = "http://${aws_instance.app.public_ip}:${var.app_port}"
}

output "bootstrap_admin_username" {
  description = "Initial Django superuser username."
  value       = var.bootstrap_admin_username
}

output "bootstrap_admin_password" {
  description = "Generated initial superuser password; sensitive and stored in Terraform state."
  value       = random_password.bootstrap_admin.result
  sensitive   = true
}
