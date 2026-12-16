variable "aws_region" {
  description = "AWS region for the EC2 demo instance."
  type        = string
  default     = "us-east-1"
}

variable "availability_zone" {
  description = "Availability Zone for the EC2 instance; must support the instance type."
  type        = string
  default     = "us-east-1a"
}

variable "project_name" {
  description = "Lowercase resource-name prefix."
  type        = string
  default     = "kms-django"
}

variable "demo_id" {
  description = "Suffix that makes each demo's resource names unique (the workflow passes the run number)."
  type        = string
  default     = "local"
}

variable "app_image" {
  description = "Public Docker Hub image pulled by the EC2 instance."
  type        = string
  default     = "carterjsmith/kms_django:latest"
}

variable "app_port" {
  description = "Port the app listens on and the security group opens."
  type        = number
  default     = 8000
}

variable "instance_type" {
  description = "EC2 instance type for the demo application."
  type        = string
  default     = "t3.micro"
}

variable "admin_username" {
  description = "Username of the Django superuser created at startup."
  type        = string
  default     = "admin"
}

variable "admin_password" {
  description = "Password of the Django superuser created at startup."
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.admin_password) >= 8 && !can(regex("[\r\n]", var.admin_password))
    error_message = "admin_password must be at least 8 characters on a single line."
  }
}
