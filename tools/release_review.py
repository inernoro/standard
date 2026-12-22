"""按附录 K、L 生成或核对单仓库上线证据。只读本地记录，不连接服务、不替人签字。"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
IDS = tuple(f"K-{n:02d}" for n in range(1, 51))
REQUIRED = {"K-02", "K-26", "K-44", "K-45", "K-46", "K-47", "K-48"}
BY_FEATURE = {
    "accounts": {"K-05", "K-37"}, "money": {"K-50"}, "database": {"K-28"},
    "web_ui": {"K-01", "K-22", "K-43"}, "file_upload": {"K-12"},
}
SHA = re.compile(r"[0-9a-f]{40}")


def catalog():
    # 直接用规范表的检查项和阶段，兼容独立技能包。拒绝缺条、重号或未知阶段。
    base = ROOT if (ROOT / "appendix").is_dir() else ROOT / "references"
    text = (base / "appendix" / "K-release-coverage.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (K-\d+) \| ([^|]+) \| [^|]+ · (前|前＋产) \|", text, re.M)
    if tuple(i for i, _, _ in rows) != IDS:
        raise ValueError("附录 K 编号或阶段不完整，请核对所用标准版本")
    return {i: (title, stage) for i, title, stage in rows}


def template(facts):
    runs = [dict(phase=phase, run_id="", repository=facts.get("repository", ""),
                 commit=facts["commit"], status="", scope="", delta="", finished_at="", reviewer="", evidence="")
            for phase in ("基线", "复核", "终审")]
    items = []
    for i, (title, stage) in catalog().items():
        item = dict(id=i, title=title, objects=[], verified=[], result="", evidence="", owner="", reviewer="")
        if stage == "前＋产":
            item.update(production_plan="", production_verified=[], production_result="", production_evidence="")
        items.append(item)
    return dict(id="L-23", tested_commit=facts["commit"], release_id="", implementer="", batch="",
                result="", evidence="", scope_result="", scope_evidence="",
                daybreak=runs, open_blockers=None, security_result="", security_check="",
                business_result="", business_check="", coverage=items)


def field(row, key):
    value = row.get(key)
    return value.strip() if isinstance(value, str) else ""


def records(row, key):
    values = row.get(key)
    return values if isinstance(values, list) and all(isinstance(v, dict) for v in values) else []


def check_rounds(runs, facts, implementer, missing):
    repo = field(facts, "repository")
    if not repo:
        missing.append("快照缺仓库名，请在项目约定填写 review_repository")
    if len(runs) < 3:
        missing.append("Daybreak 至少需要基线、复核、终审三轮")
    seen_ids, seen_reports = set(), set()
    last = None
    for n, run in enumerate(runs, 1):
        label = f"第{n}轮"
        phase = "基线" if n == 1 else "终审" if n == len(runs) else "复核"
        if run.get("phase") != phase or run.get("status") != "completed":
            missing.append(f"{label}缺已完成的{phase}")
        if phase == "复核" and field(run, "reviewer").casefold() == implementer.casefold():
            missing.append(label + "需实施修复者以外的人复核")
        try:
            when = datetime.fromisoformat(field(run, "finished_at").replace("Z", "+00:00"))
            if when.tzinfo is None or (last and when <= last):
                raise ValueError
            last = when
        except (ValueError, OverflowError):
            missing.append(label + "完成时间缺时区、无效或先后有误")
        if field(run, "repository").casefold() != repo.casefold():
            missing.append(label + "仓库不符")
        commit = field(run, "commit")
        if not SHA.fullmatch(commit) or (n >= len(runs) - 1 and commit != facts["commit"]):
            missing.append(label + "提交不符")
        for key, seen in (("run_id", seen_ids), ("evidence", seen_reports)):
            value = field(run, key)
            if not value or value in seen:
                missing.append(f"{label}的 {key} 缺失或重复")
            seen.add(value)
        for key in ("scope", "delta", "reviewer"):
            if not field(run, key):
                missing.append(f"{label}缺 {key}")


def object_ids(item, key, missing):
    ids = item.get(key)
    if not isinstance(ids, list) or not ids or any(not isinstance(i, str) or not i.strip() for i in ids):
        missing.append(f"{item['id']} 缺 {key} 对象清单")
        return set()
    unique = {i.strip() for i in ids}
    if len(ids) != len(unique):
        missing.append(f"{item['id']} 的 {key} 对象重复")
    return unique


def compare_objects(item, expected, key, missing):
    actual = object_ids(item, key, missing)
    for ids, label in ((expected - actual, "漏验"), (actual - expected, "范围外")):
        if ids:
            missing.append(f"{item['id']} {key} {label} " + "、".join(sorted(ids)))


def check_coverage(items, facts, production, failed, missing):
    features = facts.get("features") or {}
    exclusions = facts.get("coverage_exclusions") or {}
    required = REQUIRED.copy()
    if not isinstance(features, dict) or not isinstance(exclusions, dict):
        missing.append("项目约定的功能或排除记录格式错误")
        features, exclusions = {}, {}
    for key, ids in BY_FEATURE.items():
        if features.get(key) is True:
            required.update(ids)
    rules = catalog()
    seen, excluded, post = set(), [], 0
    for item in items:
        i = field(item, "id")
        if i not in rules or i in seen:
            missing.append(f"未知或重复编号 {i}")
        seen.add(i)
        if item.get("result") == "不通过" or item.get("production_result") == "不通过":
            failed.append(i + " 未通过")
        if i not in rules:
            continue
        title, stage = rules[i]
        if item.get("title") != title or not field(item, "owner") or not field(item, "evidence"):
            missing.append(i + " 缺匹配的检查项、检查人或证据")
        if not field(item, "reviewer") or field(item, "reviewer").casefold() == field(item, "owner").casefold():
            missing.append(i + " 缺独立复核人")
        if item.get("result") == "不适用":
            if i in required or item.get("objects") or item.get("verified") or not field(facts, "agreement") or not field(exclusions, i):
                missing.append(i + " 不能排除或缺项目约定依据")
            excluded.append(i)
            continue
        expected = object_ids(item, "objects", missing)
        compare_objects(item, expected, "verified", missing)
        if item.get("result") != "通过":
            missing.append(i + " 未验完")
        if stage == "前＋产":
            post += 1
            if production:
                compare_objects(item, expected, "production_verified", missing)
            if not field(item, "production_plan"):
                missing.append(i + " 缺生产核验计划")
            if production and (item.get("production_result") != "通过" or not field(item, "production_evidence")):
                missing.append(i + " 缺生产生效记录")
    missing.extend(i + " 缺项" for i in IDS if i not in seen)
    return excluded, post


def judge(row, facts, production=False):
    """明确失败优先。其余缺项返回没验。签发摘要绑定明细，明细另存受限档案。"""
    failed, missing = [], []
    if row.get("id") != "L-23" or not SHA.fullmatch(field(facts, "commit")) or row.get("tested_commit") != facts["commit"]:
        missing.append("缺 L-23 或被验完整提交号不符")
    for key, name in (("result", "总评"), ("scope_result", "范围复核"),
                      ("security_result", "安全复测"), ("business_result", "业务回归")):
        if row.get(key) == "不通过":
            failed.append(name + "未通过")
        elif row.get(key) != "通过":
            missing.append(name + "待核对")
    if production and not field(row, "batch"):
        missing.append("缺生产核验批次")
    for key in ("release_id", "implementer", "scope_evidence", "security_check", "business_check", "evidence"):
        if not field(row, key):
            missing.append("缺 " + key)
    blockers = row.get("open_blockers")
    if type(blockers) is not int or blockers < 0:
        missing.append("未确认阻断项数")
    elif blockers:
        failed.append(f"仍有 {blockers} 项阻断")
    runs = records(row, "daybreak")
    check_rounds(runs, facts, field(row, "implementer"), missing)
    excluded, post = check_coverage(records(row, "coverage"), facts, production, failed, missing)
    proof = [row, facts.get("coverage_exclusions"), facts.get("features"), facts.get("agreement")]
    digest = hashlib.sha256(json.dumps(proof, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    notes = failed + missing
    if notes:
        summary = "，".join(notes[:6]) + (f"等共 {len(notes)} 处" if len(notes) > 6 else "")
    else:
        tasks = "、".join(field(r, "run_id") for r in runs)
        stage = f"{row['batch']} 生产核验通过 {post} 项" if production else f"{post} 项待生产核验"
        na = "、".join(excluded) or "无"
        summary = (f"{row['release_id']} {facts['repository']}，Daybreak {len(runs)} 轮（{tasks}），"
                   f"附录 K 上线前通过 {len(IDS) - len(excluded)} 项，不适用 {na}。{stage}。"
                   f"范围 {row['scope_evidence']}，安全 {row['security_check']}，业务 {row['business_check']}")
    result = "不通过" if failed else "没验" if missing else "通过"
    return result, f"{summary}。记录 {field(row, 'evidence') or '待补'}，明细指纹 {digest}"


def read(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} 应为 JSON 对象")
    return value


def get_row(path, commit):
    row = read(path)
    if "items" in row:
        matches = [x for x in records(row, "items") if x.get("id") == "L-23"]
        if row.get("commit") != commit or len(matches) != 1:
            raise ValueError("大考提交不符或 L-23 缺失、重复")
        row = matches[0]
    return row


def original(row):
    # 生产回填只能追加批次和结果，不得改动原范围、计划和验收依据。
    frozen = {k: v for k, v in row.items() if k != "batch"}
    frozen["coverage"] = [{k: v for k, v in item.items()
                           if k not in ("production_result", "production_evidence", "production_verified")}
                          for item in records(row, "coverage")]
    return frozen


def verify(repo, commit, path, agreement=None, approved=None, release_id=None):
    if not repo or not SHA.fullmatch(commit):
        raise ValueError("请核实目标仓库名及 40 位被验提交号")
    cfg = read(agreement) if agreement else {}
    facts = dict(commit=commit, repository=repo, features=cfg.get("features"),
                 agreement=agreement.name if agreement else "", coverage_exclusions=cfg.get("coverage_exclusions"))
    row = get_row(path, commit)
    if release_id and field(row, "release_id") != release_id:
        raise ValueError(f"{repo} 发布单编号不符")
    if approved:
        prior = get_row(approved, commit)
        if approved.samefile(path) or field(prior, "batch") or original(prior) != original(row):
            raise ValueError(f"{repo} 生产回填与上线前原件不符，须另存且保留原始记录")
        if judge(prior, facts)[0] != "通过":
            raise ValueError(f"{repo} 原件未通过上线前核验")
    result, reason = judge(row, facts, production=bool(approved))
    print(f"{repo} L-23 {result}。{reason}")
    return result == "通过", row


def manifest(path, production):
    data, base = read(path), path.parent
    release_id, entries = field(data, "release_id"), records(data, "repositories")
    if not release_id or not entries:
        raise ValueError("发布清单缺发布单编号或应审仓库")
    repos, tasks, reports, batches = set(), set(), set(), set()
    passed = 0
    for entry in entries:
        repo, record, agreement = (field(entry, k) for k in ("repository", "record", "agreement"))
        if repo.casefold() in repos or not record or (production and not field(entry, "production_record")):
            raise ValueError(f"{repo} 仓库重复或缺少记录路径")
        repos.add(repo.casefold())
        ok, row = verify(repo, field(entry, "commit"), base / (entry["production_record"] if production else record),
                         base / agreement if agreement else None, base / record if production else None, release_id)
        if not ok:
            continue
        for run in row["daybreak"]:
            task, report = field(run, "run_id"), field(run, "evidence")
            if task in tasks or report in reports:
                raise ValueError(f"{repo} 跨仓库重复使用 Daybreak 任务或报告")
            tasks.add(task)
            reports.add(report)
        batches.add(field(row, "batch"))
        passed += 1
    if production and len(batches) > 1:
        raise ValueError("各仓库生产核验批次不一致")
    print(f"{release_id} 按清单逐仓通过 {passed}/{len(entries)}")
    return passed == len(entries)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", type=Path, help="创建空白记录，不覆盖已有文件")
    mode.add_argument("--check", type=Path, help="核对单仓记录或 launch.json 的 L-23")
    mode.add_argument("--manifest", type=Path, help="逐仓核对经确认的发布清单")
    parser.add_argument("--repository", help="发布清单中的仓库名，如 org/app")
    parser.add_argument("--commit", help="发布清单中的 40 位被验提交号")
    parser.add_argument("--agreement", type=Path, help="项目约定 JSON，含 features 和 coverage_exclusions")
    parser.add_argument("--production", action="store_true", help="同时核对受控发布后的生产回填")
    parser.add_argument("--approved", type=Path, help="单仓核对生产回填时提供上线前原件")
    args = parser.parse_args(argv)
    try:
        if args.manifest:
            if args.repository or args.commit or args.agreement or args.approved:
                parser.error("多仓核验请在清单中逐仓指定仓库、提交、项目约定和记录路径")
            ok = manifest(args.manifest, args.production)
        else:
            repo = (args.repository or "").strip()
            if not SHA.fullmatch(args.commit or "") or not repo or (args.init and args.production):
                parser.error("请核实仓库名及完整提交号，--init 不接受 --production")
            if args.production != bool(args.approved):
                parser.error("单仓生产核验要同时给出 --production 和 --approved 原件")
            if args.init:
                blank = template(dict(repository=repo, commit=args.commit))
                with args.init.open("x", encoding="utf-8") as f:
                    json.dump(blank, f, ensure_ascii=False, indent=2)
                    f.write("\n")
                print(f"已生成 {args.init}，请按附录 L 填写")
                return 0
            ok, _ = verify(repo, args.commit, args.check, args.agreement, args.approved)
        print("本项核对不能替代正式放行。")
        return 0 if ok else 1
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
