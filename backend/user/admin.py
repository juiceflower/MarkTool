from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from .models import UserInfo

# Register your models here.

# 先注销掉默认的 UserAdmin
admin.site.unregister(User)

# 自定义 UserAdmin
@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("id", "username", "email", "is_staff", "is_active")

@admin.register(UserInfo)
class UserInfoAdmin(admin.ModelAdmin):
    list_display = ('user', 'age', 'gender', 'company', 'is_art_related')  