import os

from django.core.management.base import BaseCommand, CommandError

from buildings.models import User


class Command(BaseCommand):
    help = "Create the configured initial Django superuser if it does not exist."

    def handle(self, *args, **options):
        username = os.environ.get("BOOTSTRAP_ADMIN_USERNAME", "")
        email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "")
        password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
        values = (username, email, password)

        if not any(values):
            self.stdout.write("Initial administrator is not configured; skipping.")
            return
        if not all(values):
            raise CommandError(
                "BOOTSTRAP_ADMIN_USERNAME, BOOTSTRAP_ADMIN_EMAIL, and "
                "BOOTSTRAP_ADMIN_PASSWORD must all be set."
            )

        user = User.objects.filter(username=username).first()
        if user is not None:
            if not user.is_staff or not user.is_superuser:
                raise CommandError(
                    f"User {username!r} exists but is not a superuser; "
                    "refusing to change its privileges."
                )
            self.stdout.write(
                f"Initial administrator {username!r} already exists; "
                "credentials were not changed."
            )
            return

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        self.stdout.write(f"Created initial administrator {username!r}.")
