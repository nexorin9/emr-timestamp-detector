# -*- coding: utf-8 -*-
"""
CLI 报告生成器
输出格式化 ASCII 表格，显示矛盾统计摘要和高风险记录
"""

from typing import List, Dict, Any
from collections import defaultdict

from .models import Contradiction, TimestampRecord, ContradictionType


def _severity_label(severity: int) -> str:
    """将严重度数字转换为标签"""
    labels = {1: "低", 2: "中", 3: "高"}
    return labels.get(severity, str(severity))


def _type_label(c_type: ContradictionType) -> str:
    """获取矛盾类型的中文标签"""
    return c_type.display_name


def _format_time(time_str: str) -> str:
    """格式化时间字符串，截取到分钟"""
    if not time_str:
        return "-"
    # 截取到分钟
    if "T" in time_str:
        return time_str.replace("T", " ")[:16]
    if len(time_str) > 16:
        return time_str[:16]
    return time_str


def generate_cli_report(contradictions: List[Contradiction], records: List[TimestampRecord] = None) -> str:
    """
    生成 CLI 报告的完整输出

    Args:
        contradictions: Contradiction 列表
        records: TimestampRecord 列表（可选）

    Returns:
        格式化的报告字符串
    """
    output_lines = []

    # 标题
    output_lines.append("")
    output_lines.append("=" * 70)
    output_lines.append("  病历时间戳矛盾检测报告")
    output_lines.append("=" * 70)
    output_lines.append("")

    # ========== 1. 统计摘要 ==========
    print_summary_table(contradictions, output_lines)

    # ========== 2. 高风险记录 Top 10 ==========
    print_top_records(contradictions, output_lines)

    # ========== 3. 科室分布 ==========
    if contradictions:
        print_dept_distribution(contradictions, output_lines)

    # ========== 4. 作者分布 ==========
    if contradictions:
        print_author_distribution(contradictions, output_lines)

    output_lines.append("")
    output_lines.append("=" * 70)
    output_lines.append("  报告生成完毕")
    output_lines.append("=" * 70)

    return "\n".join(output_lines)


def print_summary_table(contradictions: List[Contradiction], output_lines: List[str] = None) -> None:
    """
    输出矛盾类型统计摘要表

    Args:
        contradictions: Contradiction 列表
        output_lines: 输出行列表（如果为 None，则打印到 stdout）
    """
    if output_lines is None:
        output_lines = []
        should_print = True
    else:
        should_print = False

    # 统计各类型矛盾数量
    type_stats = defaultdict(lambda: {"count": 0, "high": 0, "medium": 0, "low": 0})

    for c in contradictions:
        type_name = c.contradiction_type.display_name
        type_stats[type_name]["count"] += 1
        if c.severity == 3:
            type_stats[type_name]["high"] += 1
        elif c.severity == 2:
            type_stats[type_name]["medium"] += 1
        else:
            type_stats[type_name]["low"] += 1

    total_count = len(contradictions)
    high_count = sum(1 for c in contradictions if c.severity == 3)
    medium_count = sum(1 for c in contradictions if c.severity == 2)
    low_count = sum(1 for c in contradictions if c.severity == 1)

    # 打印统计概览
    output_lines.append("【矛盾统计概览】")
    output_lines.append("-" * 50)
    output_lines.append(f"  矛盾总数量:  {total_count}")
    output_lines.append(f"    高风险:    {high_count}")
    output_lines.append(f"    中风险:    {medium_count}")
    output_lines.append(f"    低风险:    {low_count}")
    output_lines.append("-" * 50)

    # 打印各类型分布表
    if type_stats:
        # 表头
        header = f"  {'矛盾类型':<12} {'总数':>6} {'高':>4} {'中':>4} {'低':>4}"
        output_lines.append("")
        output_lines.append("【矛盾类型分布】")
        output_lines.append("-" * 50)
        output_lines.append(header)
        output_lines.append("-" * 50)

        # 按总数降序排列
        sorted_types = sorted(type_stats.items(), key=lambda x: x[1]["count"], reverse=True)
        for type_name, stats in sorted_types:
            row = f"  {type_name:<12} {stats['count']:>6} {stats['high']:>4} {stats['medium']:>4} {stats['low']:>4}"
            output_lines.append(row)

        output_lines.append("-" * 50)

    if should_print:
        print("\n".join(output_lines))


def print_top_records(contradictions: List[Contradiction], output_lines: List[str] = None, top_n: int = 10) -> None:
    """
    输出高风险矛盾记录 Top N

    Args:
        contradictions: Contradiction 列表
        output_lines: 输出行列表（如果为 None，则打印到 stdout）
        top_n: 显示的记录数量（默认 10）
    """
    if output_lines is None:
        output_lines = []
        should_print = True
    else:
        should_print = False

    # 按严重度降序排序，取前 N 条
    sorted_contradictions = sorted(contradictions, key=lambda c: c.severity, reverse=True)
    top_records = sorted_contradictions[:top_n]

    output_lines.append("")
    output_lines.append(f"【高风险矛盾记录 Top {top_n}】")
    output_lines.append("-" * 70)

    # 表头
    header = f"  {'严重度':^4} {'文书ID':<16} {'矛盾类型':<10} {'描述'}"
    output_lines.append(header)
    output_lines.append("-" * 70)

    if not top_records:
        output_lines.append("  (无矛盾记录)")
    else:
        for c in top_records:
            severity_tag = f"[{_severity_label(c.severity)}级]"
            type_name = c.contradiction_type.display_name

            # 描述：最多显示 30 个字符
            desc = c.description
            if len(desc) > 35:
                desc = desc[:32] + "..."

            row = f"  {severity_tag:<6} {c.record_id:<16} {type_name:<10} {desc}"
            output_lines.append(row)

    output_lines.append("-" * 70)

    if should_print:
        print("\n".join(output_lines))


def print_dept_distribution(contradictions: List[Contradiction], output_lines: List[str] = None) -> None:
    """
    输出科室矛盾分布

    Args:
        contradictions: Contradiction 列表
        output_lines: 输出行列表
    """
    if output_lines is None:
        output_lines = []
        should_print = True
    else:
        should_print = False

    # 按科室统计
    dept_stats = defaultdict(int)
    for c in contradictions:
        if c.dept:
            dept_stats[c.dept] += 1

    if not dept_stats:
        return

    output_lines.append("")
    output_lines.append("【科室矛盾分布】")
    output_lines.append("-" * 40)

    # 按数量降序排列
    sorted_depts = sorted(dept_stats.items(), key=lambda x: x[1], reverse=True)

    for dept, count in sorted_depts[:10]:  # 最多显示前 10
        bar = "█" * min(count, 20)  # 限制最大长度
        output_lines.append(f"  {dept:<12} {count:>4} {bar}")

    output_lines.append("-" * 40)

    if should_print:
        print("\n".join(output_lines))


def print_author_distribution(contradictions: List[Contradiction], output_lines: List[str] = None) -> None:
    """
    输出作者矛盾分布

    Args:
        contradictions: Contradiction 列表
        output_lines: 输出行列表
    """
    if output_lines is None:
        output_lines = []
        should_print = True
    else:
        should_print = False

    # 按作者统计
    author_stats = defaultdict(lambda: {"total": 0, "high": 0})
    for c in contradictions:
        if c.author:
            author_stats[c.author]["total"] += 1
            if c.severity == 3:
                author_stats[c.author]["high"] += 1

    if not author_stats:
        return

    output_lines.append("")
    output_lines.append("【作者矛盾分布 Top 10】")
    output_lines.append("-" * 50)
    output_lines.append(f"  {'作者':<10} {'高风险':>6} {'总数':>6}")
    output_lines.append("-" * 50)

    # 按总数降序排列
    sorted_authors = sorted(author_stats.items(), key=lambda x: x[1]["total"], reverse=True)

    for author, stats in sorted_authors[:10]:
        output_lines.append(f"  {author:<10} {stats['high']:>6} {stats['total']:>6}")

    output_lines.append("-" * 50)

    if should_print:
        print("\n".join(output_lines))


def get_summary_stats(contradictions: List[Contradiction]) -> Dict[str, Any]:
    """
    获取统计摘要数据（供其他模块调用）

    Args:
        contradictions: Contradiction 列表

    Returns:
        包含统计数据的字典
    """
    if not contradictions:
        return {
            "total": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
            "by_type": {},
            "by_dept": {},
            "by_author": {},
        }

    # 按类型统计
    type_stats = defaultdict(int)
    for c in contradictions:
        type_stats[c.contradiction_type.display_name] += 1

    # 按科室统计
    dept_stats = defaultdict(int)
    for c in contradictions:
        if c.dept:
            dept_stats[c.dept] += 1

    # 按作者统计
    author_stats = defaultdict(int)
    for c in contradictions:
        if c.author:
            author_stats[c.author] += 1

    return {
        "total": len(contradictions),
        "high": sum(1 for c in contradictions if c.severity == 3),
        "medium": sum(1 for c in contradictions if c.severity == 2),
        "low": sum(1 for c in contradictions if c.severity == 1),
        "by_type": dict(type_stats),
        "by_dept": dict(dept_stats),
        "by_author": dict(author_stats),
    }
