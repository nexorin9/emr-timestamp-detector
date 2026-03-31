# -*- coding: utf-8 -*-
"""
时间戳矛盾检测引擎
提供多种矛盾检测函数
"""

from datetime import timedelta
from typing import List, Optional
import pandas as pd
from .models import Contradiction, TimestampRecord


# 列名映射：常见列名变体 -> TimestampRecord 字段名
COLUMN_MAPPING = {
    # doc_id 映射
    "doc_id": "doc_id",
    "文书ID": "doc_id",
    "文档ID": "doc_id",
    "文书编号": "doc_id",
    "文档编号": "doc_id",
    "文书id": "doc_id",
    "文档id": "doc_id",
    "record_id": "doc_id",
    "记录ID": "doc_id",
    "id": "doc_id",
    # patient_id 映射
    "patient_id": "patient_id",
    "患者ID": "patient_id",
    "患者编号": "patient_id",
    "patientid": "patient_id",
    "patient": "patient_id",
    "patient_no": "patient_id",
    "patientid": "patient_id",
    # dept 映射
    "dept": "dept",
    "科室": "dept",
    "科室名称": "dept",
    "department": "dept",
    "dept_name": "dept",
    # author 映射
    "author": "author",
    "作者": "author",
    "书写人": "author",
    "creator": "author",
    "created_by": "author",
    "operator": "author",
    # create_time 映射
    "create_time": "create_time",
    "创建时间": "create_time",
    "文书创建时间": "create_time",
    "病历创建时间": "create_time",
    "创建日期": "create_time",
    "time_created": "create_time",
    "created_at": "create_time",
    "ctime": "create_time",
    # modify_time 映射
    "modify_time": "modify_time",
    "修改时间": "modify_time",
    "文书修改时间": "modify_time",
    "病历修改时间": "modify_time",
    "修改日期": "modify_time",
    "time_modified": "modify_time",
    "modified_at": "modify_time",
    "mtime": "modify_time",
    # sign_time 映射
    "sign_time": "sign_time",
    "审签时间": "sign_time",
    "签发时间": "sign_time",
    "审核时间": "sign_time",
    "time_signed": "sign_time",
    "signed_at": "sign_time",
    "stime": "sign_time",
    # print_time 映射
    "print_time": "print_time",
    "打印时间": "print_time",
    "输出时间": "print_time",
    "time_printed": "print_time",
    "printed_at": "print_time",
    "ptime": "print_time",
    # client_time 映射
    "client_time": "client_time",
    "客户端时间": "client_time",
    "本地时间": "client_time",
    "time_client": "client_time",
    # server_time 映射
    "server_time": "server_time",
    "服务器时间": "server_time",
    "服务端时间": "server_time",
    "time_server": "server_time",
}


def _normalize_column_name(col_name: str) -> Optional[str]:
    """将列名标准化为 TimestampRecord 字段名"""
    col_clean = str(col_name).strip()
    return COLUMN_MAPPING.get(col_clean)


def records_from_dataframe(df: pd.DataFrame) -> List[TimestampRecord]:
    """
    将 DataFrame 转换为 TimestampRecord 列表

    Args:
        df: pandas DataFrame，包含病历时间戳数据

    Returns:
        TimestampRecord 列表
    """
    from .parser import parse_timestamp

    records = []
    time_fields = {"create_time", "modify_time", "sign_time", "print_time", "client_time", "server_time"}

    for _, row in df.iterrows():
        record_data = {}

        for col in df.columns:
            normalized = _normalize_column_name(col)
            if normalized is None:
                continue

            value = row[col]
            if pd.isna(value):
                continue

            if normalized in time_fields:
                # 时间字段需要解析
                if isinstance(value, str):
                    record_data[normalized] = parse_timestamp(value)
                elif hasattr(value, 'tz_localize'):
                    # datetime 对象
                    record_data[normalized] = value
                else:
                    record_data[normalized] = parse_timestamp(str(value))
            else:
                record_data[normalized] = str(value) if not isinstance(value, str) else value

        # 检查是否有必要的字段
        if "doc_id" not in record_data:
            # 尝试用 index 作为 doc_id
            record_data["doc_id"] = str(_.identifier if hasattr(_, 'identifier') else _)

        # 确保必要字段有默认值
        record_data.setdefault("patient_id", "")
        record_data.setdefault("dept", "")
        record_data.setdefault("author", "")

        try:
            record = TimestampRecord(**record_data)
            records.append(record)
        except Exception:
            # 如果某行数据不完整或解析失败，跳过
            continue

    return records


def detect_reverse_flow(records: List[TimestampRecord]) -> List[Contradiction]:
    """
    检测时间倒流：modify_time < create_time

    规则：modify_time < create_time → 严重度 = min(3, abs(time_diff_hours)/24 + 1)

    Args:
        records: TimestampRecord 列表

    Returns:
        Contradiction 列表
    """
    from .models import ContradictionType

    contradictions = []

    for record in records:
        if record.create_time is None or record.modify_time is None:
            continue

        if record.modify_time < record.create_time:
            # 计算时间差
            time_diff = record.create_time - record.modify_time
            time_diff_hours = time_diff.total_seconds() / 3600

            # 计算严重度：abs(time_diff_hours)/24 + 1，上限为3
            severity = min(3, abs(time_diff_hours) / 24 + 1)
            severity = max(1, int(round(severity)))  # 至少为1

            contradiction = Contradiction(
                record_id=record.doc_id,
                contradiction_type=ContradictionType.REVERSE_FLOW,
                severity=severity,
                description=f"修改时间({record.modify_time.strftime('%Y-%m-%d %H:%M:%S')})早于创建时间({record.create_time.strftime('%Y-%m-%d %H:%M:%S')})",
                details={
                    "create_time": record.create_time.isoformat(),
                    "modify_time": record.modify_time.isoformat(),
                    "time_diff_hours": round(time_diff_hours, 2),
                    "time_diff_days": round(abs(time_diff_hours) / 24, 2),
                },
                patient_id=record.patient_id,
                dept=record.dept,
                author=record.author,
            )
            contradictions.append(contradiction)

    return contradictions


def detect_time_loop(records: List[TimestampRecord]) -> List[Contradiction]:
    """
    检测循环时间线：对同一 doc_id 的多次修改记录，
    检测是否存在"新记录的时间戳早于旧记录"的情况（如修改后又倒回到更早时间）

    规则：对同一doc_id的记录，按出现顺序跟踪modify_time，
    检测新记录的modify_time是否早于旧记录的modify_time（即时间倒流）。
    同时检测create_time是否出现同样的循环模式。

    Args:
        records: TimestampRecord 列表

    Returns:
        Contradiction 列表
    """
    from collections import defaultdict
    from .models import ContradictionType

    contradictions = []

    # 按 doc_id 分组
    doc_groups = defaultdict(list)
    for record in records:
        doc_groups[record.doc_id].append(record)

    for doc_id, doc_records in doc_groups.items():
        # 跳过单条记录（无法检测循环）
        if len(doc_records) < 2:
            continue

        # 跟踪modify_time的序列（按记录顺序）
        modify_seq = []
        create_seq = []

        for i, r in enumerate(doc_records):
            if r.modify_time:
                modify_seq.append((i, r.modify_time))
            if r.create_time:
                create_seq.append((i, r.create_time))

        # 检测modify_time循环
        loop_count = 0
        loop_details = []
        max_seen_modify = None

        for seq_idx, (rec_idx, mod_time) in enumerate(modify_seq):
            if max_seen_modify is not None and mod_time < max_seen_modify:
                loop_count += 1
                time_diff = max_seen_modify - mod_time
                loop_details.append({
                    "step": loop_count,
                    "record_index": rec_idx,
                    "event": "modify",
                    "time": mod_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "regression_hours": round(time_diff.total_seconds() / 3600, 2),
                    "regression_days": round(time_diff.total_seconds() / 3600 / 24, 2),
                })
            max_seen_modify = max(max_seen_modify or mod_time, mod_time)

        # 检测create_time循环
        max_seen_create = None
        for seq_idx, (rec_idx, create_time) in enumerate(create_seq):
            if max_seen_create is not None and create_time < max_seen_create:
                loop_count += 1
                time_diff = max_seen_create - create_time
                loop_details.append({
                    "step": loop_count,
                    "record_index": rec_idx,
                    "event": "create",
                    "time": create_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "regression_hours": round(time_diff.total_seconds() / 3600, 2),
                    "regression_days": round(time_diff.total_seconds() / 3600 / 24, 2),
                })
            max_seen_create = max(max_seen_create or create_time, create_time)

        if loop_count > 0:
            # 严重度：循环次数越多越严重，上限为3
            max_regression_days = max(d["regression_days"] for d in loop_details)
            severity = min(3, max(loop_count, int(max_regression_days / 7 + 1)))
            severity = max(1, severity)

            # 生成循环路径描述
            modify_path = " → ".join([
                f"m@{t.strftime('%m%d %H:%M')}" for _, t in modify_seq
            ])
            create_path = " → ".join([
                f"c@{t.strftime('%m%d %H:%M')}" for _, t in create_seq
            ])

            # 获取样本记录的信息（用于归因）
            sample = doc_records[0]

            contradiction = Contradiction(
                record_id=doc_id,
                contradiction_type=ContradictionType.TIME_LOOP,
                severity=severity,
                description=f"文书{doc_id}的时间线存在{loop_count}处循环回退（最大倒流{max_regression_days:.1f}天）",
                details={
                    "loop_count": loop_count,
                    "max_regression_days": max_regression_days,
                    "modify_sequence": modify_path,
                    "create_sequence": create_path,
                    "loop_details": loop_details,
                    "records_involved": len(doc_records),
                },
                patient_id=sample.patient_id,
                dept=sample.dept,
                author=sample.author,
            )
            contradictions.append(contradiction)

    return contradictions


def detect_print_paradox(records: List[TimestampRecord]) -> List[Contradiction]:
    """
    检测打印悖论：print_time < modify_time（打印在修改之前）
    或 print_time < create_time（打印在创建之前）

    规则：
    - print_time < modify_time → 严重度 = min(3, abs(time_diff_hours)/24 + 1)
    - print_time < create_time → 严重度在上述基础上 +1，上限为3

    Args:
        records: TimestampRecord 列表

    Returns:
        Contradiction 列表
    """
    from .models import ContradictionType

    contradictions = []

    for record in records:
        if record.print_time is None:
            continue

        # 检测 print_time < modify_time
        if record.modify_time is not None and record.print_time < record.modify_time:
            time_diff = record.modify_time - record.print_time
            time_diff_hours = time_diff.total_seconds() / 3600

            # 严重度：abs(time_diff_hours)/24 + 1，上限为3
            severity = min(3, abs(time_diff_hours) / 24 + 1)
            severity = max(1, int(round(severity)))

            contradiction = Contradiction(
                record_id=record.doc_id,
                contradiction_type=ContradictionType.PRINT_PARADOX,
                severity=severity,
                description=f"打印时间({record.print_time.strftime('%Y-%m-%d %H:%M:%S')})早于修改时间({record.modify_time.strftime('%Y-%m-%d %H:%M:%S')})",
                details={
                    "print_time": record.print_time.isoformat(),
                    "modify_time": record.modify_time.isoformat(),
                    "time_diff_hours": round(time_diff_hours, 2),
                    "time_diff_days": round(abs(time_diff_hours) / 24, 2),
                    "paradox_type": "print_before_modify",
                },
                patient_id=record.patient_id,
                dept=record.dept,
                author=record.author,
            )
            contradictions.append(contradiction)

        # 检测 print_time < create_time
        if record.create_time is not None and record.print_time < record.create_time:
            time_diff = record.create_time - record.print_time
            time_diff_hours = time_diff.total_seconds() / 3600

            # 严重度：比 print_before_modify 更严重，上限为3
            severity = min(3, abs(time_diff_hours) / 24 + 2)
            severity = max(1, int(round(severity)))

            contradiction = Contradiction(
                record_id=record.doc_id,
                contradiction_type=ContradictionType.PRINT_PARADOX,
                severity=severity,
                description=f"打印时间({record.print_time.strftime('%Y-%m-%d %H:%M:%S')})早于创建时间({record.create_time.strftime('%Y-%m-%d %H:%M:%S')})",
                details={
                    "print_time": record.print_time.isoformat(),
                    "create_time": record.create_time.isoformat(),
                    "time_diff_hours": round(time_diff_hours, 2),
                    "time_diff_days": round(abs(time_diff_hours) / 24, 2),
                    "paradox_type": "print_before_create",
                },
                patient_id=record.patient_id,
                dept=record.dept,
                author=record.author,
            )
            contradictions.append(contradiction)

    return contradictions


def detect_off_hours(records: List[TimestampRecord]) -> List[Contradiction]:
    """
    检测非工作时间：时间戳落在夜间（00:00-06:00）或午间异常时段

    规则：
    - create_time/modify_time 在 00:00-06:00 标记为夜间操作
    - 统计每个作者的夜间操作比例，超过40%标记为异常

    Args:
        records: TimestampRecord 列表

    Returns:
        Contradiction 列表
    """
    from collections import defaultdict
    from .models import ContradictionType

    contradictions = []

    # 夜间时段定义：00:00-06:00
    NIGHT_START = 0   # 0时
    NIGHT_END = 6     # 6时

    # 按作者统计夜间操作
    author_stats = defaultdict(lambda: {"total": 0, "off_hours": 0})

    for record in records:
        # 检查 create_time 是否在夜间
        if record.create_time is not None:
            hour = record.create_time.hour
            author_stats[record.author]["total"] += 1
            if NIGHT_START <= hour < NIGHT_END:
                author_stats[record.author]["off_hours"] += 1
                # 生成个体矛盾记录
                severity = 1  # 非工作时间本身严重度较低

                contradiction = Contradiction(
                    record_id=record.doc_id,
                    contradiction_type=ContradictionType.OFF_HOURS,
                    severity=severity,
                    description=f"创建时间({record.create_time.strftime('%Y-%m-%d %H:%M:%S')})落在夜间时段(00:00-06:00)",
                    details={
                        "time": record.create_time.isoformat(),
                        "hour": hour,
                        "time_type": "create_time",
                        "is_nighttime": True,
                    },
                    patient_id=record.patient_id,
                    dept=record.dept,
                    author=record.author,
                )
                contradictions.append(contradiction)

        # 检查 modify_time 是否在夜间
        if record.modify_time is not None:
            hour = record.modify_time.hour
            author_stats[record.author]["total"] += 1
            if NIGHT_START <= hour < NIGHT_END:
                author_stats[record.author]["off_hours"] += 1
                # 生成个体矛盾记录
                severity = 1  # 非工作时间本身严重度较低

                contradiction = Contradiction(
                    record_id=record.doc_id,
                    contradiction_type=ContradictionType.OFF_HOURS,
                    severity=severity,
                    description=f"修改时间({record.modify_time.strftime('%Y-%m-%d %H:%M:%S')})落在夜间时段(00:00-06:00)",
                    details={
                        "time": record.modify_time.isoformat(),
                        "hour": hour,
                        "time_type": "modify_time",
                        "is_nighttime": True,
                    },
                    patient_id=record.patient_id,
                    dept=record.dept,
                    author=record.author,
                )
                contradictions.append(contradiction)

    # 检查作者夜间操作比例，超过40%视为异常
    OFF_HOURS_RATIO_THRESHOLD = 0.4

    for author, stats in author_stats.items():
        if stats["total"] > 0:
            off_hours_ratio = stats["off_hours"] / stats["total"]
            if off_hours_ratio > OFF_HOURS_RATIO_THRESHOLD:
                # 严重度基于比例：40%-60%为1，60%-80%为2，80%+为3
                if off_hours_ratio >= 0.8:
                    severity = 3
                elif off_hours_ratio >= 0.6:
                    severity = 2
                else:
                    severity = 1

                # 为该作者的夜间比例异常添加一条汇总矛盾
                # 找到该作者的第一条记录作为代表
                sample_record = None
                for r in records:
                    if r.author == author:
                        sample_record = r
                        break

                if sample_record:
                    contradiction = Contradiction(
                        record_id=f"AUTHOR_SUMMARY_{author}",
                        contradiction_type=ContradictionType.OFF_HOURS,
                        severity=severity,
                        description=f"作者{author}的夜间操作比例为{off_hours_ratio:.1%}（{stats['off_hours']}/{stats['total']}条记录），超过{OFF_HOURS_RATIO_THRESHOLD:.0%}阈值",
                        details={
                            "author": author,
                            "off_hours_count": stats["off_hours"],
                            "total_count": stats["total"],
                            "off_hours_ratio": round(off_hours_ratio, 4),
                            "threshold": OFF_HOURS_RATIO_THRESHOLD,
                            "is_author_summary": True,
                        },
                        patient_id=sample_record.patient_id,
                        dept=sample_record.dept,
                        author=author,
                    )
                    contradictions.append(contradiction)

    return contradictions


def detect_efficiency_anomaly(records: List[TimestampRecord]) -> List[Contradiction]:
    """
    检测效率异常：同一作者在极短时间内操作多份病历，
    或单份病历修改间隔异常

    规则：
    - 同一作者10分钟内创建>20份病历 → 严重度 = min(3, count/10)
    - 单份病历1分钟内修改>10次 → 严重度 = min(3, count/5)

    Args:
        records: TimestampRecord 列表

    Returns:
        Contradiction 列表
    """
    from collections import defaultdict
    from .models import ContradictionType

    contradictions = []

    # 效率异常阈值
    AUTHOR_CREATE_COUNT_THRESHOLD = 20  # 10分钟内创建超过此数量
    AUTHOR_CREATE_TIME_WINDOW_MINUTES = 10  # 时间窗口（分钟）
    RECORD_MODIFY_COUNT_THRESHOLD = 10  # 1分钟内修改超过此次数
    RECORD_MODIFY_TIME_WINDOW_MINUTES = 1  # 时间窗口（分钟）

    # ========== 检测1：同一作者在极短时间内创建多份病历 ==========
    # 按作者分组
    author_records = defaultdict(list)
    for record in records:
        if record.author and record.create_time:
            author_records[record.author].append(record)

    for author, author_recs in author_records.items():
        # 按时间排序
        author_recs_sorted = sorted(author_recs, key=lambda r: r.create_time)

        # 滑动窗口检测
        i = 0
        while i < len(author_recs_sorted):
            window_start = author_recs_sorted[i].create_time
            window_end = window_start + timedelta(minutes=AUTHOR_CREATE_TIME_WINDOW_MINUTES)

            # 统计窗口内的创建数量
            window_records = [
                r for r in author_recs_sorted[i:]
                if r.create_time and window_start <= r.create_time <= window_end
            ]

            count = len(window_records)
            if count > AUTHOR_CREATE_COUNT_THRESHOLD:
                # 计算严重度：count/10，上限为3
                severity = min(3, max(1, int(count / 10)))

                # 获取窗口内第一条和最后一条记录作为代表
                first_rec = window_records[0]
                last_rec = window_records[-1]

                contradiction = Contradiction(
                    record_id=f"AUTHOR_CREATE_{author}_{window_start.strftime('%Y%m%d%H%M')}",
                    contradiction_type=ContradictionType.EFFICIENCY_ANOMALY,
                    severity=severity,
                    description=f"作者{author}在{window_start.strftime('%Y-%m-%d %H:%M')}开始的{AUTHOR_CREATE_TIME_WINDOW_MINUTES}分钟内创建了{count}份病历，超过阈值{AUTHOR_CREATE_COUNT_THRESHOLD}份",
                    details={
                        "anomaly_type": "author_rapid_creation",
                        "author": author,
                        "window_start": window_start.isoformat(),
                        "window_end": window_end.isoformat(),
                        "record_count": count,
                        "threshold": AUTHOR_CREATE_COUNT_THRESHOLD,
                        "time_window_minutes": AUTHOR_CREATE_TIME_WINDOW_MINUTES,
                        "records_involved": [r.doc_id for r in window_records[:10]],  # 只取前10个
                        "record_count_involved": count,
                    },
                    patient_id=first_rec.patient_id,
                    dept=first_rec.dept,
                    author=author,
                )
                contradictions.append(contradiction)

            # 移动窗口起始位置
            i += 1

    # ========== 检测2：单份病历修改间隔异常（频繁修改） ==========
    # 按 doc_id 分组
    doc_records = defaultdict(list)
    for record in records:
        if record.doc_id and record.modify_time:
            doc_records[record.doc_id].append(record)

    for doc_id, doc_recs in doc_records.items():
        # 按时间排序
        doc_recs_sorted = sorted(doc_recs, key=lambda r: r.modify_time)

        # 跳过单条记录（无法检测频繁修改）
        if len(doc_recs_sorted) < 2:
            continue

        # 检测1分钟内的修改次数
        i = 0
        while i < len(doc_recs_sorted):
            window_start = doc_recs_sorted[i].modify_time
            window_end = window_start + timedelta(minutes=RECORD_MODIFY_TIME_WINDOW_MINUTES)

            # 统计窗口内的修改次数
            window_modifies = [
                r for r in doc_recs_sorted[i:]
                if r.modify_time and window_start <= r.modify_time <= window_end
            ]

            count = len(window_modifies)
            if count > RECORD_MODIFY_COUNT_THRESHOLD:
                # 计算严重度：count/5，上限为3
                severity = min(3, max(1, int(count / 5)))

                first_rec = window_modifies[0]

                contradiction = Contradiction(
                    record_id=doc_id,
                    contradiction_type=ContradictionType.EFFICIENCY_ANOMALY,
                    severity=severity,
                    description=f"文书{doc_id}在{window_start.strftime('%Y-%m-%d %H:%M')}开始的{RECORD_MODIFY_TIME_WINDOW_MINUTES}分钟内被修改了{count}次，超过阈值{RECORD_MODIFY_COUNT_THRESHOLD}次",
                    details={
                        "anomaly_type": "record_rapid_modification",
                        "doc_id": doc_id,
                        "window_start": window_start.isoformat(),
                        "window_end": window_end.isoformat(),
                        "modify_count": count,
                        "threshold": RECORD_MODIFY_COUNT_THRESHOLD,
                        "time_window_minutes": RECORD_MODIFY_TIME_WINDOW_MINUTES,
                        "patient_id": first_rec.patient_id,
                        "dept": first_rec.dept,
                        "author": first_rec.author,
                    },
                    patient_id=first_rec.patient_id,
                    dept=first_rec.dept,
                    author=first_rec.author,
                )
                contradictions.append(contradiction)

            # 移动窗口起始位置
            i += 1

    return contradictions


def scan_all(records, min_severity: int = 1) -> List[Contradiction]:
    """
    聚合扫描函数：对所有记录运行5种检测器，聚合结果并按严重度降序排序

    Args:
        records: TimestampRecord 列表或 pandas DataFrame
        min_severity: 最低严重度阈值，只返回 >= min_severity 的矛盾

    Returns:
        按严重度降序排序的 Contradiction 列表
    """
    # 如果是 DataFrame，先转换为 TimestampRecord 列表
    if isinstance(records, pd.DataFrame):
        records = records_from_dataframe(records)

    all_contradictions = []

    # 运行所有检测器
    all_contradictions.extend(detect_reverse_flow(records))
    all_contradictions.extend(detect_time_loop(records))
    all_contradictions.extend(detect_print_paradox(records))
    all_contradictions.extend(detect_off_hours(records))
    all_contradictions.extend(detect_efficiency_anomaly(records))

    # 过滤低于最低严重度的矛盾
    filtered = [c for c in all_contradictions if c.severity >= min_severity]

    # 按严重度降序排序
    sorted_contradictions = sorted(filtered, key=lambda c: c.severity, reverse=True)

    return sorted_contradictions