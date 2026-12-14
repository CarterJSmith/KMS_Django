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

Build the image using the tag referenced by the Compose file. The Dockerfile
adds its GitHub repository source label so GitHub Container Registry can link
the package to this repository:

```sh
docker build -t ghcr.io/carterjsmith/kms_django:latest .
docker compose up -d
```

To publish a multi-platform image to GitHub Container Registry, authenticate
with `ghcr.io`, then build and push the platforms you intend to support:

```sh
docker login ghcr.io
docker buildx build --platform linux/amd64,linux/arm64 --tag ghcr.io/carterjsmith/kms_django:1.0.0 --push .
```

On another machine, provide `compose.yaml` and use the published image tag in
`.env`:

```dotenv
KMS_IMAGE=ghcr.io/carterjsmith/kms_django:1.0.0
```

Then run `docker compose up -d`; Compose pulls the image and starts the app and
PostgreSQL. For a private registry package, authenticate on that machine first.

## Run on AWS

The same Compose stack can run on a Docker-enabled AWS EC2 host. A future
GitHub Actions/Terraform deployment can build and publish this image, provision
the host and its networking/storage, then have the host pull the selected image
tag and run `docker compose up -d`. The host also needs `compose.yaml` and the
production configuration; those are not contained in the app image. The CI
workflow runs checks and tests but does not publish or deploy the image.

Configure production values through a protected `.env` file or the host's
secret management mechanism:

```dotenv
KMS_IMAGE=ghcr.io/carterjsmith/kms_django:1.0.0
SECRET_KEY=<unique-generated-secret>
DEBUG=False
ALLOWED_HOSTS=<public-hostname>
CSRF_TRUSTED_ORIGINS=https://<public-hostname>
DB_PASSWORD=<strong-unique-database-password>
TRUST_X_FORWARDED_PROTO=True
```

Do not commit this file or put these values in the image. The app rejects the
development-only Django key and PostgreSQL password when `DEBUG=False`. Put a
TLS-terminating reverse proxy or load balancer in front of the app, and restrict
network access to the published app port to that proxy. Set
`TRUST_X_FORWARDED_PROTO=True` only when that trusted proxy overwrites the
`X-Forwarded-Proto` header; this lets Django recognize HTTPS after TLS
termination. `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` must match the public
hostname and scheme.

## GitHub Actions and AWS credentials

The `.github/workflows/build.yml` workflow runs on pushes to `main` and pull
requests. It checks the Django configuration and migrations, then runs the
pytest suite against a temporary PostgreSQL service. Future image publishing or
deployment workflows should require this build workflow to pass.

The GitHub Actions runner needs permission to publish the image to GHCR and to
deploy infrastructure/application updates. Prefer GitHub Actions OIDC with a
least-privilege AWS IAM role instead of long-lived AWS access keys. If static
AWS access keys are required, store them as GitHub environment secrets, rotate
them, and scope their IAM permissions narrowly. Use GitHub's built-in
`GITHUB_TOKEN` with package write permission to publish to GHCR; use a
read-only package token on the AWS host only if the image package is private.

Do not bake AWS credentials, GitHub tokens, Django secrets, or database
passwords into the image or pass deployment credentials to the app container.
Terraform state can contain secret values, so avoid using Terraform to transport
application secrets; retrieve them on the host from AWS Secrets Manager or
Systems Manager Parameter Store using an EC2 instance role. The app container
can use that same instance role for S3 access without static AWS keys.

Use an immutable image tag (for example, a release version or commit SHA) for
deployments rather than relying on `latest`. Build with Docker Buildx for
`linux/amd64` and/or `linux/arm64` to match the EC2 instance architecture.

S3 is optional for uploaded media. Set `AWS_STORAGE_BUCKET_NAME` and the region
to use S3; prefer an AWS instance/task role over long-lived access keys. Without
S3, uploads stay in the Compose-managed media volume. The PostgreSQL volume is
local to that Docker host, so production deployments must arrange backups and
recovery; use a managed database instead if you need managed availability and
backup operations.

The database volume is initialized only on first use. Changing its configured
database name, user, or password later does not rewrite existing database
credentials; handle such changes as PostgreSQL administration tasks.
