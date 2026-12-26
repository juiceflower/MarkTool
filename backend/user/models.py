from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator

# Create your models here.
class UserInfo(models.Model):

    # 与内置User模型建立一对一关联（级联删除）
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        verbose_name="用户"
    )

    # 性别（单选，使用choices限制选项）
    GENDER_CHOICES = [
        ('M', '男'),
        ('F', '女'),
        ('U', '未指定')
    ]
    gender = models.CharField(
        max_length=1,
        choices=GENDER_CHOICES,
        default='U',
        verbose_name="性别"
    )

    # 是否从事与艺术相关工作（布尔字段）
    is_art_related = models.BooleanField(
        default=False,
        verbose_name="是否从事艺术相关工作"
    )

     # 所属单位（可选，如公司/学校/机构名称）
    company = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="所属单位"
    )
    
    # 年龄（可选，限制最小值为0）
    age = models.IntegerField(
        blank=True,
        null=True,
        validators=[MinValueValidator(0, message="年龄不能为负数")],
        verbose_name="年龄"
    )

    class Meta:
        verbose_name = "用户信息"
        verbose_name_plural = "用户信息"

    def __str__(self):
        return f"{self.user.username}的用户信息"