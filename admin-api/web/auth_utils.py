from typing import Iterable

from utils.myEnum import SystemDelEnum, SystemStatusEnum
from web.models import SystemMenu, SystemRole, SystemRoleMenu, SystemUser, SystemUserRole
from web.serializer import SystemRoleSerializer

DEFAULT_ROLE_KEY_BY_USER_TYPE = {
    "01": "mockTeacher",
    "02": "mockStudent",
}


def get_default_role_for_user_type(user_type: str):
    role_key = DEFAULT_ROLE_KEY_BY_USER_TYPE.get(user_type)
    if not role_key:
        return None

    return SystemRole.objects.filter(
        roleKey=role_key,
        delFlag=SystemDelEnum.p0.value,
        status=SystemStatusEnum.p0.value,
    ).first()


def ensure_default_role_binding(user: SystemUser):
    if not user:
        return None

    role = get_default_role_for_user_type(user.userType)
    if not role:
        return None

    SystemUserRole.objects.get_or_create(userId=user.userId, roleId=role.roleId)
    return role


def get_active_roles_for_user(user_id: str):
    role_ids = list(SystemUserRole.objects.filter(userId=user_id).values_list("roleId", flat=True))
    if not role_ids:
        return []

    return list(
        SystemRole.objects.filter(
            roleId__in=role_ids,
            delFlag=SystemDelEnum.p0.value,
            status=SystemStatusEnum.p0.value,
        )
    )


def get_permissions_for_roles(roles: Iterable[SystemRole]):
    roles = list(roles)
    if not roles:
        return []

    if any(role.roleAdmin for role in roles):
        return ["*:*:*"]

    role_ids = list({role.roleId for role in roles})
    menu_ids = list(
        set(SystemRoleMenu.objects.filter(roleId__in=role_ids).values_list("menuId", flat=True))
    )
    if not menu_ids:
        return []

    perms = SystemMenu.objects.filter(
        menuId__in=menu_ids,
        status=SystemStatusEnum.p0.value,
    ).exclude(perms="").values_list("perms", flat=True)
    return list(dict.fromkeys(perms))


def refresh_cached_user_info(user_info: dict):
    if not user_info:
        return {}

    user_data = user_info.get("user") or {}
    user_id = user_data.get("userId")
    if not user_id:
        return user_info

    user = SystemUser.objects.filter(
        userId=user_id,
        delFlag=SystemDelEnum.p0.value,
    ).first()
    if not user:
        return {}

    roles = get_active_roles_for_user(user.userId)
    if not roles:
        ensure_default_role_binding(user)
        roles = get_active_roles_for_user(user.userId)

    user_data["role"] = SystemRoleSerializer(instance=roles, many=True).data
    user_info["user"] = user_data
    user_info["roles"] = [role.roleKey for role in roles]
    user_info["permissions"] = get_permissions_for_roles(roles)
    return user_info
