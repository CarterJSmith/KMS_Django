output "ec2_instance_id" {
  description = "EC2 instance running the Django demo."
  value       = aws_instance.app.id
}

output "app_url" {
  description = "HTTP URL for the Django demo."
  value       = "http://${aws_instance.app.public_ip}:${var.app_port}"
}

output "admin_username" {
  description = "Django superuser username."
  value       = var.admin_username
}
