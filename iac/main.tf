terraform {
  required_version = ">= 1.9.0, < 2.0.0"

  backend "remote" {}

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

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }

  filter {
    name   = "state"
    values = ["available"]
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

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "random_password" "django_secret_key" {
  length  = 50
  special = false
}

resource "random_password" "bootstrap_admin" {
  length  = 32
  special = false
}

resource "aws_security_group" "app" {
  name        = "${var.project_name}-ec2"
  description = "Public access to the Django demo on EC2."
  vpc_id      = data.aws_vpc.default.id

  tags = {
    Name = "${var.project_name}-ec2"
  }
}

resource "aws_vpc_security_group_ingress_rule" "app_http" {
  for_each          = toset(var.allowed_cidr_blocks)
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = each.value
  from_port         = var.app_port
  to_port           = var.app_port
  ip_protocol       = "tcp"
  description       = "Django web traffic"
}

resource "aws_vpc_security_group_egress_rule" "app_all" {
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_instance" "app" {
  ami                         = data.aws_ami.amazon_linux.id
  instance_type               = var.instance_type
  subnet_id                   = sort(data.aws_subnets.default.ids)[0]
  vpc_security_group_ids      = [aws_security_group.app.id]
  associate_public_ip_address = true
  user_data_replace_on_change = true

  root_block_device {
    volume_size           = 8
    volume_type           = "gp3"
    delete_on_termination = true
  }

  user_data = <<-EOT
    #!/bin/bash
    set -euxo pipefail

    dnf install -y docker
    systemctl enable --now docker

    docker pull '${var.app_image}'
    docker run --detach \
      --name kms-django \
      --restart unless-stopped \
      --publish '${var.app_port}:${var.app_port}' \
      --env 'SECRET_KEY=${random_password.django_secret_key.result}' \
      --env 'DEBUG=False' \
      --env 'USE_EPHEMERAL_SQLITE=True' \
      --env 'SECURE_COOKIES=False' \
      --env 'ALLOWED_HOSTS=*' \
      --env 'BOOTSTRAP_ADMIN_USERNAME=${var.bootstrap_admin_username}' \
      --env 'BOOTSTRAP_ADMIN_EMAIL=${var.bootstrap_admin_email}' \
      --env 'BOOTSTRAP_ADMIN_PASSWORD=${random_password.bootstrap_admin.result}' \
      '${var.app_image}' \
      sh -c 'python manage.py migrate --noinput && python manage.py create_default_admin && exec gunicorn --bind=0.0.0.0:${var.app_port} --workers=3 --access-logfile=- --error-logfile=- core.wsgi:application'
  EOT

  tags = {
    Name = "${var.project_name}-app"
  }
}
