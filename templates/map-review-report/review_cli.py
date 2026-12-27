#!/usr/bin/env python3
"""《审查框架》（FW-REVIEW-STANDARD）一键命令行入口（零依赖，兼容 Python 3.9～3.13）。

常用一键命令：
  # 1. 一键初始化 R1/R2/R3/R4 报告数据草稿（自动复制官方预设）
  python3 templates/map-review-report/review_cli.py init r4 --out my-review.json

  # 2. 一键渲染并通过 FW-MAP-ADMIN v6 + 吸顶导航 + 零泄露机械守卫
  python3 templates/map-review-report/review_cli.py build my-review.json --out dist/index.html

  # 3. 一键将 R5 平时考 / R6 上线大考结果转为同款网页阅读版
  python3 templates/map-review-report/review_cli.py from-standard <score输出目录> --project <项目名> --out dist/index.html

  # 4. 一键校验已有 HTML 报告或 CDS《审查框架》包
  python3 templates/map-review-report/review_cli.py check dist/index.html
  python3 templates/map-review-report/review_cli.py sync-cds --check
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import from_standard_result  # noqa: E402
import publish_cds_framework  # noqa: E402
import render_map_report  # noqa: E402

PRESETS = {
    "r1": "r1-code-review.example.json",
    "r2": "r2-arch-review.example.json",
    "r3": "r3-security-review.example.json",
    "r4": "arch-review.example.json",
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="一键复制 R1/R2/R3/R4 官方 JSON 模板草稿")
    p_init.add_argument("review_type", choices=("r1", "r2", "r3", "r4"), help="审查类型：r1 代码 / r2 架构 / r3 安全 / r4 临时深度评判")
    p_init.add_argument("--out", required=True, help="输出 JSON 路径")

    p_build = sub.add_parser("build", help="一键渲染 HTML 并自动运行设计规范守卫")
    p_build.add_argument("input_json", help="输入 JSON 路径")
    p_build.add_argument("--out", required=True, help="输出 HTML 路径")

    p_std = sub.add_parser("from-standard", help="一键将 R5 平时考 / R6 上线大考输出转为同款网页版")
    p_std.add_argument("result_dir", help="tools/score.py 输出目录（含 score.json / launch-result.json）")
    p_std.add_argument("--project", required=True, help="被审项目名")
    p_std.add_argument("--out", required=True, help="输出 HTML 路径")

    p_chk = sub.add_parser("check", help="校验任意 HTML 报告是否符合《审查框架》机械守卫")
    p_chk.add_argument("html_file", help="待检 HTML 文件")

    p_cds = sub.add_parser("sync-cds", help="校验或定时发布《审查框架》到 CDS 设计模块")
    p_cds.add_argument("--sync-skeleton", action="store_true", help="同步重生成 skeleton.html")
    p_cds.add_argument("--check", action="store_true", help="本地校验框架包")
    p_cds.add_argument("--publish", action="store_true", help="推送到 CDS 设计模块")

    args = ap.parse_args(argv)
    if args.cmd == "init":
        src = os.path.join(HERE, "examples", PRESETS[args.review_type])
        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        shutil.copyfile(src, args.out)
        print("OK: 已生成 {0} 模板草稿 -> {1}".format(args.review_type.upper(), args.out))
        return 0
    if args.cmd == "build":
        return render_map_report.main(["--input", args.input_json, "--output", args.out])
    if args.cmd == "from-standard":
        return from_standard_result.main(["--result-dir", args.result_dir, "--project", args.project, "--output", args.out])
    if args.cmd == "check":
        return render_map_report.main(["--check-design", args.html_file])
    if args.cmd == "sync-cds":
        flags = []
        if args.sync_skeleton:
            flags.append("--sync-skeleton")
        if args.check or not args.publish:
            flags.append("--check")
        if args.publish:
            flags.append("--publish-cds")
        return publish_cds_framework.main(flags)
    return 1


if __name__ == "__main__":
    sys.exit(main())
