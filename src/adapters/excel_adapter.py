# -*- coding: utf-8 -*-
"""
Excel 格式病历时间戳数据适配器
支持 .xlsx/.xls 格式，自动列名映射和日期格式自动识别
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import warnings

# 复用 CSV 适配器中的别名映射
from .csv_adapter import COLUMN_ALIAS_MAP, STANDARD_COLUMNS, normalize_column_name, get_column_mapping, rename_columns, get_unmapped_columns


def normalize_column_name_excel(column: str) -> Optional[str]:
    """
    将 Excel 列名标准化，尝试多种匹配方式

    Args:
        column: 原始列名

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


def get_column_mapping_excel(df: pd.DataFrame) -> Dict[str, str]:
    """
    获取 DataFrame 列名到标准列名的映射关系（Excel 专用）

    Args:
        df: 原始 DataFrame

    Returns:
        映射字典 {原始列名: 标准列名}
    """
    mapping = {}
    for col in df.columns:
        normalized = normalize_column_name_excel(col)
        if normalized is not None:
            mapping[col] = normalized
    return mapping


def rename_columns_excel(df: pd.DataFrame) -> pd.DataFrame:
    """
    重命名 DataFrame 列名为标准列名（Excel 专用）

    Args:
        df: 原始 DataFrame

    Returns:
        列名标准化后的 DataFrame
    """
    mapping = get_column_mapping_excel(df)
    if mapping:
        df = df.rename(columns=mapping)
    return df


def get_unmapped_columns_excel(df: pd.DataFrame) -> List[str]:
    """
    获取未能映射的列名（Excel 专用）

    Args:
        df: 原始 DataFrame

    Returns:
        未能映射的列名列表
    """
    mapping = get_column_mapping_excel(df)
    return [col for col in df.columns if col not in mapping]


def is_excel_date_serial(value) -> bool:
    """
    判断数值是否为 Excel 日期序列号

    Excel 日期序列号特征：
    - 数值类型
    - 范围大致在 1-50000 之间（对应 1900-01-01 到 2036 年左右）

    Args:
        value: 待检测的值

    Returns:
        是否为 Excel 日期序列号
    """
    if pd.isna(value):
        return False
    if isinstance(value, (int, float)):
        # Excel 日期序列号范围：1 到大约 50000（1900-01-01 到 2036-01-01）
        if 1 <= value <= 50000:
            return True
    return False


def excel_serial_to_datetime(serial: float) -> datetime:
    """
    将 Excel 日期序列号转换为 Python datetime

    Excel 日期序列号的bug：
    Excel 错误地认为 1900 年是闰年（因为 Lotus 1-2-3 的 bug）
    所以 Excel 序列号 60 对应 1900-02-29（不存在），序列号 61 才对应 1900-03-01
    我们处理这个 bug 来保证日期转换正确。

    Args:
        serial: Excel 日期序列号

    Returns:
        对应的 datetime 对象
    """
    # Excel 基准日期（1900-01-01，序列号 1）
    # 但要处理 Excel 的 1900 年闰年 bug
    if serial < 60:
        # 1900-01-01 到 1900-02-28
        base_date = datetime(1899, 12, 31)
        return base_date + timedelta(days=int(serial))
    else:
        # 序列号 >= 60 时，需要减去 1 天来补偿 Excel 的 bug
        base_date = datetime(1899, 12, 31)
        return base_date + timedelta(days=int(serial) - 1)


def convert_excel_dates_in_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    自动检测并转换 DataFrame 中的 Excel 日期序列号列

    Args:
        df: 原始 DataFrame

    Returns:
        日期列已转换的 DataFrame
    """
    time_columns = ['create_time', 'modify_time', 'sign_time', 'print_time', 'client_time', 'server_time']

    for col in df.columns:
        if col in time_columns:
            # 检测该列是否包含 Excel 日期序列号
            sample_values = df[col].dropna().head(10)
            excel_date_count = sum(1 for v in sample_values if is_excel_date_serial(v))

            # 如果超过 50% 的样本值看起来像 Excel 日期序列号，就进行转换
            if len(sample_values) > 0 and excel_date_count / len(sample_values) > 0.5:
                try:
                    df[col] = df[col].apply(
                        lambda x: excel_serial_to_datetime(x) if is_excel_date_serial(x) else x
                    )
                except Exception:
                    # 如果转换失败，保留原始值
                    pass

    return df


class ExcelAdapter:
    """
    Excel 格式病历时间戳数据适配器

    提供 Excel 文件加载和列名标准化功能，支持：
    - .xlsx 和 .xls 格式
    - 多种列名别名自动识别
    - Excel 日期序列号自动识别和转换
    - 标准化列名输出
    - 加载报告生成
    """

    def __init__(self, sheet_name: Optional[str] = None):
        """
        初始化 Excel 适配器

        Args:
            sheet_name: 工作表名称或索引，默认第一个工作表
        """
        self.sheet_name = sheet_name  # None 表示使用默认工作表
        self.last_mapping: Dict[str, str] = {}
        self.unmapped_columns: List[str] = []
        self.date_columns_converted: List[str] = []

    def load(self, file_path: str) -> pd.DataFrame:
        """
        加载 Excel 文件并标准化列名

        Args:
            file_path: Excel 文件路径

        Returns:
            列名标准化后的 DataFrame
        """
        # 读取 Excel 文件
        try:
            df = pd.read_excel(file_path, sheet_name=self.sheet_name, engine='openpyxl')
        except Exception:
            # 尝试使用 xlrd 引擎（用于 .xls 文件）
            try:
                df = pd.read_excel(file_path, sheet_name=self.sheet_name, engine='xlrd')
            except Exception as e:
                raise ValueError(f"无法读取 Excel 文件: {file_path}, 错误: {str(e)}")

        # 清理列名（去除首尾空白）
        df.columns = df.columns.astype(str).str.strip()

        # 记录映射关系
        self.last_mapping = get_column_mapping_excel(df)
        self.unmapped_columns = get_unmapped_columns_excel(df)

        # 重命名列
        df = rename_columns_excel(df)

        # 自动转换 Excel 日期序列号
        original_columns = set(df.columns)
        df = convert_excel_dates_in_df(df)

        # 记录哪些列被转换了
        self.date_columns_converted = [col for col in df.columns if col in original_columns]

        return df

    def get_mapping_report(self) -> str:
        """
        获取列名映射报告

        Returns:
            格式化的映射报告字符串
        """
        lines = ["=== Excel 列名映射报告 ==="]

        if not self.last_mapping:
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

        if self.date_columns_converted:
            lines.append(f"\n自动转换的日期列 ({len(self.date_columns_converted)} 个):")
            for col in self.date_columns_converted:
                lines.append(f"  {col} (Excel 日期序列号 -> datetime)")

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
    def is_valid_excel_file(file_path: str) -> bool:
        """
        检查文件是否为有效的 Excel 文件

        Args:
            file_path: 文件路径

        Returns:
            是否为有效的 Excel 文件
        """
        valid_extensions = ['.xlsx', '.xls']
        return any(file_path.lower().endswith(ext) for ext in valid_extensions)