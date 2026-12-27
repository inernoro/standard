#!/usr/bin/env python3
"""校验、打包并定时发布《审查框架》（FW-REVIEW-STANDARD）至 CDS 设计模块。

数据源：仓库根目录 `.design/review-framework/`（charter.json、tokens.json、rules.md、components.md、skeleton.html）。
目标协议：CDS 设计工作台 `POST /api/projects/:projectId/design/frameworks/publish`（与 `cdscli framework publish` 完全同源）。

用法：
  # 1. 仅本地校验框架包完整性、无禁用色/Emoji 与骨架合规
  python3 templates/map-review-report/publish_cds_framework.py --check

  # 2. 重新生成 .design/review-framework/skeleton.html（与最新渲染器同步）
  python3 templates/map-review-report/publish_cds_framework.py --sync-skeleton

  # 3. 导出可供 `cdscli framework publish FW-REVIEW-STANDARD --file ...` 使用的单文件材料包
  python3 templates/map-review-report/publish_cds_framework.py --bundle-out dist/review-framework-bundle.json

  # 4. 定时/自动推送至 CDS 设计模块（依赖环境变量 CDS_HOST、CDS_PROJECT_IDS、CDS_DESIGN_TOKEN）
  python3 templates/map-review-report/publish_cds_framework.py --publish-cds
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FW_DIR = os.path.join(ROOT, ".design", "review-framework")
FRAMEWORK_ID = "FW-REVIEW-STANDARD"
FRAMEWORK_TITLE = "审查框架"
SOURCE_PATH = ".design/review-framework"

sys.path.insert(0, HERE)
import render_map_report  # noqa: E402

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF]")
FORBIDDEN_DARK_HEX_RE = re.compile(r"#(?:0a0a0f|0d0f12|03080a|121a24|141923)\b", re.I)


def _git_full_sha():
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", r.stdout.strip()):
            return r.stdout.strip()
    except Exception:
        pass
    return "0" * 40


def sync_skeleton():
    ex_path = os.path.join(HERE, "examples", "r2-arch-review.example.json")
    with open(ex_path, encoding="utf-8") as f:
        payload = json.load(f)
    html_out = render_map_report.render_report(payload)
    errs = render_map_report.check_design_html(html_out)
    if errs:
        raise RuntimeError("skeleton 渲染未通过 MAP v6 守卫: " + "; ".join(errs))
    skel_path = os.path.join(FW_DIR, "skeleton.html")
    os.makedirs(FW_DIR, exist_ok=True)
    with open(skel_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html_out)
    return skel_path, len(html_out.encode("utf-8"))


def load_bundle():
    required = ("charter.json", "tokens.json", "rules.md", "components.md", "skeleton.html")
    missing = [n for n in required if not os.path.isfile(os.path.join(FW_DIR, n))]
    if missing:
        raise RuntimeError("缺少 CDS 框架标准文件: " + ", ".join(missing))

    with open(os.path.join(FW_DIR, "charter.json"), encoding="utf-8") as f:
        charter = json.load(f)
    with open(os.path.join(FW_DIR, "tokens.json"), encoding="utf-8") as f:
        tokens = json.load(f)
    with open(os.path.join(FW_DIR, "rules.md"), encoding="utf-8") as f:
        rules = f.read().strip()
    with open(os.path.join(FW_DIR, "components.md"), encoding="utf-8") as f:
        components = f.read().strip()
    with open(os.path.join(FW_DIR, "skeleton.html"), encoding="utf-8") as f:
        skeleton = f.read().strip()

    return {
        "charter": charter,
        "tokens": tokens,
        "rules": rules,
        "components": components,
        "skeleton": skeleton,
    }


def validate_bundle(bundle):
    errors = []
    tokens = bundle.get("tokens")
    if not isinstance(tokens, dict):
        errors.append("tokens.json 必须为 JSON 对象")
    else:
        raw_tokens = json.dumps(tokens, ensure_ascii=False)
        if len(raw_tokens.encode("utf-8")) > 600_000:
            errors.append("tokens.json 超过 CDS 600KB 上限")
        if EMOJI_RE.search(raw_tokens):
            errors.append("tokens.json 禁止包含 Emoji 字符")
        if FORBIDDEN_DARK_HEX_RE.search(raw_tokens):
            errors.append("tokens.json 命中 CDS 禁用深色十六进制值")
        profile = tokens.get("profile") or {}
        if profile.get("id") != FRAMEWORK_ID:
            errors.append("tokens.profile.id 必须为 " + FRAMEWORK_ID)
        if profile.get("displayTitle") != FRAMEWORK_TITLE:
            errors.append("tokens.profile.displayTitle 必须为 " + FRAMEWORK_TITLE)
        if len(profile.get("shellConventions") or []) < 5:
            errors.append("tokens.profile.shellConventions 至少需 5 条外壳约定")
        briefs = profile.get("artboardBriefs") or {}
        for no in ("00", "01", "02", "03", "04"):
            if no not in briefs:
                errors.append("tokens.profile.artboardBriefs 缺少画板 " + no)
        if not (profile.get("customBoards") or []):
            errors.append("tokens.profile.customBoards 缺少 05 MECE 审查体系画板")

    for field in ("rules", "components", "skeleton"):
        val = bundle.get(field) or ""
        if not val:
            errors.append("缺少材料字段 " + field)
        if len(val.encode("utf-8")) > 64 * 1024:
            errors.append("{0} 超过 CDS 64KB 限制（当前 {1} bytes）".format(field, len(val.encode("utf-8"))))
        if EMOJI_RE.search(val):
            errors.append("{0} 包含禁用 Emoji 字符".format(field))

    skel_errs = render_map_report.check_design_html(bundle.get("skeleton") or "")
    for e in skel_errs:
        errors.append("skeleton.html 规范守卫失败: " + e)

    charter = bundle.get("charter") or {}
    for req_key in ("intent", "problems", "nonGoals", "scope", "owner"):
        if not charter.get(req_key):
            errors.append("charter.json 缺少必填字段 " + req_key)

    return errors


def _cds_request(method, url, token, payload=None, retry_id=None):
    headers = {
        "User-Agent": "curl/8.5.0",
        "X-AI-Access-Key": token,
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if retry_id:
        headers["Idempotency-Key"] = retry_id
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:400]
        raise RuntimeError("CDS API {0} {1} 返回 HTTP {2}: {3}".format(method, url, e.code, body))


def publish_to_cds(bundle, note=""):
    host = os.environ.get("CDS_HOST", "https://cds.miduo.org").strip().rstrip("/")
    token = os.environ.get("CDS_DESIGN_TOKEN", "").strip()
    raw_projects = os.environ.get("CDS_PROJECT_IDS", os.environ.get("CDS_PROJECT_ID", "")).strip()
    project_ids = [p.strip() for p in raw_projects.split(",") if p.strip()]
    if not token or not project_ids:
        raise RuntimeError("未配置 CDS_DESIGN_TOKEN 或 CDS_PROJECT_IDS，跳过 CDS 框架发布")

    sha = _git_full_sha()
    material = {k: bundle[k] for k in ("tokens", "rules", "components", "skeleton") if k in bundle}
    charter = bundle.get("charter")
    results = []

    for pid in project_ids:
        base = "{0}/api/projects/{1}/design".format(host, urllib.parse.quote(pid, safe=""))
        ws = _cds_request("GET", base, token)
        existing = next((fw for fw in (ws.get("frameworks") or []) if fw.get("id") == FRAMEWORK_ID), None)
        versions = (existing or {}).get("versions") or []
        if any(v.get("sourceCommit") == sha for v in versions):
            cur_v = versions[-1]["version"]
            results.append({"projectId": pid, "frameworkId": FRAMEWORK_ID, "status": "up-to-date", "version": cur_v, "sourceCommit": sha})
            continue
        expected_version = versions[-1]["version"] if versions else 0
        command = {
            "type": "framework.publish",
            "frameworkId": FRAMEWORK_ID,
            "title": FRAMEWORK_TITLE,
            "expectedVersion": expected_version,
            "sourceCommit": sha,
            "material": material,
            "note": note or "自动同步 inernoro/standard@{0}《审查框架》".format(sha[:12]),
        }
        explicit_source_path = os.environ.get("CDS_SOURCE_PATH", "").strip()
        if explicit_source_path:
            command["sourcePath"] = explicit_source_path
        if charter is not None:
            command["charter"] = charter
        req_id = hashlib.sha256(json.dumps([pid, command], sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        receipt = _cds_request("POST", base + "/frameworks/publish", token, {**command, "requestId": req_id}, retry_id=req_id)
        new_v = (receipt.get("result") or {}).get("version", expected_version + 1)
        adoption_url = "{0}/design?{1}".format(
            host,
            urllib.parse.urlencode({"project": pid, "framework": FRAMEWORK_ID, "version": new_v, "tab": "adoption"}),
        )
        results.append({
            "projectId": pid,
            "frameworkId": FRAMEWORK_ID,
            "status": "published",
            "version": new_v,
            "sourceCommit": sha,
            "adoptionUrl": adoption_url,
        })
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sync-skeleton", action="store_true", help="用最新渲染器重新生成 .design/review-framework/skeleton.html")
    ap.add_argument("--check", action="store_true", help="校验 .design/review-framework/ 是否满足 CDS 框架发布规范")
    ap.add_argument("--bundle-out", help="写出单文件 JSON 材料包（可供 cdscli framework publish 使用）")
    ap.add_argument("--publish-cds", action="store_true", help="通过 CDS_HOST + CDS_PROJECT_IDS + CDS_DESIGN_TOKEN 发布到 CDS 设计模块")
    ap.add_argument("--note", default="", help="本次框架发布变更说明")
    args = ap.parse_args(argv)

    if args.sync_skeleton:
        p, sz = sync_skeleton()
        print("SYNCED SKELETON -> {0} ({1} bytes)".format(p, sz))

    bundle = load_bundle()
    errs = validate_bundle(bundle)
    if errs:
        for e in errs:
            print("CDS FRAMEWORK CHECK FAIL:", e, file=sys.stderr)
        return 1

    if args.check:
        print("PASS: CDS《审查框架》({0}) 5 份标准材料校验通过，满足五画板 + 05 MECE 画板与 64KB/600KB 体积上限".format(FRAMEWORK_ID))

    if args.bundle_out:
        out_dir = os.path.dirname(os.path.abspath(args.bundle_out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.bundle_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(bundle, f, ensure_ascii=False, indent=2)
        print("BUNDLE WRITTEN ->", args.bundle_out)

    if args.publish_cds:
        res = publish_to_cds(bundle, note=args.note)
        print("CDS_PUBLISHED:", json.dumps(res, ensure_ascii=False))

    return 0


if __name__ == "__main__":
    sys.exit(main())
