from rest_framework import permissions
from rest_framework.pagination import PageNumberPagination

class IsStaffUser(permissions.BasePermission):
    """
    只允许is_staff=True的用户访问
    """
    message = "无权限：此接口仅限管理人员访问"
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff)


class StandardPagination(PageNumberPagination):
    page_size = 10                     # 默认每页条数
    page_size_query_param = "page_size"  # 允许客户端通过 ?page_size= 覆盖
    max_page_size = 100               # 每页最大条数
    page_query_param = "page"         # 页码参数名（默认就是 page）