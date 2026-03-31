#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
病历时间戳矛盾检测工具 - CLI 入口
自动提取病历文书元数据，检测时间序倒流、循环、重叠、工作时间异常等矛盾
"""

import argparse
import sys
import os
from datetime import datetime

# 导入项目模块
from .loader import load_data, get_data_info
from .detector import scan_all, records_from_dataframe
from .reporter import generate_cli_report
from .html_reporter import generate_html_report


def print_banner():
    """打印工具横幅"""
    banner = """
╔═══════════════════════════════════════════════════════════╗
║        病历时间戳矛盾检测工具 v1.0                        ║
║        EMR Timestamp Contradiction Detector               ║
╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        prog='emr-timestamp-detector',
        description='病历时间戳矛盾检测工具：自动提取病历文书元数据，检测时间序倒流、循环、重叠、工作时间异常等矛盾',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python -m src.main --input data/sample_data.csv --output reports/
  python -m src.main --input data/sample.xlsx --format excel --min-severity 2
  python -m src.main --input data/sample.json --format json --report-format html
        """
    )

    parser.add_argument(
        '--input', '-i',
        required=True,
        help='输入数据文件路径（支持 CSV/Excel/JSON 格式）'
    )

    parser.add_argument(
        '--output', '-o',
        default='reports/',
        help='输出报告目录路径（默认: reports/）'
    )

    parser.add_argument(
        '--format', '-f',
        choices=['csv', 'excel', 'json'],
        default=None,
        help='输入数据格式（默认: 自动检测）。支持 csv, excel, json'
    )

    parser.add_argument(
        '--min-severity', '-s',
        type=int,
        default=1,
        choices=[1, 2, 3],
        help='最小矛盾严重度阈值（1=低, 2=中, 3=高，默认: 1）'
    )

    parser.add_argument(
        '--report-format', '-r',
        choices=['cli', 'html', 'both'],
        default='cli',
        help='报告输出格式（默认: cli）。cli=命令行输出, html=HTML报告, both=两者都输出'
    )

    parser.add_argument(
        '--version', '-v',
        action='version',
        version='%(prog)s 1.0'
    )

    return parser.parse_args()


def validate_args(args):
    """验证命令行参数的合法性"""
    # 检查输入文件是否存在
    if not os.path.exists(args.input):
        print(f"错误: 输入文件不存在: {args.input}", file=sys.stderr)
        return False

    # 检查输入文件是否为空
    if os.path.getsize(args.input) == 0:
        print(f"错误: 输入文件为空: {args.input}", file=sys.stderr)
        return False

    # 检查输出目录是否存在，不存在则创建
    if not os.path.exists(args.output):
        try:
            os.makedirs(args.output, exist_ok=True)
            print(f"信息: 已创建输出目录: {args.output}")
        except Exception as e:
            print(f"错误: 无法创建输出目录 {args.output}: {e}", file=sys.stderr)
            return False

    return True


def main():
    """主入口函数"""
    print_banner()

    args = parse_args()

    # 验证参数
    if not validate_args(args):
        sys.exit(1)

    # 打印配置信息
    print(f"输入文件: {args.input}")
    print(f"输出目录: {args.output}")
    if args.format:
        print(f"数据格式: {args.format} (指定)")
    else:
        print(f"数据格式: 自动检测")
    print(f"最小严重度: {args.min_severity}")
    print(f"报告格式: {args.report_format}")
    print()

    # ========== Step 1: 加载数据 ==========
    print("[" + datetime.now().strftime("%H:%M:%S") + "] 正在加载数据...")
    try:
        df = load_data(args.input, file_format=args.format)
        data_info = get_data_info(df)
        print(f"[OK] 数据加载完成: 共 {data_info['total_records']} 条记录, {data_info['total_columns']} 个字段")
        if data_info['datetime_columns']:
            print(f"[OK] 识别到 {len(data_info['datetime_columns'])} 个时间列: {', '.join(data_info['datetime_columns'][:5])}{'...' if len(data_info['datetime_columns']) > 5 else ''}")
    except Exception as e:
        print(f"[ERROR] 数据加载失败: {e}", file=sys.stderr)
        sys.exit(1)

    # ========== Step 2: 转换为记录列表 ==========
    print("[" + datetime.now().strftime("%H:%M:%S") + "] 正在解析时间戳...")
    try:
        records = records_from_dataframe(df)
        print(f"[OK] 时间戳解析完成: 共 {len(records)} 条有效记录")
    except Exception as e:
        print(f"[ERROR] 时间戳解析失败: {e}", file=sys.stderr)
        sys.exit(1)

    # ========== Step 3: 扫描矛盾 ==========
    print("[" + datetime.now().strftime("%H:%M:%S") + "] 正在检测矛盾...")
    try:
        contradictions = scan_all(records, min_severity=args.min_severity)
        print(f"[OK] 矛盾检测完成: 发现 {len(contradictions)} 条矛盾 (严重度 >= {args.min_severity})")
    except Exception as e:
        print(f"[ERROR] 矛盾检测失败: {e}", file=sys.stderr)
        sys.exit(1)

    # ========== Step 4: 生成报告 ==========
    if args.report_format in ('cli', 'both'):
        print()
        print("=" * 70)
        cli_report = generate_cli_report(contradictions, records)
        print(cli_report)

    if args.report_format in ('html', 'both'):
        print()
        print("[" + datetime.now().strftime("%H:%M:%S") + "] 正在生成 HTML 报告...")
        try:
            # 生成 HTML 报告路径
            input_basename = os.path.splitext(os.path.basename(args.input))[0]
            html_filename = f"report_{input_basename}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            html_output_path = os.path.join(args.output, html_filename)

            generate_html_report(contradictions, records, html_output_path)
            print(f"[OK] HTML 报告已生成: {html_output_path}")
        except Exception as e:
            print(f"[ERROR] HTML 报告生成失败: {e}", file=sys.stderr)
            # HTML 生成失败不影响整体流程，继续执行

    print()
    print("[" + datetime.now().strftime("%H:%M:%S") + "] 处理完成！")
    return 0


if __name__ == '__main__':
    sys.exit(main())
