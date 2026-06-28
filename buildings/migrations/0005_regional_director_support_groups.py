from django.db import migrations


def create_groups(apps, schema_editor):
    # Ensure Resident ContentType/Permissions exist (the post_migrate signal that
    # normally creates them has not run yet on a fresh database).
    from django.apps import apps as global_apps
    from django.contrib.auth.management import create_permissions

    create_permissions(global_apps.get_app_config('Resident'), verbosity=0, interactive=False)

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    ContentType = apps.get_model('contenttypes', 'ContentType')

    ct = ContentType.objects.get(app_label='Resident', model='resident')
    resident_perms = list(Permission.objects.filter(
        content_type=ct,
        codename__in=['view_resident', 'add_resident', 'change_resident', 'delete_resident'],
    ))

    # Regional directors are building-level admins: full resident permissions in
    # the buildings they cover (building scoping is enforced in views).
    regional_director, _ = Group.objects.get_or_create(name='regional_director')
    regional_director.permissions.set(resident_perms)

    # Support is outside customer support with full access across all buildings.
    support, _ = Group.objects.get_or_create(name='support')
    support.permissions.set(resident_perms)


def remove_groups(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Group.objects.filter(name__in=['regional_director', 'support']).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('buildings', '0004_user_managed_buildings'),
        ('Resident', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_groups, remove_groups),
    ]
