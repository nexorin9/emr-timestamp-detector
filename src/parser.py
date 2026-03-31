# -*- coding: utf-8 -*-
"""
时间戳字段解析器
支持多种时间格式的统一解析
"""

from datetime import datetime
from typing import Optional
import re


def parse_timestamp(value) -> Optional[datetime]:
    """
    解析时间戳字符串为 datetime 对象

    支持格式：
    - %Y-%m-%d %H:%M:%S  (如 2024-01-15 14:30:00)
    - %Y/%m/%d %H:%M:%S  (如 2024/01/15 14:30:00)
    - %Y%m%d%H%M%S       (如 20240115143000)
    - %Y年%m月%d日 %H时%M分%S秒 (如 2024年01月15日 14时30分00秒)

    Args:
        value: 时间戳值，可以是字符串、datetime对象或其他

    Returns:
        datetime 对象，解析失败返回 None
    """
    if value is None:
        return None

    # 如果已经是 datetime 对象，直接返回
    if isinstance(value, datetime):
        return value

    # 如果不是字符串，尝试转换
    if not isinstance(value, str):
        try:
            value = str(value)
        except Exception:
            return None

    # 去除首尾空白
    value = value.strip()

    # 空字符串返回 None
    if not value:
        return None

    # 尝试各种格式
    formats = [
        # 标准格式
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        # 斜杠格式
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%Y/%m/%d",
        # 纯数字格式
        "%Y%m%d%H%M%S",
        "%Y%m%d %H%M%S",
        "%Y%m%d",
        # 中文格式
        "%Y年%m月%d日 %H时%M分%S秒",
        "%Y年%m月%d日 %H时%M分",
        "%Y年%m月%d日 %H时",
        "%Y年%m月%d日",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue

    # 尝试 ISO8601 格式（带时区）
    try:
        # 处理 ISO 格式末尾的 Z 或时区偏移
        value_clean = re.sub(r'[Zz]$', '', value)
        value_clean = re.sub(r'([+-])(\d{2}):?(\d{2})$', r'\1\2\3', value_clean)
        return datetime.fromisoformat(value_clean)
    except Exception:
        pass

    # 尝试正则提取日期时间部分
    # 匹配 YYYY-MM-DD HH:MM:SS 或类似格式
    patterns = [
        r'(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?\s*(\d{1,2})[时:](\d{1,2})[分:](\d{1,2})秒?',
        r'(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?\s*(\d{1,2})[时:](\d{1,2})',
        r'(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?',
        r'(\d{4})(\d{2})(\d{2})\s*(\d{2})(\d{2})(\d{2})',
        r'(\d{4})(\d{2})(\d{2})',
    ]

    for pattern in patterns:
        match = re.match(pattern, value)
        if match:
            groups = match.groups()
            try:
                if len(groups) == 6:
                    return datetime(
                        int(groups[0]), int(groups[1]), int(groups[2]),
                        int(groups[3]), int(groups[4]), int(groups[5])
                    )
                elif len(groups) == 5:
                    return datetime(
                        int(groups[0]), int(groups[1]), int(groups[2]),
                        int(groups[3]), int(groups[4])
                    )
                elif len(groups) == 3:
                    return datetime(int(groups[0]), int(groups[1]), int(groups[2]))
            except (ValueError, IndexError):
                continue

    return None


def parse_timestamp_safe(value, default: Optional[datetime] = None) -> Optional[datetime]:
    """
    安全解析时间戳，解析失败返回默认值

    Args:
        value: 时间戳值
        default: 解析失败时返回的默认值

    Returns:
        datetime 对象或默认值
    """
    result = parse_timestamp(value)
    return result if result is not None else default