# -*- coding: utf-8 -*-
"""
CSV 格式病历时间戳数据适配器
支持自动列名映射，处理多种列名别名
"""

import pandas as pd
from typing import Optional, Dict, List, Tuple


# 标准列名定义
STANDARD_COLUMNS = [
    "doc_id",
    "patient_id",
    "dept",
    "author",
    "create_time",
    "modify_time",
    "sign_time",
    "print_time",
    "client_time",
    "server_time",
]


# 列名别名映射表（别名 -> 标准列名）
COLUMN_ALIAS_MAP: Dict[str, str] = {
    # 文书ID 别名
    "文书ID": "doc_id",
    "文档ID": "doc_id",
    "docid": "doc_id",
    "document_id": "doc_id",
    "文书编号": "doc_id",
    "文档编号": "doc_id",
    "record_id": "doc_id",
    "文书编号ID": "doc_id",
    "医疗文书ID": "doc_id",

    # 患者ID 别名
    "患者ID": "patient_id",
    "patientid": "patient_id",
    "pat_id": "patient_id",
    "patient_id": "patient_id",
    "patientno": "patient_id",
    "patient_no": "patient_id",
    "病历号": "patient_id",
    "门诊号": "patient_id",
    "住院号": "patient_id",
    "就诊ID": "patient_id",

    # 科室别名
    "科室": "dept",
    "dept_name": "dept",
    "department": "dept",
    "department_name": "dept",
    "科室名称": "dept",
    "开单科室": "dept",
    "执行科室": "dept",

    # 作者别名
    "作者": "author",
    "书写人": "author",
    "doctor": "author",
    "physician": "author",
    "attending": "author",
    "主治医生": "author",
    "责任医生": "author",
    "经治医生": "author",
    "操作人": "author",
    "操作者": "author",
    "record_author": "author",

    # 创建时间别名
    "创建时间": "create_time",
    "文书创建时间": "create_time",
    "病历创建时间": "create_time",
    "create_time": "create_time",
    "create_at": "create_time",
    "created_at": "create_time",
    "ctime": "create_time",
    "time_created": "create_time",
    "新建时间": "create_time",
    "记录创建时间": "create_time",

    # 修改时间别名
    "修改时间": "modify_time",
    "文书修改时间": "modify_time",
    "病历修改时间": "modify_time",
    "modify_time": "modify_time",
    "modify_at": "modify_time",
    "modified_at": "modify_time",
    "mtime": "modify_time",
    "time_modified": "modify_time",
    "编辑时间": "modify_time",
    "最后修改时间": "modify_time",
    "更新和时间": "modify_time",

    # 审签时间别名
    "审签时间": "sign_time",
    "签发时间": "sign_time",
    "审核时间": "sign_time",
    "审批时间": "sign_time",
    "sign_time": "sign_time",
    "sign_at": "sign_time",
    "signed_at": "sign_time",
    "stime": "sign_time",
    "time_signed": "sign_time",
    "签名时间": "sign_time",
    "签署时间": "sign_time",
    "会签时间": "sign_time",

    # 打印时间别名
    "打印时间": "print_time",
    "输出时间": "print_time",
    "print_time": "print_time",
    "print_at": "print_time",
    "printed_at": "print_time",
    "ptime": "print_time",
    "time_printed": "print_time",
    "打印日期": "print_time",
    "输出日期": "print_time",

    # 客户端时间别名
    "客户端时间": "client_time",
    "本地时间": "client_time",
    "client_time": "client_time",
    "client_at": "client_time",
    "local_time": "client_time",
    "local_at": "client_time",
    "client_timestamp": "client_time",
    "本地时间戳": "client_time",

    # 服务器时间别名
    "服务器时间": "server_time",
    "服务端时间": "server_time",
    "server_time": "server_time",
    "server_at": "server_time",
    "server_timestamp": "server_time",
    "服务端时间戳": "server_time",
    "系统时间": "server_time",
    "time_server": "server_time",
}


def normalize_column_name(column: str) -> Optional[str]:
    """
    将列名标准化，尝试多种匹配方式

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


def get_column_mapping(df: pd.DataFrame) -> Dict[str, str]:
    """
    获取 DataFrame 列名到标准列名的映射关系

    Args:
        df: 原始 DataFrame

    Returns:
        映射字典 {原始列名: 标准列名}
    """
    mapping = {}
    for col in df.columns:
        normalized = normalize_column_name(col)
        if normalized is not None:
            mapping[col] = normalized
    return mapping


def rename_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    重命名 DataFrame 列名为标准列名

    Args:
        df: 原始 DataFrame

    Returns:
        列名标准化后的 DataFrame
    """
    mapping = get_column_mapping(df)
    if mapping:
        df = df.rename(columns=mapping)
    return df


def get_unmapped_columns(df: pd.DataFrame) -> List[str]:
    """
    获取未能映射的列名

    Args:
        df: 原始 DataFrame

    Returns:
        未能映射的列名列表
    """
    mapping = get_column_mapping(df)
    return [col for col in df.columns if col not in mapping]


class CSVAdapter:
    """
    CSV 格式病历时间戳数据适配器

    提供 CSV 文件加载和列名标准化功能，支持：
    - 多种列名别名自动识别
    - 标准化列名输出
    - 加载报告生成
    """

    def __init__(self, encoding: str = "utf-8", delimiter: str = ","):
        """
        初始化 CSV 适配器

        Args:
            encoding: 文件编码，默认 utf-8
            delimiter: 分隔符，默认逗号
        """
        self.encoding = encoding
        self.delimiter = delimiter
        self.last_mapping: Dict[str, str] = {}
        self.unmapped_columns: List[str] = []

    def load(self, file_path: str) -> pd.DataFrame:
        """
        加载 CSV 文件并标准化列名

        Args:
            file_path: CSV 文件路径

        Returns:
            列名标准化后的 DataFrame
        """
        df = pd.read_csv(file_path, encoding=self.encoding, delimiter=self.delimiter)

        # 清理列名（去除首尾空白）
        df.columns = df.columns.astype(str).str.strip()

        # 记录映射关系
        self.last_mapping = get_column_mapping(df)
        self.unmapped_columns = get_unmapped_columns(df)

        # 重命名列
        df = rename_columns(df)

        return df

    def get_mapping_report(self) -> str:
        """
        获取列名映射报告

        Returns:
            格式化的映射报告字符串
        """
        lines = ["=== CSV 列名映射报告 ==="]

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
