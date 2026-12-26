from django.contrib.auth import authenticate
from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth.models import User
from .models import UserInfo
from annotation.models import AnnotatorProfile
from .serializers import UserSerializer, UserInfoSerializer
from .utils import IsStaffUser, StandardPagination
from image.models import DataSet
# Create your views here.

class LoginView(APIView):
    """
    用户登录视图，使用用户名和密码进行身份验证。
    """
    permission_classes = [permissions.AllowAny]  # 所有人都可以访问此视图

    def post(self, request):
        """
        登录并返回JWT token。
        """
        username = request.data.get("username")
        password = request.data.get("password")

        if not username or not password:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(username=username, password=password)

        if user:
            # 如果用户通过身份验证，生成JWT令牌
            refresh = RefreshToken.for_user(user)
            return Response({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_staff': user.is_staff,
                'refresh_token': str(refresh),
                'access_token': str(refresh.access_token),
            })
        return Response({"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)

class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]  # 所有人都可以访问此视图

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")
        email = request.data.get("email")
        
        if not username or not password or not email:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        user = User.objects.filter(username=username)
        if user:
            return Response({"detail": "用户名已存在"},status=status.HTTP_400_BAD_REQUEST)
        user = User.objects.filter(email=email)
        if user:
            return Response({"detail": "邮箱已注册"},status=status.HTTP_400_BAD_REQUEST)
        user = User.objects.create_user(username=username, password=password, email=email)
        
        # 创建对应的标注者信息
        AnnotatorProfile.objects.create(user=user)
        
        return Response({
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'is_staff': user.is_staff,
            }, status=status.HTTP_201_CREATED)

class TokenRefreshView(APIView):
    """
    刷新Token
    """
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        

        try:
            # 通过 refresh_token 创建新的 access_token
            token = RefreshToken(refresh_token)
            access_token = token.access_token  # 获取新的 access_token
            return Response({"access_token": str(access_token)}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"detail": "Invalid refresh token"}, status=status.HTTP_401_UNAUTHORIZED)

class LogoutView(APIView):
    """
    注销登录
    """
    permission_classes = [permissions.IsAuthenticated]  # 只有认证过的用户可以访问此视图

    def post(self, request):

        try:
            # 获取当前用户的 Refresh Token
            refresh_token = request.data.get("refresh_token")

            # 反序列化 RefreshToken
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()  # 将该 token 加入黑名单，使其失效

            return Response({"detail": "注销成功"}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class UserListGetView(APIView):
    """
    获取用户列表
    """
    permission_classes = [IsStaffUser]

    def get(self, request):

        if not (request.query_params.get("page_size") and request.query_params.get("page")):
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        

        key_username = request.query_params.get("key_username", "")
        key_email = request.query_params.get("key_email", "")
        key_is_staff = request.query_params.get("key_is_staff")
        key_is_active = request.query_params.get("key_is_active")

        search_params = {
            "is_superuser": False,
            "username__icontains": key_username,
            "email__icontains": key_email,
        }

        if key_is_staff:
            search_params['is_staff'] = key_is_staff
           
        if key_is_active:
            search_params['is_active'] = key_is_active
        
        qs = User.objects.filter(**search_params)
        
        # 分页
        paginator = StandardPagination()
        page_qs = paginator.paginate_queryset(qs, request, view=self)

        serializer = UserSerializer(page_qs, many=True)

        return paginator.get_paginated_response(serializer.data)

class UserActiveChangeView(APIView):
    """
    用户账号的可用状态切换
    """
    permission_classes = [IsStaffUser]

    def put(self, request):
        user_id = request.data.get("user_id")

        if not user_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "用户不存在"}, status=status.HTTP_400_BAD_REQUEST)


        user.is_active = not user.is_active
        user.save()
        return Response({
            "user_id": user.id,
            "is_active": user.is_active,
        })

class UserRoleChangeView(APIView):
    """
    修改用户的身份
    """
    permission_classes = [IsStaffUser]

    def put(self, request):
        user_id = request.data.get("user_id")

        if not user_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "用户不存在"}, status=status.HTTP_400_BAD_REQUEST)


        user.is_staff = not user.is_staff
        user.save()
        return Response({
            "user_id": user.id,
            "is_staff": user.is_staff,
        })

class UserInfoGetByIdView(APIView):
    """
    管理员通过用户id获取用户信息
    """
    permission_classes = [IsStaffUser]

    def get(self, request):
        user_id = request.query_params.get("user_id")
        if not user_id:
            return Response({"detail": "缺少参数"}, status=status.HTTP_400_BAD_REQUEST)

        try: 
            user_info = UserInfo.objects.get(user_id=user_id)
        except UserInfo.DoesNotExist:
            return Response({"detail": "该用户信息不存在"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = UserInfoSerializer(user_info)

        return Response(serializer.data, status=status.HTTP_200_OK)
    

class UserInfoGetBySelfView(APIView):
    """
    用户获取并修改自己的信息
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        
        user = request.user
        
        try:
            user_info = UserInfo.objects.get(user=user)
        except UserInfo.DoesNotExist:
            return Response({"detail": "该用户信息不存在"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = UserInfoSerializer(user_info)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def put(self, request):

        user = request.user
        gender = request.data.get("gender")
        is_art_related = request.data.get("is_art_related")
        company = request.data.get("company")
        age = request.data.get("age")
        
        try:
            user_info = UserInfo.objects.get(user=user)
        except UserInfo.DoesNotExist:
            return Response({"detail": "该用户信息不存在"}, status=status.HTTP_400_BAD_REQUEST)

        if gender:
            user_info.gender = gender
        if is_art_related:
            user_info.is_art_related = is_art_related
        if company:
            user_info.company = company
        if age:
            user_info.age = age
        
        user_info.save()

        serializer = UserInfoSerializer(user_info)

        return Response(serializer.data, status=status.HTTP_200_OK)
    
        
