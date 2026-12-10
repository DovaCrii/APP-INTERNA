from django.db import models


class Item(models.Model):
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=20, default="abierta")
    version = models.IntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)


class JobResult(models.Model):
    job = models.CharField(max_length=40)
    n = models.IntegerField()
    value = models.FloatField()
