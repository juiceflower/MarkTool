from django.db.models.signals import pre_delete
from django.dispatch import receiver
from .models import Image, BulkUploadJob

@receiver(pre_delete, sender=Image)
def delete_file_on_record_delete(sender, instance: Image, **kwargs):
    """
    如果数据库表中的图片记录删除，删除对应的物理存储中的文件
    """
    if instance.file:
        storage = instance.file.storage
        name = instance.file.name
        try:
            if storage.exists(name):
                storage.delete(name)

        except Exception:
            pass


@receiver(pre_delete, sender=BulkUploadJob)
def delete_zip_on_record_delete(sender, instance: BulkUploadJob, **kwargs):
    if instance.archive_file:
        storage = instance.archive_file.storage
        name = instance.archive_file.name
        try:
            if storage.exists(name):
                storage.delete(name)
        
        except Exception:
            pass