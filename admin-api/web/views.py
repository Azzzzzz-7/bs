import json
import uuid

from addict import Dict
from django.http.response import JsonResponse
from django_redis import get_redis_connection
from rest_framework.views import APIView

from config import config
from utils.myDataUtils import TreeBuilder
from utils.myEncrypt import HashCipher
from utils.myEnum import SystemDelEnum, SystemStatusEnum
from utils.myResFormat import ResultJson, ResultCode
from utils.myTimeFormat import MyTimeUtils
from web.auth_utils import ensure_default_role_binding, get_active_roles_for_user, get_permissions_for_roles
from web.captchaImage import CaptchaImage
from web.models import SystemUser, SystemRoleMenu, SystemMenu
from web.serializer import SystemUserSerializer, SystemMenuSerializer, SystemRoleSerializer


class CaptchaImageView(APIView):

    def get(self, request, *args, **kwargs):
        """銆愮郴缁熺敤鎴枫€戣幏鍙栭獙璇佺爜"""
        RedisClient = get_redis_connection()
        captcha = CaptchaImage()

        # Generate the captcha image and text.
        captcha_string, image_base64 = captcha.generate(width=120, height=40)

        res = Dict()
        uid = uuid.uuid4().hex
        res.img = image_base64
        res.uuid = uid
        res.captchaEnabled = True

        RedisClient.set(uid, captcha_string, ex=5 * 60)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=res.to_dict()).result)


class LoginView(APIView):
    "login"

    def post(self, request, *args, **kwargs):

        username = request.data.get("username", "")
        password = request.data.get("password", "")

        # 濡傛灉鏈夐獙璇佺爜鐨勬儏鍐?鏍￠獙鏂瑰紡
        uid = request.data.get("uuid", "")
        code = request.data.get("code", "")

        # 瀵嗙爜鍔犲瘑
        password = HashCipher.md5(config.ENCRYPT_STRING + str(password))

        RedisClient = get_redis_connection()
        if uid:
            authCode = RedisClient.get(uid)
            if not authCode:
                return JsonResponse(ResultJson(ResultCode.AUTH_CODE_EXP).result)
            else:
                if str(authCode).strip() != str(code).strip():
                    return JsonResponse(ResultJson(ResultCode.AUTH_CODE_ERROR).result)

        Users = SystemUser.objects.filter(username=username, password=password)
        if not Users:
            return JsonResponse(ResultJson(ResultCode.PASSWORD_ERROR).result)

        User = Users.first()
        user_data = SystemUserSerializer(instance=User).data

        # Check whether the user has been deleted.
        if User.delFlag == SystemDelEnum.p1.value:
            return JsonResponse(ResultJson(ResultCode.USER_NOT_EXIST).result)

        # Check whether the user has been disabled.
        if User.status == SystemStatusEnum.p1.value:
            return JsonResponse(ResultJson(ResultCode.USER_NOT_ALLOW).result)

        # Update the latest login metadata.
        User.loginIp = request.META.get("REMOTE_ADDR", "")
        User.loginDate = MyTimeUtils.TimeFormat()
        User.save()

        # Build the auth payload.
        token = uuid.uuid4().hex
        userInfo = Dict()

        # Ensure teacher/student demo accounts always have their default role.
        ensure_default_role_binding(User)
        RoleDataList = get_active_roles_for_user(User.userId)

        userInfo.user = user_data
        userInfo.roles = [role.roleKey for role in RoleDataList]
        user_data["role"] = SystemRoleSerializer(instance=RoleDataList, many=True).data
        userInfo.permissions = get_permissions_for_roles(RoleDataList)

        RedisClient.set(token, json.dumps(userInfo.to_dict()), ex=60 * 60)

        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=token).result)


class LogoutView(APIView):
    "logout"

    def post(self, request, *args, **kwargs):
        token = request.headers.user_info.get("token")

        # The token may already be missing.
        if not token:
            return JsonResponse(ResultJson(ResultCode.SUCCESS).result)

        get_redis_connection().delete(token)
        return JsonResponse(ResultJson(ResultCode.SUCCESS).result)


class GetInfoView(APIView):
    "get login info"

    def get(self, request, *args, **kwargs):
        user_info = request.headers.user_info
        userId = user_info.get('user', {}).get('userId')
        if userId:
            u = SystemUser.objects.filter(userId=userId).values('nickName', 'phone', 'email', 'sex', 'avatar').first()
            if u:
                for k, v in u.items():
                    if v is not None and user_info.get('user') is not None:
                        user_info['user'][k] = v
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=user_info).result)


class GetRoutersView(APIView):
    "get user routes"

    def routerFormat(self, MenuData):
        # Convert menu rows to the frontend route shape.
        container = []
        for item in MenuData:
            # Build directory routes.
            if item.get('menuType') == 'M':

                # External links use the raw path.
                if item.get('isFrame') == "0":
                    menuItem = {"id": item.get('menuId'), "parentId": item.get('parentId'), "component": "Layout", "hidden": bool(int(item.get('visible'))),
                                "path": item.get('path'), "name": item.get('path'),
                                "meta": {"icon": item.get('icon'), "link": item.get('path'), "noCache": bool(int(item.get('isCache'))),
                                         "title": item.get('menuName'), }

                                }
                else:
                    menuItem = {"id": item.get('menuId'), "parentId": item.get('parentId'), "component": "Layout", "hidden": bool(int(item.get('visible'))),
                                "path": "/" + item.get('path'), "name": str(item.get('path')).capitalize(), "redirect": "noRedirect",
                                "meta": {"icon": item.get('icon'), "link": "", "noCache": bool(int(item.get('isCache'))), "title": item.get('menuName'), }}
                container.append(menuItem)

            # Build component routes.
            elif item.get('menuType') == 'C':
                menuItem = {"id": item.get('menuId'), "parentId": item.get('parentId'), "component": item.get('component'),
                            "hidden": bool(int(item.get('visible'))), "path": item.get('path'), "name": str(item.get('path')).capitalize(),
                            "redirect": "noRedirect",
                            "meta": {"icon": item.get('icon'), "link": "", "noCache": bool(int(item.get('isCache'))), "title": item.get('menuName'), }}
                container.append(menuItem)

        # Assemble the flat routes into a tree.
        treeData = TreeBuilder(container).build(parentKey="parentId", ownerKey="id", topParent="0")
        return list(treeData.values()) if treeData else []

    def get(self, request, *args, **kwargs):

        user_info = request.headers.user_info

        # Read the user's roles from the cached auth payload.
        roleData = user_info.get("user", {}).get("role", [])
        roleAdminList = [roleItem.get("roleAdmin") for roleItem in roleData]

        if any(roleAdminList):
            Menus = SystemMenu.objects.all()
        else:
            roleIds = list(set([item.get("roleId") for item in roleData]))

            # Deduplicate menu bindings across all assigned roles.
            RoleMenus = SystemRoleMenu.objects.filter(roleId__in=roleIds)

            menuIds = list(set([item.menuId for item in RoleMenus]))

            Menus = SystemMenu.objects.filter(menuId__in=menuIds, status=SystemStatusEnum.p0.value)

        MenuData = SystemMenuSerializer(instance=Menus, many=True).data
        routerInfo = self.routerFormat(MenuData)
        return JsonResponse(ResultJson(ResultCode.SUCCESS, data=routerInfo).result)
