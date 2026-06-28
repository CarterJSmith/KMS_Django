from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.text import slugify


class Building(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    address = models.CharField(max_length=255, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# Role group names. The system superuser is NOT a group — it is the true,
# system-wide admin. Everything below is scoped to one or more buildings.
ADMIN_GROUP = 'regional_director'   # building-level admin over the buildings they cover
SUPPORT_GROUP = 'support'           # outside customer support; reaches every building
MANAGER_GROUP = 'manager'
COOK_GROUP = 'cook'
EMPLOYEE_GROUP = 'employee'


class User(AbstractUser):
    # Primary building for managers/cooks/employees (single-building staff).
    building = models.ForeignKey(
        Building,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
    )
    # Buildings a regional_director oversees. A regional_director can cover
    # several buildings without being tied to a single one.
    managed_buildings = models.ManyToManyField(
        Building,
        blank=True,
        related_name='regional_directors',
    )

    @property
    def group_names(self):
        """Set of this user's group names, cached on the instance."""
        if not hasattr(self, '_group_names_cache'):
            self._group_names_cache = set(self.groups.values_list('name', flat=True))
        return self._group_names_cache

    @property
    def is_support(self):
        return SUPPORT_GROUP in self.group_names

    @property
    def is_regional_director(self):
        return ADMIN_GROUP in self.group_names

    @property
    def is_manager(self):
        return MANAGER_GROUP in self.group_names

    @property
    def is_building_admin(self):
        """Has building-level admin authority (the superuser or a regional director)."""
        return self.is_superuser or self.is_regional_director

    def can_access_building(self, building):
        # Superusers and support reach every building.
        if self.is_superuser or self.is_support:
            return True
        # Regional directors reach the buildings they cover.
        if self.is_regional_director and self.managed_buildings.filter(pk=building.pk).exists():
            return True
        # Everyone else is limited to their single assigned building.
        return self.building_id == building.pk

    def has_manager_powers(self, building):
        """Can perform manager-level actions (menus, residents, orders) in this building."""
        if not self.can_access_building(building):
            return False
        return (
            self.is_superuser
            or self.is_support
            or self.is_regional_director
            or self.is_manager
        )

    def has_cook_powers(self, building):
        """Can perform cook-level actions (order board) in this building."""
        if not self.can_access_building(building):
            return False
        return self.has_manager_powers(building) or COOK_GROUP in self.group_names

    def can_manage_accounts(self, building):
        """Can create/reset/unlock staff accounts in this building.

        Excludes support: an outside support party gets full data access but not
        user provisioning.
        """
        if not self.can_access_building(building):
            return False
        return self.is_superuser or self.is_regional_director or self.is_manager

    def creatable_account_roles(self):
        """Roles this user may create through the staff-account UI."""
        if self.is_superuser or self.is_regional_director:
            allowed = {MANAGER_GROUP, COOK_GROUP, EMPLOYEE_GROUP}
        elif self.is_manager:
            allowed = {COOK_GROUP, EMPLOYEE_GROUP}
        else:
            allowed = set()
        # Canonical display order, highest role first.
        return [r for r in (MANAGER_GROUP, COOK_GROUP, EMPLOYEE_GROUP) if r in allowed]
