# Docker deployment

The project is distributed as a Django/Gunicorn image. Docker Compose starts
that image with PostgreSQL and persistent volumes for database and uploaded
media. Static assets are collected into the image and served by WhiteNoise.

## Run locally

From the directory containing `compose.yaml`:

```sh
docker compose up -d
docker compose ps
```

Open <http://localhost:8000>. The first startup waits for PostgreSQL and applies
database migrations. It does **not** create an administrator account. Create
one with:

```sh
docker compose exec web python manage.py createsuperuser
```

The Compose defaults are for local development only (`DEBUG=True` and a
development-only key/password). You can copy `.env.example` to `.env` to
customize the local port or settings. Never use the example credentials in
production.

To stop the services without deleting data:

```sh
docker compose down
```

PostgreSQL and local uploads are stored in named Docker volumes. **Do not** run
`docker compose down -v` unless you intend to delete that data.

## Build and publish the image

The Dockerfile adds the GitHub repository source label. The build workflow
publishes the tested image to Docker Hub as `latest` and as a commit-specific
tag after successful tests on `IaC/main`. Configure the repository Actions
secrets `DOCKER_USERNAME` and `DOCKER_PASSWORD` with a Docker Hub account
and access token that can push to `carterjsmith/kms_django`.

To publish manually instead:

```sh
docker login
docker buildx build --platform linux/amd64 --tag carterjsmith/kms_django:latest --push .
docker compose up -d
```

Compose defaults to the Docker Hub image; override it in `.env` if needed:

```dotenv
KMS_IMAGE=carterjsmith/kms_django:latest
```

Run `docker compose up -d` to pull the image and start the app and PostgreSQL.

## Run on AWS

The Terraform configuration in `iac/` launches one Amazon Linux 2023 EC2
instance, installs Docker, pulls the public Docker Hub image
`carterjsmith/kms_django:latest`, and starts the Django app. It
uses the default VPC and a configurable Availability Zone (default
`us-east-1a`), and does not create ECS, RDS, S3, or a load balancer. The
instance runs migrations and creates an initial Django administrator at
startup. The selected zone must contain a default-VPC subnet and support the
chosen instance type.
If you change `aws_region`, set `availability_zone` to an AZ in that region.
For example, if `us-east-1a` has no usable default subnet, retry with one of
the other AZs supported by `t3.micro` in the AWS error message:
`terraform apply -var="availability_zone=us-east-1b"`.

The demo uses SQLite and the EC2 root disk, with no separate data volume or
backups. Terminating or replacing the instance loses the database and uploaded
files; stopping and starting it generally retains them. The public IP can
change after the instance is replaced or stopped and started.

The image must be public and built for Linux x86_64. Push to `IaC/main`; after
the tests pass, GitHub Actions publishes `latest` and a commit-specific tag.
For the initial EC2 deployment, run from the repository root:

```powershell
cd iac
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply
```

Terraform prints the application URL after `apply`; retrieve it later with:

```powershell
terraform output -raw app_url
```

The site may take a few minutes after `apply` while EC2 installs Docker and
starts the container. The initial username is shown by
`terraform output -raw bootstrap_admin_username`; read its generated password
with:

```powershell
terraform output -raw bootstrap_admin_password
```

To deploy a specific build, set `app_image` to its commit-specific tag in
`terraform.tfvars` (or pass `-var="app_image=carterjsmith/kms_django:sha-..."`).
Changing the image replaces the EC2 instance, so the demo database and uploads
are lost. With the default `latest` tag, a new Docker Hub push does not update
an already-running EC2 instance; after the workflow publishes, force Terraform
to replace the instance to pull the updated image:

```powershell
terraform apply -replace="aws_instance.app"
```

Replacement loses the demo database and uploads.

By default, the security group allows HTTP access from anywhere on port 8000.
For a restricted demo, set `allowed_cidr_blocks` in `terraform.tfvars` to your
public IPv4 CIDR (for example, `["203.0.113.10/32"]`).

Review the Terraform plan before applying. If your state still tracks the
previous ECS deployment, Terraform will plan to remove those ECS resources and
create the EC2 instance instead. The generated Django key and admin password
are stored in Terraform state and EC2 user data; anyone with access to those
can read them. This demo serves plain HTTP with secure cookies disabled, so do
not use it for sensitive data or real credentials.

## GitHub Actions release

The `.github/workflows/build.yml` runs Django checks and tests, then publishes
the Docker image on successful pushes to `IaC/main`. The manual
`.github/workflows/release.yml` workflow applies Terraform and prints the EC2
URL. It uses Terraform's local backend; no S3 bucket or HCP Terraform account
is needed.

AWS credentials are supplied as manual-dispatch inputs and must allow the EC2
and VPC operations Terraform needs. The workflow imports an existing
`kms-django-ec2` security group and matching HTTP/egress rules, plus one
existing app instance if present, before applying. This avoids the duplicate
security-group error and replaces the instance on later runs. If multiple
matching app instances exist, remove extras in AWS before rerunning.

Terraform state exists only on the GitHub runner and is discarded after the
job. AWS resources remain after the job; the EC2 root disk is deleted when
Terraform replaces or destroys the instance, so demo database data is not
preserved. The generated administrator password is in the temporary state
and cannot be retrieved after the runner is discarded. Local Docker Compose
uses separate PostgreSQL and persistent named volumes.
