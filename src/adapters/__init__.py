# -*- coding: utf-8 -*-
"""
数据适配器包
提供多种格式数据的加载和列名标准化功能
"""

from .csv_adapter import CSVAdapter
from .excel_adapter import ExcelAdapter
from .json_adapter import JSONAdapter

__all__ = ["CSVAdapter", "ExcelAdapter", "JSONAdapter"]
