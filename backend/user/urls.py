from django.urls import path
from .views import RegisterView, LoginView, TokenRefreshView, LogoutView
from .views import UserListGetView, UserActiveChangeView, UserRoleChangeView
from .views import UserInfoGetByIdView, UserInfoGetBySelfView

urlpatterns = [
    path('login/', LoginView.as_view(), name='login'), # 用户登录
    path('register/', RegisterView.as_view(), name='register'), # 用户注册
    path('token-refresh/', TokenRefreshView.as_view(), name="token_refresh"), # 刷新token
    path('logout/', LogoutView.as_view(), name="logout"), # 用户注销 
    path('user-list-get/', UserListGetView.as_view(), name="user_list_get"), # 获取用户列表
    path('user-active-change/', UserActiveChangeView.as_view(), name="user_active_change"), # 账号状态切换
    path('user-role-change/', UserRoleChangeView.as_view(), name="user_role_change"), # 用户身份变更
    path('user-info-get-by-id/', UserInfoGetByIdView.as_view(), name="user_info_get_by_id"), # 管理员获取用户信息
    path('user-info-get-by-self/', UserInfoGetBySelfView.as_view(), name="user_info_get_by_self"), # 用户获取自己的信息
]