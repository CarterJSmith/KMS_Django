variable "aws_region" {
  description = "AWS region for the EC2 demo instance."
  type        = string
  default     = "us-east-1"
}

variable "availability_zone" {
  description = "Availability Zone containing the EC2 subnet; choose one that supports the selected instance type."
  type        = string
  default     = "us-east-1a"

  validation {
    condition     = can(regex("^${var.aws_region}[a-z]$", var.availability_zone))
    error_message = "availability_zone must be a one-letter Availability Zone in aws_region."
  }
}

variable "project_name" {
  description = "Lowercase resource-name prefix."
  type        = string
  default     = "kms-django"

  validation {
    condition     = length(var.project_name) <= 35 && can(regex("^[a-z][a-z0-9-]*$", var.project_name))
    error_message = "project_name must start with a lowercase letter and contain only lowercase letters, digits, or hyphens (maximum 35 characters)."
  }
}

variable "app_image" {
  description = "Public Docker Hub image pulled by the EC2 instance."
  type        = string
  default     = "carterjsmith/kms_django:latest"

  validation {
    condition     = length(var.app_image) > 0 && !can(regex("[\\s'\"$]", var.app_image))
    error_message = "app_image must be a non-empty image reference without whitespace or shell-special quoting characters."
  }
}

variable "app_port" {
  description = "Container port exposed by the EC2 security group."
  type        = number
  default     = 8000

  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be between 1 and 65535."
  }
}

variable "instance_type" {
  description = "EC2 instance type for the demo application."
  type        = string
  default     = "t3.micro"
}

variable "allowed_cidr_blocks" {
  description = "IPv4 CIDR blocks allowed to reach the application port; open to all for the demo by default."
  type        = list(string)
  default     = ["0.0.0.0/0"]

  validation {
    condition     = alltrue([for cidr in var.allowed_cidr_blocks : can(regex("^[0-9.]+/", cidr)) && can(cidrhost(cidr, 0))])
    error_message = "Every allowed_cidr_blocks value must be a valid IPv4 CIDR."
  }
}

variable "bootstrap_admin_username" {
  description = "Username automatically created as the initial Django superuser."
  type        = string
  default     = "admin"

  validation {
    condition     = length(var.bootstrap_admin_username) <= 150 && can(regex("^[A-Za-z0-9._@+-]+$", var.bootstrap_admin_username))
    error_message = "bootstrap_admin_username must be 1-150 characters and use letters, digits, periods, underscores, @, +, or hyphens."
  }
}

variable "bootstrap_admin_email" {
  description = "Email address assigned to the initial Django superuser."
  type        = string
  default     = "admin@example.invalid"

  validation {
    condition     = can(regex("^[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+$", var.bootstrap_admin_email))
    error_message = "bootstrap_admin_email must be a simple email address using only letters, digits, periods, underscores, plus signs, or hyphens."
  }
}
