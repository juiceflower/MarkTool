# 项目/app/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import UserInfo

@receiver(post_save, sender=User)
def create_user_info(sender, instance, created, **kwargs):
    """当User对象创建时，自动创建关联的UserInfo"""
    if created:
        UserInfo.objects.create(user=instance)
