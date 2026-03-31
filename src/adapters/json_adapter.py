# -*- coding: utf-8 -*-
"""
JSON 格式病历时间戳数据适配器
支持嵌套结构和平铺结构，自动展平嵌套字段
"""

import json
import pandas as pd
from typing import Optional, Dict, List, Any, Union
from collections import defaultdict

# 复用 CSV 适配器中的别名映射
from .csv_adapter import COLUMN_ALIAS_MAP, STANDARD_COLUMNS, normalize_column_name, get_column_mapping, rename_columns, get_unmapped_columns


def _flatten_dict(d: Dict[str, Any], parent_key: str = '', sep: str = '_') -> Dict[str, Any]:
    """
    将嵌套字典展平为单层字典

    Args:
        d: 嵌套字典
        parent_key: 父级键名前缀
        sep: 层级分隔符

    Returns:
        展平后的字典
    """
    items: List[tuple] = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(_flatten_dict(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            # 将列表转为字符串存储（保留信息但避免复杂结构）
            if len(v) == 0:
                items.append((new_key, None))
            elif len(v) == 1:
                items.append((new_key, v[0]))
            else:
                # 多元素列表，转为 JSON 字符串
                items.append((new_key, json.dumps(v, ensure_ascii=False)))
        else:
            items.append((new_key, v))
    return dict(items)


def _normalize_json_column_name(column: str) -> Optional[str]:
    """
    将 JSON 展平后的列名标准化，尝试多种匹配方式

    Args:
        column: 原始列名（可能是展平后的嵌套名）

    Returns:
        标准列名，如果无法识别则返回 None
    """
    col_stripped = str(column).strip()

    # 1. 精确匹配标准列名
    if col_stripped in STANDARD_COLUMNS:
        return col_stripped

    # 2. 大小写不敏感匹配标准列名
    col_lower = col_stripped.lower()
    for std_col in STANDARD_COLUMNS:
        if std_col.lower() == col_lower:
            return std_col

    # 3. 查找别名映射
    if col_stripped in COLUMN_ALIAS_MAP:
        return COLUMN_ALIAS_MAP[col_stripped]

    # 4. 大小写不敏感匹配别名
    for alias, std_col in COLUMN_ALIAS_MAP.items():
        if alias.lower() == col_lower:
            return std_col

    # 5. 模糊匹配（包含关系）
    for alias, std_col in COLUMN_ALIAS_MAP.items():
        if col_lower in alias.lower() or alias.lower() in col_lower:
            return std_col

    return None


def _get_column_mapping_json(df: pd.DataFrame) -> Dict[str, str]:
    """
    获取 DataFrame 列名到标准列名的映射关系（JSON 专用）

    Args:
        df: 原始 DataFrame

    Returns:
        映射字典 {原始列名: 标准列名}
    """
    mapping = {}
    for col in df.columns:
        normalized = _normalize_json_column_name(col)
        if normalized is not None:
            mapping[col] = normalized
    return mapping


def _rename_columns_json(df: pd.DataFrame) -> pd.DataFrame:
    """
    重命名 DataFrame 列名为标准列名（JSON 专用）

    Args:
        df: 原始 DataFrame

    Returns:
        列名标准化后的 DataFrame
    """
    mapping = _get_column_mapping_json(df)
    if mapping:
        df = df.rename(columns=mapping)
    return df


def _get_unmapped_columns_json(df: pd.DataFrame) -> List[str]:
    """
    获取未能映射的列名（JSON 专用）

    Args:
        df: 原始 DataFrame

    Returns:
        未能映射的列名列表
    """
    mapping = _get_column_mapping_json(df)
    return [col for col in df.columns if col not in mapping]


def _load_json_data(file_path: str) -> Union[List[Dict], Dict]:
    """
    加载 JSON 文件内容

    支持两种格式：
    1. 数组格式：[{}, {}, ...]
    2. 对象格式：{"data": [...]}

    Args:
        file_path: JSON 文件路径

    Returns:
        解析后的数据（列表或字典）
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read().strip()

    # 尝试解析为 JSON
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        # 尝试读取后解析
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

    return data


def _extract_records_from_json(data: Union[List[Dict], Dict]) -> List[Dict]:
    """
    从 JSON 数据中提取记录列表

    Args:
        data: JSON 数据

    Returns:
        记录列表
    """
    if isinstance(data, list):
        # 数组格式：直接返回
        return data
    elif isinstance(data, dict):
        # 对象格式：尝试找数据数组
        data_keys = ["data", "records", "items", "result", "list", "rows", "records_list"]
        found = False

        for key in data_keys:
            if key in data and isinstance(data[key], list):
                found = True
                return data[key]

        if not found:
            # 如果没找到标准键，取第一个列表值
            for value in data.values():
                if isinstance(value, list) and len(value) > 0 and isinstance(value[0], dict):
                    return value

            # 最后一个尝试：将整个字典转为一列记录
            return [data]
    else:
        raise ValueError(f"不支持的 JSON 格式: {type(data)}")

    return [data]


class JSONAdapter:
    """
    JSON 格式病历时间戳数据适配器

    提供 JSON 文件加载和列名标准化功能，支持：
    - 嵌套结构和平铺结构两种格式
    - 自动展平嵌套字段
    - 多种列名别名自动识别
    - 标准化列名输出
    - 加载报告生成
    """

    def __init__(self, encoding: str = "utf-8", flatten_sep: str = "_"):
        """
        初始化 JSON 适配器

        Args:
            encoding: 文件编码，默认 utf-8
            flatten_sep: 嵌套字段展平时的分隔符，默认下划线
        """
        self.encoding = encoding
        self.flatten_sep = flatten_sep
        self.last_mapping: Dict[str, str] = {}
        self.unmapped_columns: List[str] = []
        self.flattened_fields: List[str] = []
        self.nested_keys_found: Dict[str, List[str]] = defaultdict(list)

    def load(self, file_path: str) -> pd.DataFrame:
        """
        加载 JSON 文件并标准化列名

        Args:
            file_path: JSON 文件路径

        Returns:
            列名标准化后的 DataFrame
        """
        # 加载 JSON 数据
        data = _load_json_data(file_path)

        # 提取记录列表
        records = _extract_records_from_json(data)

        # 展平嵌套结构
        flattened_records = []
        for record in records:
            if isinstance(record, dict):
                flat_record = _flatten_dict(record, sep=self.flatten_sep)
                flattened_records.append(flat_record)
            else:
                flattened_records.append(record)

        # 转为 DataFrame
        df = pd.DataFrame(flattened_records)

        # 清理列名（去除首尾空白）
        df.columns = df.columns.astype(str).str.strip()

        # 记录映射关系
        self.last_mapping = _get_column_mapping_json(df)
        self.unmapped_columns = _get_unmapped_columns_json(df)

        # 记录被展平的嵌套字段
        self.flattened_fields = [
            col for col in df.columns
            if self.flatten_sep in col and col not in self.last_mapping
        ]

        # 重命名列
        df = _rename_columns_json(df)

        return df

    def get_mapping_report(self) -> str:
        """
        获取列名映射报告

        Returns:
            格式化的映射报告字符串
        """
        lines = ["=== JSON 列名映射报告 ==="]

        if not self.last_mapping and not self.flattened_fields:
            lines.append("无列名被映射")
            return "\n".join(lines)

        lines.append(f"\n已映射列名 ({len(self.last_mapping)} 个):")
        for original, standard in self.last_mapping.items():
            if original != standard:
                lines.append(f"  {original} -> {standard}")
            else:
                lines.append(f"  {original} (无需转换)")

        if self.unmapped_columns:
            lines.append(f"\n未映射列名 ({len(self.unmapped_columns)} 个):")
            for col in self.unmapped_columns:
                lines.append(f"  {col}")

        if self.flattened_fields:
            lines.append(f"\n展平的嵌套字段 ({len(self.flattened_fields)} 个):")
            for col in self.flattened_fields[:20]:  # 最多显示20个
                lines.append(f"  {col}")
            if len(self.flattened_fields) > 20:
                lines.append(f"  ... 还有 {len(self.flattened_fields) - 20} 个")

        return "\n".join(lines)

    @staticmethod
    def get_supported_aliases() -> Dict[str, List[str]]:
        """
        获取所有支持的列名别名

        Returns:
            按标准列名分组的别名列表
        """
        aliases_by_standard = {}
        for alias, std_col in COLUMN_ALIAS_MAP.items():
            if std_col not in aliases_by_standard:
                aliases_by_standard[std_col] = []
            aliases_by_standard[std_col].append(alias)

        return aliases_by_standard

    @staticmethod
    def is_valid_json_file(file_path: str) -> bool:
        """
        检查文件是否为有效的 JSON 文件

        Args:
            file_path: 文件路径

        Returns:
            是否为有效的 JSON 文件
        """
        return file_path.lower().endswith('.json')
