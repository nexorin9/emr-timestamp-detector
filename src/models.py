# -*- coding: utf-8 -*-
"""
病历时间戳数据模型
定义 TimestampRecord 和 Contradiction 数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class ContradictionType(Enum):
    """矛盾类型枚举"""
    REVERSE_FLOW = "reverse_flow"           # 时间倒流
    TIME_LOOP = "time_loop"                 # 循环时间线
    PRINT_PARADOX = "print_paradox"          # 打印悖论
    OFF_HOURS = "off_hours"                 # 非工作时间
    EFFICIENCY_ANOMALY = "efficiency_anomaly"  # 效率异常

    @property
    def display_name(self) -> str:
        """中文显示名称"""
        names = {
            "reverse_flow": "时间倒流",
            "time_loop": "循环时间线",
            "print_paradox": "打印悖论",
            "off_hours": "非工作时间",
            "efficiency_anomaly": "效率异常",
        }
        return names.get(self.value, self.value)

    @property
    def severity_weight(self) -> int:
        """矛盾类型的基础严重度权重（1-3，3最严重）"""
        weights = {
            "reverse_flow": 2,        # 倒流通常为中高风险
            "time_loop": 3,           # 循环时间线最可疑
            "print_paradox": 2,       # 打印悖论为中高风险
            "off_hours": 1,           # 非工作时间可能合理
            "efficiency_anomaly": 2,  # 效率异常为中高风险
        }
        return weights.get(self.value, 1)


@dataclass
class TimestampRecord:
    """
    病历文书时间戳记录

    Attributes:
        doc_id: 文书唯一标识
        patient_id: 患者ID
        dept: 科室
        author: 作者/书写人
        create_time: 创建时间
        modify_time: 修改时间
        sign_time: 审签时间
        print_time: 打印时间
        client_time: 客户端时间（可能与服务器时间不一致）
        server_time: 服务器时间
    """
    doc_id: str
    patient_id: str
    dept: str
    author: str
    create_time: Optional[datetime] = None
    modify_time: Optional[datetime] = None
    sign_time: Optional[datetime] = None
    print_time: Optional[datetime] = None
    client_time: Optional[datetime] = None
    server_time: Optional[datetime] = None

    def to_dict(self) -> dict:
        """转换为字典格式，便于序列化"""
        return {
            "doc_id": self.doc_id,
            "patient_id": self.patient_id,
            "dept": self.dept,
            "author": self.author,
            "create_time": self.create_time.isoformat() if self.create_time else None,
            "modify_time": self.modify_time.isoformat() if self.modify_time else None,
            "sign_time": self.sign_time.isoformat() if self.sign_time else None,
            "print_time": self.print_time.isoformat() if self.print_time else None,
            "client_time": self.client_time.isoformat() if self.client_time else None,
            "server_time": self.server_time.isoformat() if self.server_time else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TimestampRecord":
        """从字典创建对象"""
        time_fields = ["create_time", "modify_time", "sign_time", "print_time", "client_time", "server_time"]
        record_data = {}
        for key, value in data.items():
            if key in time_fields and value is not None and not isinstance(value, datetime):
                # 如果是字符串，尝试解析
                if isinstance(value, str):
                    from .parser import parse_timestamp
                    record_data[key] = parse_timestamp(value)
                else:
                    record_data[key] = value
            else:
                record_data[key] = value
        return cls(**record_data)


@dataclass
class Contradiction:
    """
    时间戳矛盾记录

    Attributes:
        record_id: 涉及的文书ID
        contradiction_type: 矛盾类型
        severity: 严重度（1=低, 2=中, 3=高）
        description: 矛盾描述
        details: 矛盾详情（包含具体的时间值、计算过程等）
        patient_id: 患者ID（用于关联）
        dept: 科室（用于分类统计）
        author: 作者（用于归因）
    """
    record_id: str
    contradiction_type: ContradictionType
    severity: int
    description: str
    details: dict = field(default_factory=dict)
    patient_id: Optional[str] = None
    dept: Optional[str] = None
    author: Optional[str] = None

    def __post_init__(self):
        """验证严重度范围"""
        if not 1 <= self.severity <= 3:
            raise ValueError(f"严重度必须在1-3之间，当前值: {self.severity}")

    def to_dict(self) -> dict:
        """转换为字典格式，便于序列化和报告生成"""
        return {
            "record_id": self.record_id,
            "contradiction_type": self.contradiction_type.value,
            "contradiction_type_name": self.contradiction_type.display_name,
            "severity": self.severity,
            "description": self.description,
            "details": self.details,
            "patient_id": self.patient_id,
            "dept": self.dept,
            "author": self.author,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Contradiction":
        """从字典创建对象"""
        if isinstance(data.get("contradiction_type"), str):
            ctype = ContradictionType(data["contradiction_type"])
        else:
            ctype = data["contradiction_type"]
        return cls(
            record_id=data["record_id"],
            contradiction_type=ctype,
            severity=data["severity"],
            description=data["description"],
            details=data.get("details", {}),
            patient_id=data.get("patient_id"),
            dept=data.get("dept"),
            author=data.get("author"),
        )

    def __str__(self) -> str:
        """字符串表示"""
        severity_label = {1: "低", 2: "中", 3: "高"}
        return (
            f"[{severity_label[self.severity]}级:{self.contradiction_type.display_name}] "
            f"文书{self.record_id}: {self.description}"
        )
