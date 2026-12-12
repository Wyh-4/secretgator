"""软隐私层：人名、机构名、地名。

契约（docs/CONTRACT.md §3.2）：零运行时下载——只用随包分发的词表 + 线索规则 + 后缀规则，
不调用任何网络或模型下载。产品文档把中文 NER 选型列为待确认风险，这里采用
"词典 + 线索 + 后缀"的高精度方案作为第一版实现，宁可漏报也不误杀。
"""

from __future__ import annotations

import functools
import re
from pathlib import Path

from app.redactor.types import Candidate, EntityType

_DATA_DIR = Path(__file__).resolve().parent / "data"

# 姓名候选里不允许出现的常见虚词与代词，避免把"我们的服务器""这家公司"切出来。
# 注意：不要收录姓氏用字（如"张"）与可能在姓名中出现的字（如"有"）。
_NAME_STOP_CHARS = set(
    "我你他她它这那该本其此每各某哪谁什怎们咱您"
    "的了在是与和及或也都就还又很太最更再才只已曾正刚会能可要想需得使"
    "用请找到去来说问让向从由为以之而但并没不无挺真把将被给对"
    "上下里中内外前后时后家个位名次条"
    "，。；：、,. ;:!?！？()（）【】[]「」<>《》/\\|~`@#$%^&*+=_-"
    "0123456789"
)

# 机构名前缀扫描的停止字符：只放虚词、代词、量词，避免把"有限公司"里的"有"当成边界。
_ORG_STOP_CHARS = set(
    "我你他她它这那该本其此每各某哪谁什怎们咱您"
    "的了在是与和及或也都就还又很太最更再才只已曾正刚会可要想需得使"
    "用请找到去来说问让向从由为以之而但并没不无挺真把将被给对"
    "上下里中内前时后家个位次条"
    "，。；：、,. ;:!?！？()（）【】[]「」<>《》/\\|~`@#$%^&*+=_-"
    "0123456789"
)

# 常见非人名的"名字候选"，防止线索词后接普通词时误判
_NOT_A_NAME = frozenset(
    {
        "用户",
        "联系",
        "姓名",
        "名字",
        "作者",
        "负责",
        "管理",
        "客服",
        "经理",
        "老师",
        "先生",
        "女士",
        "同学",
        "师傅",
        "医生",
        "工程",
        "技术",
        "数据",
        "服务",
        "系统",
        "文件",
        "日志",
        "报错",
        "异常",
        "错误",
        "信息",
        "内容",
        "文本",
    }
)

_ORG_SUFFIXES = (
    "股份有限公司",
    "有限责任公司",
    "集团有限公司",
    "有限公司",
    "分公司",
    "集团",
    "公司",
    "银行",
    "医院",
    "大学",
    "学院",
    "研究院",
    "研究所",
    "事务所",
    "工作室",
    "信息技术",
    "网络科技",
    "数据中心",
    "科技",
    "工厂",
)

_LOCATION_CUES = (
    "在",
    "到",
    "来自",
    "位于",
    "住在",
    "住",
    "迁往",
    "搬到",
    "赴",
    "前往",
    "返回",
    "抵达",
    "发往",
    "寄往",
    "坐标",
    "地区",
    "城市",
    "机场",
    "车站",
    "出差",
    "部署",
    "机房",
    "省",
    "市",
    "县",
    "区",
)

_ADDRESS_CUE_RE = re.compile(
    r"(?:地址|所在地点|所在地|住址|现居|现住|户籍|籍贯|工作地点|期望城市|城市|地点|收货地址)\s*[:：]\s*([^\n，。;；]{4,80})"
)
_ORG_CUE_RE = re.compile(
    r"(?:公司名称|单位名称|企业名称|品牌|单位|公司|院系|学校|院校|毕业院校|就读院校|所在院校)"
    r"\s*[:：]\s*([^\n，。;；]{2,40})"
)
_MAJOR_CUE_RE = re.compile(r"(?:所学专业|专业)\s*[:：]\s*([^\n，。;；]{2,25})")
_PERSON_CUE_RE = re.compile(
    r"(?:联系人|姓名|名字|我叫|作者|负责人|收件人|签收人|办理人|经办人|申请人|员工|用户|用户名)"
    r"\s*[:：为是,，]?\s*([\u4e00-\u9fa5]{2,4})"
)
_PERSON_TITLE_RE = re.compile(r"([\u4e00-\u9fa5]{2,4})(?:先生|女士|老师|经理|总监|主任|工程师|同学|师傅|医生|老板)")
# 简历式写法："王雨寒求职意向：运维工程师"、"李雷\n\n求职意向：后端"
# 只保留"岗位/联系方式"这类强简历表头线索，避免把"金额大数据专业"之类的普通短语当人名。
_PERSON_RESUME_RE = re.compile(
    r"([\u4e00-\u9fa5]{2,4})\s{0,4}(?=(?:求职意向|应聘|个人简历|简历|联系方式|政治面貌|毕业院校|现居|期望职位|求职岗位))"
)
_EN_PERSON_RE = re.compile(r"(?<![A-Za-z])([A-Z][a-z]{1,15})\s+([A-Z][a-z]{1,20})(?![A-Za-z])")
# 英文简历常见全大写姓氏："WANG Yuhan"
_EN_PERSON_CAPS_FIRST_RE = re.compile(r"(?<![A-Za-z])([A-Z]{2,15})\s+([A-Z][a-z]{1,20})(?![A-Za-z])")
_EN_PERSON_CAPS_LAST_RE = re.compile(r"(?<![A-Za-z])([A-Z][a-z]{1,20})\s+([A-Z]{2,15})(?![A-Za-z])")
_EN_ORG_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,3})\s+"
    r"(?:Inc\.?|Ltd\.?|LLC|Corp\.?|GmbH|Co\.|Limited|Group)(?![A-Za-z0-9])"
)


def _read_lines(name: str) -> tuple[str, ...]:
    path = _DATA_DIR / name
    if not path.exists():  # pragma: no cover - 打包缺文件时给出明确错误
        raise FileNotFoundError(f"软隐私词表缺失：{path}")
    values = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return tuple(v for v in values if v)


@functools.lru_cache(maxsize=None)
def surnames() -> tuple[str, ...]:
    return tuple(sorted(_read_lines("surnames.txt"), key=len, reverse=True))


@functools.lru_cache(maxsize=None)
def locations() -> tuple[str, ...]:
    return tuple(sorted(_read_lines("locations.txt"), key=len, reverse=True))


@functools.lru_cache(maxsize=None)
def _location_re() -> re.Pattern[str]:
    # 长词优先，避免 "北京市" 只被切出 "北京"
    return re.compile("|".join(re.escape(v) for v in locations()))


@functools.lru_cache(maxsize=None)
def first_names() -> frozenset[str]:
    return frozenset(_read_lines("english_first_names.txt"))


@functools.lru_cache(maxsize=None)
def last_names() -> frozenset[str]:
    return frozenset(_read_lines("english_last_names.txt"))


def _is_cjk(ch: str) -> bool:
    return "\u4e00" <= ch <= "\u9fa5"


def _all_cjk(value: str) -> bool:
    return bool(value) and all(_is_cjk(c) for c in value)


def is_plausible_person_name(value: str) -> bool:
    """中文人名可信度校验：姓氏表开头 + 长度 2-4 + 无虚词 + 非常见词。"""
    if not (2 <= len(value) <= 4) or not _all_cjk(value):
        return False
    if value in _NOT_A_NAME:
        return False
    if any(c in _NAME_STOP_CHARS for c in value):
        return False
    if len(value) >= 3 and value[:2] in surnames():
        return True
    return value[0] in surnames()


def _org_span_end(text: str, suffix_end: int) -> tuple[int, int] | None:
    """从机构后缀向前扫描，返回 (start, end)；无法定位到可信前缀时返回 None。"""
    start = suffix_end
    limit = max(0, suffix_end - 12)
    while start > limit:
        ch = text[start - 1]
        if _is_cjk(ch) and ch not in _ORG_STOP_CHARS:
            start -= 1
            continue
        break
    # 向前扫描后，再确保前缀不以虚词开头
    while start < suffix_end and text[start] in _ORG_STOP_CHARS:
        start += 1
    prefix = text[start : suffix_end]
    if not prefix or not _all_cjk(prefix):
        return None
    # 至少 2 个字的机构名主体，"公司" 这类裸后缀不算
    if len(prefix) < 2:
        return None
    if text[start:suffix_end].startswith(("公司", "集团", "银行", "医院", "大学", "学院")):
        return None
    return start, suffix_end


def _find_organizations(text: str) -> list[Candidate]:
    hits: list[Candidate] = []
    for match in _ORG_CUE_RE.finditer(text):
        value = match.group(1)
        if value and not any(v in value for v in ("暂无", "无", "未知")):
            start, end = match.span(1)
            hits.append(Candidate(start=start, end=end, entity_type=EntityType.ORGANIZATION, text=value))

    for suffix in _ORG_SUFFIXES:
        for match in re.finditer(re.escape(suffix), text):
            suffix_end = match.end()
            span = _org_span_end(text, suffix_end)
            if span is None:
                continue
            start, end = span
            hits.append(
                Candidate(
                    start=start,
                    end=end,
                    entity_type=EntityType.ORGANIZATION,
                    text=text[start:end],
                )
            )

    for match in _EN_ORG_RE.finditer(text):
        start, end = match.span(0)
        hits.append(
            Candidate(start=start, end=end, entity_type=EntityType.ORGANIZATION, text=text[start:end])
        )
    return hits


def _find_locations(text: str) -> list[Candidate]:
    hits: list[Candidate] = []

    # 1) 线索式地址：地址：北京市海淀区中关村大街1号
    for match in _ADDRESS_CUE_RE.finditer(text):
        value = match.group(1).strip()
        if len(value) < 4:
            continue
        if not any(token in value for token in ("省", "市", "区", "县", "镇", "村", "路", "街", "号", "巷")):
            continue
        start = match.start(1) + (len(match.group(1)) - len(match.group(1).lstrip()))
        end = start + len(value)
        hits.append(Candidate(start=start, end=end, entity_type=EntityType.LOCATION, text=text[start:end]))

    # 2) 地名词表：带省市县区后缀的直接命中；裸地名要求附近有位置线索
    for match in _location_re().finditer(text):
        value = match.group(0)
        prev = text[match.start() - 1] if match.start() > 0 else ""
        nxt = text[match.end()] if match.end() < len(text) else ""
        if prev and _is_cjk(prev) and not value.endswith(("省", "市", "区", "县", "镇")):
            continue
        if value.endswith(("省", "市", "区", "县", "镇")):
            hits.append(
                Candidate(
                    start=match.start(),
                    end=match.end(),
                    entity_type=EntityType.LOCATION,
                    text=value,
                )
            )
            continue
        window = text[max(0, match.start() - 8) : match.start()]
        if any(cue in window for cue in _LOCATION_CUES) or nxt in "省市县区镇":
            hits.append(
                Candidate(
                    start=match.start(),
                    end=match.end(),
                    entity_type=EntityType.LOCATION,
                    text=value,
                )
            )
    return hits


# 简历文本里常见"职位/职务"字尾直接粘着人名（"...工程师王雨寒求职意向"），
# 匹配到 4 字窗口时先剥掉这些角色后缀字，再校验人名。
_ROLE_PREFIX_CHARS = set("师员长总生工者理管监教师书记主席社部助理实习负责干队组")


def _strip_role_prefix(value: str) -> str:
    while len(value) > 2 and value[0] in _ROLE_PREFIX_CHARS:
        value = value[1:]
    return value


def _find_persons(text: str) -> list[Candidate]:
    hits: list[Candidate] = []

    for match in _PERSON_CUE_RE.finditer(text):
        value = match.group(1)
        if is_plausible_person_name(value):
            start, end = match.span(1)
            hits.append(Candidate(start=start, end=end, entity_type=EntityType.PERSON, text=value))

    for match in _PERSON_TITLE_RE.finditer(text):
        value = match.group(1)
        if is_plausible_person_name(value):
            start, end = match.span(1)
            hits.append(Candidate(start=start, end=end, entity_type=EntityType.PERSON, text=value))

    for match in _PERSON_RESUME_RE.finditer(text):
        raw = match.group(1)
        value = _strip_role_prefix(raw)
        if not is_plausible_person_name(value):
            continue
        start = match.start(1) + (len(raw) - len(value))
        end = match.end(1)
        hits.append(Candidate(start=start, end=end, entity_type=EntityType.PERSON, text=value))

    for match in _EN_PERSON_RE.finditer(text):
        first, last = match.group(1), match.group(2)
        if first.lower() in first_names() and last.lower() in last_names():
            start, end = match.span(0)
            hits.append(
                Candidate(start=start, end=end, entity_type=EntityType.PERSON, text=text[start:end])
            )

    for pattern, caps_group, given_group in (
        (_EN_PERSON_CAPS_FIRST_RE, 1, 2),  # WANG Yuhan
        (_EN_PERSON_CAPS_LAST_RE, 2, 1),  # Yuhan WANG
    ):
        for match in pattern.finditer(text):
            surname = match.group(caps_group)
            given = match.group(given_group)
            if len(surname) >= 2 and surname.lower() in last_names() and given[0].isupper():
                start, end = match.span(0)
                hits.append(
                    Candidate(start=start, end=end, entity_type=EntityType.PERSON, text=text[start:end])
                )
    return hits


def _find_majors(text: str) -> list[Candidate]:
    """专业名称：简历里"专业：大数据管理与应用"这类写法。"""
    hits: list[Candidate] = []
    for match in _MAJOR_CUE_RE.finditer(text):
        value = match.group(1).strip()
        if len(value) < 2:
            continue
        start, end = match.span(1)
        hits.append(Candidate(start=start, end=end, entity_type=EntityType.MAJOR, text=value))
    return hits


def find_all(text: str) -> list[Candidate]:
    """返回全部软隐私候选（未做重叠消解）。"""
    return [*_find_locations(text), *_find_organizations(text), *_find_persons(text), *_find_majors(text)]
