from django.db import models


class Resident(models.Model):
    building = models.ForeignKey(
        'buildings.Building',
        on_delete=models.CASCADE,
        related_name='residents',
    )
    firstname = models.CharField(max_length=50)
    lastname = models.CharField(max_length=50)
    roomNum = models.CharField(max_length=20)
    preferences = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"{self.firstname} {self.lastname} ({self.roomNum})"
