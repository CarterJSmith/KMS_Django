terraform {
  required_version = ">= 1.9.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

locals {
  # Unique per run so a new demo never collides with an older one.
  name = "${var.project_name}-${var.demo_id}"

  # Written to an env file on the instance. Base64 keeps any character in the
  # admin password from breaking the shell script.
  app_env = <<-EOT
    SECRET_KEY=${random_password.django_secret_key.result}
    DEBUG=False
    USE_EPHEMERAL_SQLITE=True
    SECURE_COOKIES=False
    ALLOWED_HOSTS=*
    BOOTSTRAP_ADMIN_USERNAME=${var.admin_username}
    BOOTSTRAP_ADMIN_EMAIL=admin@example.invalid
    BOOTSTRAP_ADMIN_PASSWORD=${var.admin_password}
  EOT
}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }

  filter {
    name   = "availability-zone"
    values = [var.availability_zone]
  }
}

data "aws_ami" "amazon_linux" {
  most_recent = true
  owners      = ["137112412989"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-kernel-*-x86_64"]
  }
}

resource "random_password" "django_secret_key" {
  length  = 50
  special = false
}

resource "aws_security_group" "app" {
  name_prefix = "${local.name}-"
  description = "Public access to the Django demo on EC2."
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "Django web traffic"
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = local.name
  }
}

resource "aws_instance" "app" {
  ami                         = data.aws_ami.amazon_linux.id
  instance_type               = var.instance_type
  subnet_id                   = sort(data.aws_subnets.default.ids)[0]
  vpc_security_group_ids      = [aws_security_group.app.id]
  associate_public_ip_address = true

  user_data = <<-EOT
    #!/bin/bash
    set -euxo pipefail

    dnf install -y docker
    systemctl enable --now docker

    set +x
    echo '${base64encode(local.app_env)}' | base64 -d > /root/kms.env
    chmod 600 /root/kms.env
    set -x

    docker run --detach \
      --name kms-django \
      --restart unless-stopped \
      --publish '${var.app_port}:${var.app_port}' \
      --env-file /root/kms.env \
      '${var.app_image}' \
      sh -c 'python manage.py migrate --noinput && python manage.py create_default_admin && exec gunicorn --bind=0.0.0.0:${var.app_port} --workers=3 --access-logfile=- --error-logfile=- core.wsgi:application'
  EOT

  tags = {
    Name = local.name
  }
}
