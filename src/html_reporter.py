# -*- coding: utf-8 -*-
"""
HTML 可视化报告生成器
使用 Jinja2 模板生成包含仪表盘、时间线、表格的 HTML 报告
"""

import os
from typing import List, Dict, Any
from collections import defaultdict
from datetime import datetime

from .models import Contradiction, TimestampRecord, ContradictionType


def generate_html_report(
    contradictions: List[Contradiction],
    records: List[TimestampRecord],
    output_path: str
) -> None:
    """
    生成 HTML 可视化报告

    Args:
        contradictions: Contradiction 列表
        records: TimestampRecord 列表
        output_path: 输出 HTML 文件路径
    """
    try:
        from jinja2 import Environment, FileSystemLoader, select_autoescape
    except ImportError:
        print("[ERROR] 需要安装 jinja2: pip install jinja2")
        raise

    # 获取模板目录（相对于当前文件）
    current_dir = os.path.dirname(os.path.abspath(__file__))
    template_dir = os.path.join(os.path.dirname(current_dir), 'templates')

    # 如果模板目录不存在，使用内联模板
    if not os.path.exists(template_dir):
        template_dir = None

    if template_dir and os.path.exists(template_dir):
        env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(['html', 'xml'])
        )
        template = env.get_template('report.html')
    else:
        template = None

    # 准备报告数据
    report_data = prepare_report_data(contradictions, records)

    if template:
        html_content = template.render(**report_data)
    else:
        html_content = generate_inline_html(report_data)

    # 确保输出目录存在
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # 写入文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"[INFO] HTML 报告已生成: {output_path}")


def prepare_report_data(contradictions: List[Contradiction], records: List[TimestampRecord]) -> Dict[str, Any]:
    """
    准备报告所需的所有数据

    Args:
        contradictions: Contradiction 列表
        records: TimestampRecord 列表

    Returns:
        包含报告所需所有数据的字典
    """
    # 基本统计
    total = len(contradictions)
    high_count = sum(1 for c in contradictions if c.severity == 3)
    medium_count = sum(1 for c in contradictions if c.severity == 2)
    low_count = sum(1 for c in contradictions if c.severity == 1)

    # 按类型统计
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

    type_chart_data = []
    for type_name, stats in type_stats.items():
        type_chart_data.append({
            "name": type_name,
            "count": stats["count"],
            "high": stats["high"],
            "medium": stats["medium"],
            "low": stats["low"],
        })
    type_chart_data.sort(key=lambda x: x["count"], reverse=True)

    # 按科室统计
    dept_stats = defaultdict(int)
    for c in contradictions:
        if c.dept:
            dept_stats[c.dept] += 1

    dept_chart_data = [
        {"name": dept, "count": count}
        for dept, count in sorted(dept_stats.items(), key=lambda x: x[1], reverse=True)
    ]

    # 按作者统计
    author_stats = defaultdict(lambda: {"total": 0, "high": 0})
    for c in contradictions:
        if c.author:
            author_stats[c.author]["total"] += 1
            if c.severity == 3:
                author_stats[c.author]["high"] += 1

    author_chart_data = [
        {"name": author, "total": stats["total"], "high": stats["high"]}
        for author, stats in sorted(author_stats.items(), key=lambda x: x[1]["total"], reverse=True)
    ]

    # 高风险记录 Top 20
    top_records = sorted(contradictions, key=lambda c: c.severity, reverse=True)[:20]
    top_records_data = []
    for c in top_records:
        top_records_data.append({
            "record_id": c.record_id,
            "severity": c.severity,
            "severity_label": {1: "低", 2: "中", 3: "高"}.get(c.severity, str(c.severity)),
            "type": c.contradiction_type.display_name,
            "type_value": c.contradiction_type.value,
            "description": c.description,
            "dept": c.dept or "-",
            "author": c.author or "-",
            "details": c.details,
        })

    # 时间线数据（按日期分布）
    timeline_data = prepare_timeline_data(contradictions)

    # 所有记录数据（用于时间线可视化）
    all_records_data = []
    for r in (records or []):
        all_records_data.append({
            "doc_id": r.doc_id,
            "patient_id": r.patient_id or "-",
            "dept": r.dept or "-",
            "author": r.author or "-",
            "create_time": r.create_time.isoformat() if r.create_time else None,
            "modify_time": r.modify_time.isoformat() if r.modify_time else None,
            "sign_time": r.sign_time.isoformat() if r.sign_time else None,
            "print_time": r.print_time.isoformat() if r.print_time else None,
        })

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total": total,
        "high_count": high_count,
        "medium_count": medium_count,
        "low_count": low_count,
        "type_chart_data": type_chart_data,
        "dept_chart_data": dept_chart_data[:10],  # 最多10个科室
        "author_chart_data": author_chart_data[:10],  # 最多10个作者
        "top_records": top_records_data,
        "timeline_data": timeline_data,
        "all_records": all_records_data,
        "record_count": len(records) if records else 0,
        "severity_colors": {
            1: "#4CAF50",  # 绿色 - 低
            2: "#FF9800",  # 橙色 - 中
            3: "#F44336",  # 红色 - 高
        },
        "type_colors": {
            "reverse_flow": "#E91E63",      # 粉红 - 时间倒流
            "time_loop": "#9C27B0",         # 紫色 - 循环时间线
            "print_paradox": "#FF5722",    # 深橙 - 打印悖论
            "off_hours": "#795548",         # 棕色 - 非工作时间
            "efficiency_anomaly": "#607D8B", # 蓝灰 - 效率异常
        },
    }


def prepare_timeline_data(contradictions: List[Contradiction]) -> List[Dict[str, Any]]:
    """
    准备时间线数据（按日期统计矛盾数量）

    Args:
        contradictions: Contradiction 列表

    Returns:
        按日期统计的数据列表
    """
    # 按日期分组
    date_stats = defaultdict(lambda: {"total": 0, "high": 0, "medium": 0, "low": 0})

    for c in contradictions:
        # 从 details 中提取日期
        date_key = None
        details = c.details or {}

        if "create_time" in details:
            try:
                dt = datetime.fromisoformat(details["create_time"].replace("Z", "+00:00"))
                date_key = dt.strftime("%Y-%m-%d")
            except:
                pass
        elif "time" in details:
            try:
                dt = datetime.fromisoformat(details["time"].replace("Z", "+00:00"))
                date_key = dt.strftime("%Y-%m-%d")
            except:
                pass

        if date_key:
            date_stats[date_key]["total"] += 1
            if c.severity == 3:
                date_stats[date_key]["high"] += 1
            elif c.severity == 2:
                date_stats[date_key]["medium"] += 1
            else:
                date_stats[date_key]["low"] += 1

    # 转换为列表并排序
    timeline = []
    for date_str in sorted(date_stats.keys()):
        stats = date_stats[date_str]
        timeline.append({
            "date": date_str,
            "total": stats["total"],
            "high": stats["high"],
            "medium": stats["medium"],
            "low": stats["low"],
        })

    return timeline


def generate_inline_html(data: Dict[str, Any]) -> str:
    """
    生成内联 HTML 报告（当模板文件不存在时使用）

    Args:
        data: 报告数据字典

    Returns:
        HTML 字符串
    """
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>病历时间戳矛盾检测报告</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Microsoft YaHei", sans-serif; background: #f5f7fa; color: #333; line-height: 1.6; }}
        .container {{ max-width: 1400px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 12px; margin-bottom: 24px; box-shadow: 0 4px 20px rgba(102, 126, 234, 0.3); }}
        .header h1 {{ font-size: 28px; margin-bottom: 8px; }}
        .header .subtitle {{ opacity: 0.9; font-size: 14px; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }}
        .stat-card {{ background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); text-align: center; }}
        .stat-card .number {{ font-size: 36px; font-weight: bold; }}
        .stat-card .label {{ color: #666; font-size: 14px; margin-top: 4px; }}
        .stat-card.total {{ border-left: 4px solid #667eea; }}
        .stat-card.total .number {{ color: #667eea; }}
        .stat-card.high {{ border-left: 4px solid #F44336; }}
        .stat-card.high .number {{ color: #F44336; }}
        .stat-card.medium {{ border-left: 4px solid #FF9800; }}
        .stat-card.medium .number {{ color: #FF9800; }}
        .stat-card.low {{ border-left: 4px solid #4CAF50; }}
        .stat-card.low .number {{ color: #4CAF50; }}
        .dashboard {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 24px; }}
        .card {{ background: white; border-radius: 10px; padding: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); }}
        .card h2 {{ font-size: 16px; color: #333; margin-bottom: 16px; padding-bottom: 10px; border-bottom: 2px solid #f0f0f0; }}
        .chart-container {{ position: relative; height: 250px; }}
        .pie-chart {{ display: flex; align-items: center; justify-content: center; height: 200px; }}
        .pie-legend {{ display: flex; flex-wrap: wrap; gap: 12px; margin-top: 16px; justify-content: center; }}
        .legend-item {{ display: flex; align-items: center; gap: 6px; font-size: 13px; }}
        .legend-color {{ width: 12px; height: 12px; border-radius: 2px; }}
        .bar-chart {{ display: flex; flex-direction: column; gap: 8px; }}
        .bar-item {{ display: flex; align-items: center; gap: 10px; }}
        .bar-label {{ width: 80px; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
        .bar-track {{ flex: 1; height: 20px; background: #f0f0f0; border-radius: 4px; overflow: hidden; }}
        .bar-fill {{ height: 100%; border-radius: 4px; transition: width 0.3s; }}
        .bar-value {{ width: 40px; text-align: right; font-size: 13px; color: #666; }}
        .section {{ background: white; border-radius: 10px; padding: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.08); margin-bottom: 24px; }}
        .section h2 {{ font-size: 16px; color: #333; margin-bottom: 16px; padding-bottom: 10px; border-bottom: 2px solid #f0f0f0; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px 8px; text-align: left; border-bottom: 1px solid #f0f0f0; font-size: 13px; }}
        th {{ background: #f8f9fa; font-weight: 600; color: #555; }}
        tr:hover {{ background: #f8f9fa; }}
        .severity-badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; color: white; }}
        .severity-1 {{ background: #4CAF50; }}
        .severity-2 {{ background: #FF9800; }}
        .severity-3 {{ background: #F44336; }}
        .type-badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; color: white; }}
        .type-reverse_flow {{ background: #E91E63; }}
        .type-time_loop {{ background: #9C27B0; }}
        .type-print_paradox {{ background: #FF5722; }}
        .type-off_hours {{ background: #795548; }}
        .type-efficiency_anomaly {{ background: #607D8B; }}
        .timeline-chart {{ display: flex; align-items: flex-end; gap: 4px; height: 150px; padding: 10px 0; }}
        .timeline-bar {{ flex: 1; min-width: 20px; max-width: 60px; background: #667eea; border-radius: 4px 4px 0 0; position: relative; cursor: pointer; transition: background 0.2s; }}
        .timeline-bar:hover {{ background: #764ba2; }}
        .timeline-bar .tooltip {{ display: none; position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); background: #333; color: white; padding: 4px 8px; border-radius: 4px; font-size: 11px; white-space: nowrap; z-index: 10; }}
        .timeline-bar:hover .tooltip {{ display: block; }}
        .timeline-labels {{ display: flex; gap: 4px; margin-top: 8px; }}
        .timeline-label {{ flex: 1; min-width: 20px; text-align: center; font-size: 10px; color: #999; overflow: hidden; text-overflow: ellipsis; }}
        .empty-state {{ text-align: center; padding: 40px; color: #999; }}
        .footer {{ text-align: center; padding: 20px; color: #999; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>病历时间戳矛盾检测报告</h1>
            <div class="subtitle">生成时间: {data['generated_at']} | 共扫描 {data['record_count']} 条病历记录</div>
        </div>

        <div class="stats-grid">
            <div class="stat-card total">
                <div class="number">{data['total']}</div>
                <div class="label">矛盾总数</div>
            </div>
            <div class="stat-card high">
                <div class="number">{data['high_count']}</div>
                <div class="label">高风险</div>
            </div>
            <div class="stat-card medium">
                <div class="number">{data['medium_count']}</div>
                <div class="label">中风险</div>
            </div>
            <div class="stat-card low">
                <div class="number">{data['low_count']}</div>
                <div class="label">低风险</div>
            </div>
        </div>

        <div class="dashboard">
            <div class="card">
                <h2>矛盾类型分布</h2>
                <div class="pie-chart">
                    <canvas id="typePieChart" width="200" height="200"></canvas>
                </div>
                <div class="pie-legend" id="typeLegend"></div>
            </div>
            <div class="card">
                <h2>科室矛盾分布 Top 10</h2>
                <div class="bar-chart" id="deptChart"></div>
            </div>
        </div>

        <div class="section">
            <h2>矛盾时间线</h2>
            <div class="timeline-chart" id="timelineChart"></div>
            <div class="timeline-labels" id="timelineLabels"></div>
        </div>

        <div class="section">
            <h2>高风险矛盾记录 Top 20</h2>
            <table>
                <thead>
                    <tr>
                        <th>严重度</th>
                        <th>文书ID</th>
                        <th>矛盾类型</th>
                        <th>描述</th>
                        <th>科室</th>
                        <th>作者</th>
                    </tr>
                </thead>
                <tbody>
"""
    if data['top_records']:
        for rec in data['top_records']:
            html += f"""                    <tr>
                        <td><span class="severity-badge severity-{rec['severity']}">{rec['severity_label']}级</span></td>
                        <td>{rec['record_id']}</td>
                        <td><span class="type-badge type-{rec['type_value']}">{rec['type']}</span></td>
                        <td>{rec['description'][:60]}{'...' if len(rec['description']) > 60 else ''}</td>
                        <td>{rec['dept']}</td>
                        <td>{rec['author']}</td>
                    </tr>
"""
    else:
        html += """                    <tr><td colspan="6"><div class="empty-state">未检测到矛盾记录</div></td></tr>
"""

    html += """                </tbody>
            </table>
        </div>

        <div class="footer">
            病历时间戳矛盾检测工具 v1.0 | 报告自动生成
        </div>
    </div>

    <script>
        // 类型分布饼图
        const typeData = """ + str(data['type_chart_data']) + """;
        const typeColors = """ + str(data['type_colors']) + """;
        const typeLegend = document.getElementById('typeLegend');

        typeData.forEach(item => {
            const color = typeColors[item.name === '时间倒流' ? 'reverse_flow' :
                         item.name === '循环时间线' ? 'time_loop' :
                         item.name === '打印悖论' ? 'print_paradox' :
                         item.name === '非工作时间' ? 'off_hours' :
                         item.name === '效率异常' ? 'efficiency_anomaly' : ''] || '#999';
            const legendItem = document.createElement('div');
            legendItem.className = 'legend-item';
            legendItem.innerHTML = `<div class="legend-color" style="background:${color}"></div><span>${item.name} (${item.count})</span>`;
            typeLegend.appendChild(legendItem);
        });

        // 绘制简化的饼图（使用文字百分比）
        const canvas = document.getElementById('typePieChart');
        const ctx = canvas.getContext('2d');
        const total = typeData.reduce((sum, item) => sum + item.count, 0) || 1;
        let startAngle = 0;
        typeData.forEach(item => {
            const sliceAngle = (item.count / total) * 2 * Math.PI;
            const color = typeColors[item.name === '时间倒流' ? 'reverse_flow' :
                         item.name === '循环时间线' ? 'time_loop' :
                         item.name === '打印悖论' ? 'print_paradox' :
                         item.name === '非工作时间' ? 'off_hours' :
                         item.name === '效率异常' ? 'efficiency_anomaly' : ''] || '#999';
            ctx.fillStyle = color;
            ctx.beginPath();
            ctx.moveTo(100, 100);
            ctx.arc(100, 100, 80, startAngle, startAngle + sliceAngle);
            ctx.closePath();
            ctx.fill();
            startAngle += sliceAngle;
        });
        ctx.fillStyle = '#fff';
        ctx.beginPath();
        ctx.arc(100, 100, 40, 0, 2 * Math.PI);
        ctx.fill();
        ctx.fillStyle = '#333';
        ctx.font = '14px sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(total, 100, 100);

        // 科室分布柱状图
        const deptData = """ + str(data['dept_chart_data']) + """;
        const maxDept = Math.max(...deptData.map(d => d.count), 1);
        const deptChart = document.getElementById('deptChart');
        deptData.forEach(item => {
            const pct = (item.count / maxDept) * 100;
            const bar = document.createElement('div');
            bar.className = 'bar-item';
            bar.innerHTML = `<div class="bar-label" title="${item.name}">${item.name}</div>
                            <div class="bar-track"><div class="bar-fill" style="width:{pct}%;background:#667eea"></div></div>
                            <div class="bar-value">${item.count}</div>`;
            deptChart.appendChild(bar);
        });

        // 时间线柱状图
        const timelineData = """ + str(data['timeline_data']) + """;
        const timelineChart = document.getElementById('timelineChart');
        const timelineLabels = document.getElementById('timelineLabels');
        const maxTimeline = Math.max(...timelineData.map(d => d.total), 1);
        timelineData.forEach(item => {
            const pct = (item.total / maxTimeline) * 100;
            const bar = document.createElement('div');
            bar.className = 'timeline-bar';
            bar.style.height = pct + '%';
            bar.innerHTML = `<div class="tooltip">${item.date}<br>总计: ${item.total}</div>`;
            timelineChart.appendChild(bar);
            const label = document.createElement('div');
            label.className = 'timeline-label';
            label.textContent = item.date.substring(5);
            timelineLabels.appendChild(label);
        });
    </script>
</body>
</html>"""
    return html