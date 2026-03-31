# -*- coding: utf-8 -*-
"""
数据加载模块
支持 CSV/Excel/JSON 三种格式的病历时间戳数据加载
"""

import json
import os
from pathlib import Path
from typing import Optional, List, Tuple

import pandas as pd

from .parser import parse_timestamp


# 时间列名候选列表（支持多种常见列名）
TIME_COLUMN_CANDIDATES = [
    # 标准化列名
    "create_time", "modify_time", "sign_time", "print_time", "client_time", "server_time",
    # 中文列名
    "创建时间", "修改时间", "审签时间", "打印时间", "客户端时间", "服务器时间",
    # 常见变体
    "文书创建时间", "病历创建时间", "创建日期", "修改日期",
    "文书修改时间", "病历修改时间",
    "审签时间", "签发时间", "审核时间",
    "打印时间", "输出时间",
    "客户端时间", "本地时间",
    "服务器时间", "服务端时间",
    # 其他常见别名
    "time_created", "time_modified", "time_signed", "time_printed",
    "created_at", "modified_at", "signed_at", "printed_at",
    "ctime", "mtime", "stime", "ptime",
]


def _is_time_column(column_name: str) -> bool:
    """判断列名是否为时间列"""
    col_lower = column_name.lower().strip()
    for candidate in TIME_COLUMN_CANDIDATES:
        if candidate.lower() == col_lower:
            return True
    return False


def infer_datetime_columns(df: pd.DataFrame) -> List[str]:
    """
    自动识别 DataFrame 中的时间列

    Args:
        df: pandas DataFrame

    Returns:
        时间列名列表
    """
    datetime_columns = []

    for col in df.columns:
        col_str = str(col).strip()

        # 首先检查列名是否匹配时间列候选
        if _is_time_column(col_str):
            datetime_columns.append(col)
            continue

        # 尝试推断：如果列值看起来像时间，也纳入
        if df[col].dtype == object:
            sample = df[col].dropna().head(10)
            time_like_count = 0
            for val in sample:
                val_str = str(val).strip()
                # 检查是否包含日期时间特征字符
                if any(char in val_str for char in ['-', '/', '年', '月', '日', '时', '分']):
                    time_like_count += 1

            # 如果超过50%样本像时间，则认为是时间列
            if len(sample) > 0 and time_like_count / len(sample) > 0.5:
                datetime_columns.append(col)

    return datetime_columns


def _convert_datetime_columns(df: pd.DataFrame, datetime_columns: List[str]) -> pd.DataFrame:
    """
    将识别出的时间列转换为 datetime 类型

    Args:
        df: 原始 DataFrame
        datetime_columns: 时间列名列表

    Returns:
        转换后的 DataFrame
    """
    df = df.copy()

    for col in datetime_columns:
        if col in df.columns:
            # 使用 parser 解析时间，支持多种格式
            df[col] = df[col].apply(lambda x: parse_timestamp(x) if pd.notna(x) else None)

    return df


def _load_csv(file_path: str, **kwargs) -> pd.DataFrame:
    """加载 CSV 文件"""
    df = pd.read_csv(file_path, **kwargs)
    return df


def _load_excel(file_path: str, **kwargs) -> pd.DataFrame:
    """加载 Excel 文件"""
    # 获取所有工作表名
    xls = pd.ExcelFile(file_path)
    sheet_names = xls.sheet_names

    # 默认读取第一个工作表
    df = pd.read_excel(file_path, sheet_name=sheet_names[0] if len(sheet_names) > 0 else 0, **kwargs)

    return df


def _load_json(file_path: str, **kwargs) -> pd.DataFrame:
    """
    加载 JSON 文件

    支持两种格式：
    1. 数组格式：[{}, {}, ...]
    2. 对象格式：{"data": [...]}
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

    # 判断格式
    if isinstance(data, list):
        # 数组格式：直接转为 DataFrame
        df = pd.DataFrame(data)
    elif isinstance(data, dict):
        # 对象格式：尝试找数据数组
        # 常见的键名
        data_keys = ["data", "records", "items", "result", "list", "rows"]
        found = False

        for key in data_keys:
            if key in data and isinstance(data[key], list):
                df = pd.DataFrame(data[key])
                found = True
                break

        if not found:
            # 如果没找到标准键，取第一个列表值
            for value in data.values():
                if isinstance(value, list):
                    df = pd.DataFrame(value)
                    found = True
                    break

            if not found:
                # 最后一个尝试：将整个字典转为一列
                df = pd.DataFrame([data])
    else:
        raise ValueError(f"不支持的 JSON 格式: {type(data)}")

    return df


def detect_file_format(file_path: str) -> str:
    """
    根据文件扩展名检测文件格式

    Args:
        file_path: 文件路径

    Returns:
        格式类型：'csv', 'excel', 'json'
    """
    ext = Path(file_path).suffix.lower()

    if ext == '.csv':
        return 'csv'
    elif ext in ['.xlsx', '.xls']:
        return 'excel'
    elif ext == '.json':
        return 'json'
    else:
        raise ValueError(f"不支持的文件格式: {ext}，支持的格式：.csv, .xlsx, .xls, .json")


def load_data(file_path: str, file_format: Optional[str] = None) -> pd.DataFrame:
    """
    加载病历时间戳数据

    支持 CSV、Excel、JSON 三种格式，自动检测文件格式并推断时间列类型。

    Args:
        file_path: 数据文件路径
        file_format: 文件格式，可选值：'csv', 'excel', 'json'。
                    如果为 None，则根据文件扩展名自动检测。

    Returns:
        pandas DataFrame，时间列已转换为 datetime 类型

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 不支持的文件格式

    Example:
        >>> df = load_data('data/sample_data.csv')
        >>> df = load_data('data/sample.xlsx', file_format='excel')
    """
    # 检查文件是否存在
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    # 检测文件格式
    if file_format is None:
        file_format = detect_file_format(file_path)

    # 根据格式加载数据
    if file_format == 'csv':
        df = _load_csv(file_path)
    elif file_format == 'excel':
        df = _load_excel(file_path)
    elif file_format == 'json':
        df = _load_json(file_path)
    else:
        raise ValueError(f"不支持的文件格式: {file_format}，支持的格式：csv, excel, json")

    # 清理列名（去除首尾空白）
    df.columns = df.columns.astype(str).str.strip()

    # 推断并转换时间列
    datetime_columns = infer_datetime_columns(df)
    if datetime_columns:
        df = _convert_datetime_columns(df, datetime_columns)

    return df


def get_data_info(df: pd.DataFrame) -> dict:
    """
    获取数据基本信息

    Args:
        df: pandas DataFrame

    Returns:
        包含数据信息的字典
    """
    info = {
        "total_records": len(df),
        "total_columns": len(df.columns),
        "columns": df.columns.tolist(),
        "datetime_columns": [],
        "memory_usage": df.memory_usage(deep=True).sum(),
    }

    # 识别 datetime 列
    for col in df.columns:
        if df[col].dtype == 'datetime64[ns]' or pd.api.types.is_datetime64_any_dtype(df[col]):
            info["datetime_columns"].append(col)

    return info
