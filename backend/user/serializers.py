from django.contrib.auth.models import User
from rest_framework import serializers
from .models import UserInfo

class UserSerializer(serializers.ModelSerializer):
    """
    用于返回用户列表
    """
    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'is_staff',
            'is_active',
        ]
        read_only_fields = fields # 全部只读，不允许API直接修改


class UserInfoSerializer(serializers.ModelSerializer):
    """
    返回用户信息
    """
    user = UserSerializer()
    class Meta:
        model = UserInfo
        fields = [
            'user',
            'gender',
            'is_art_related',
            'company',
            'age',
        ]
        read_only_fields = fields