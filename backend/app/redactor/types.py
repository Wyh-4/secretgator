"""实体类型定义与占位符命名规则。

契约见 docs/CONTRACT.md §3：占位符一律 <TYPE_N>，N 按类型独立递增。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EntityType(str, Enum):
    """全部可识别实体类型。值即占位符中的 TYPE 部分。"""

    # 强格式（正则层）
    API_KEY = "API_KEY"
    PRIVATE_KEY = "PRIVATE_KEY"
    JWT = "JWT"
    IP_ADDRESS = "IP_ADDRESS"
    EMAIL = "EMAIL"
    PHONE_NUMBER = "PHONE_NUMBER"
    ID_CARD = "ID_CARD"
    BANK_CARD = "BANK_CARD"
    CONNECTION_STRING = "CONNECTION_STRING"
    MAC_ADDRESS = "MAC_ADDRESS"
    INTERNAL_HOST = "INTERNAL_HOST"
    WECHAT = "WECHAT"

    # 软隐私（软隐私层）
    PERSON = "PERSON"
    ORGANIZATION = "ORGANIZATION"
    LOCATION = "LOCATION"

    # 简历/证件类（软隐私层 + 线索正则）
    BIRTH_DATE = "BIRTH_DATE"
    AGE = "AGE"
    MAJOR = "MAJOR"
    CERTIFICATE = "CERTIFICATE"
    STUDENT_ID = "STUDENT_ID"
    QQ = "QQ"


# 命中优先级：数值越大越优先。重叠时保留优先级高者（同优先级保留更长者）。
TYPE_PRIORITY: dict[EntityType, int] = {
    EntityType.PRIVATE_KEY: 100,
    EntityType.CONNECTION_STRING: 95,
    EntityType.API_KEY: 90,
    EntityType.JWT: 85,
    EntityType.ID_CARD: 80,
    EntityType.BANK_CARD: 78,
    EntityType.PHONE_NUMBER: 70,
    EntityType.EMAIL: 60,
    EntityType.WECHAT: 55,
    EntityType.IP_ADDRESS: 50,
    EntityType.MAC_ADDRESS: 45,
    EntityType.INTERNAL_HOST: 40,
    EntityType.LOCATION: 30,
    EntityType.ORGANIZATION: 20,
    EntityType.PERSON: 10,
    EntityType.CERTIFICATE: 74,
    EntityType.STUDENT_ID: 72,
    EntityType.BIRTH_DATE: 65,
    EntityType.AGE: 62,
    EntityType.QQ: 55,
    EntityType.MAJOR: 35,
}


@dataclass(frozen=True)
class Candidate:
    """命中的一处隐私片段：[start, end) 为原文下标。"""

    start: int
    end: int
    entity_type: EntityType
    text: str


def placeholder_for(entity_type: EntityType | str, number: int) -> str:
    """<IP_ADDRESS_1> 形式的占位符。"""
    value = entity_type.value if isinstance(entity_type, EntityType) else str(entity_type)
    return f"<{value}_{number}>"
