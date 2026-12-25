#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极氪「积分活动 / 任务 / 社区发帖」只读探测工具。

目的：在不领取、不报名、不发帖、不删除的前提下，把下面这些信息查出来，帮助决定后续自动化什么：
  1. 当前任务列表（taskMsg）—— 看除了阅读/点赞/步行外，是否有发帖/答题等任务；
  2. 本月官方极分明细（逐条 eventName + 金额 + 汇总）—— 看哪些活动实际给过极分（例如「发布文章」）；
  3. 本月官方极值明细（逐条 eventName + 金额 + 汇总）；
  4. 只读探测活动/积分页面候选接口（活动列表、我的活动、极分页、极值任务等）。

全程只调用查询类接口；不会调用 activity/sign、claim、apply、collect、submit、delete 等写入接口。

用法：
    python src/discover.py                         # 交互输入 Token
    python src/discover.py --token-file token.txt
    ZEEKR_TOKEN="Bearer eyJ..." python src/discover.py
    python src/discover.py --out discover_report.txt
"""
import argparse
import json
import os
import sys
import time

import checkin

USER_PAGE_PATH = "/zeekrlife-mp-integral/v2/integral/userPage"
TASK_FLOW_PATH = "/zeekrlife-mp-mkt/toc/v1/taskFlow/page"
TASK_REACH_PATH = "/zeekrlife-mp-mkt/toc/v1/taskProgress/taskProgressReachMsg"
TASK_TEMPLATE_PATH = "/zeekrlife-mp-mkt/toc/v1/taskTemplate/get"
RULE_TEXT_PATH = "/zeekrlife-mp-integral/v1/integral/open/ruleText"

# 候选只读接口（来自 App 路由清单；是否可用/参数以实际返回为准；均只读）
READ_ONLY_PROBES = [
    {"label": "活动列表", "path": "/zeekrlife-bbs-theme/v1/activity/pub/list", "method": "POST", "payload": {}},
    {"label": "活动选项/筛选", "path": "/zeekrlife-bbs-theme/v1/activity/pub/choiceList", "method": "POST", "payload": {}},
    {"label": "我的活动", "path": "/zeekrlife-bbs-theme/v1/activity/queryMyActivityListV4", "method": "POST", "payload": {}},
    {"label": "极分页(userPage)", "path": USER_PAGE_PATH, "method": "GET", "payload": None},
    {"label": "极值页(zeekr/page)", "path": "/zeekrlife-mp-integral/v1/zeekr/page", "method": "POST", "payload": {}},
    {"label": "极值任务", "path": "/zeekrlife-mp-integral/v1/zeekr/account/task", "method": "POST", "payload": {}},
    {"label": "社区积分", "path": "/zeekrlife-bbs-theme/v1/integral/total", "method": "GET", "payload": None},
    {"label": "发帖任务记录", "path": TASK_FLOW_PATH, "method": "POST",
     "payload": {"activityRecord": "control_opinion_one", "optional": {"fetchStatisticsInfo": True, "fetchTaskTemplate": True},
                 "current": 1, "size": 20, "orders": [{"column": "expiredTime", "asc": False}]}},
    {"label": "发帖任务进度", "path": TASK_REACH_PATH, "method": "POST",
     "payload": {"activityRecord": "control_opinion_one", "optional": {"fetchStatisticsInfo": True}, "current": 1, "size": 20}},
    {"label": "积分规则文本", "path": RULE_TEXT_PATH, "method": "POST", "payload": {}},
]


def clean_token(raw):
    s = "".join(str(raw or "").split()).strip("\"'")
    if not s:
        return ""
    if s.lower().startswith("bearer"):
        s = s[6:]
    return "Bearer " + s


def _cst_now():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 8 * 3600))


def _cst_month():
    return time.strftime("%Y-%m", time.gmtime(time.time() + 8 * 3600))


def _preview(data, limit=600):
    try:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    except Exception:
        text = str(data)
    return text[:limit] + ("…" if len(text) > limit else "")


def collect_tasks(conf, token):
    """当前任务列表；返回 [{name, current, max, done, raw}]。"""
    tasks = checkin.fetch_tasks(conf, token)
    out = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        dto = t.get("taskTakeDTO") or {}
        out.append({
            "name": str(t.get("name") or ""),
            "current": dto.get("currentComplete", 0),
            "max": dto.get("maxCompleteLimit", 1),
            "done": checkin.task_done(t),
            "raw": t,
        })
    return out


def collect_official_detail(conf, token, kind, month=None):
    """本月官方极值/极分明细逐条 + 按 eventName 汇总。

    kind=extreme(极值, KR, zeekrValue) / points(极分, integralValue)；只把 flowType=1 的入账计入合计。
    """
    month = month or _cst_month()
    rows = checkin.fetch_official_rows(conf, token, kind)
    amount_field = "zeekrValue" if kind == "extreme" else "integralValue"
    month_rows = []
    by_event = {}
    total = 0
    inflow_count = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        business = str(row.get("businessTime") or "")
        if business[:7] != month:
            continue
        flow = row.get("flowType")
        if kind == "points" and isinstance(flow, dict):
            flow = flow.get("code")
        flow = str(flow)
        try:
            amount = int(row.get(amount_field))
        except (TypeError, ValueError):
            amount = None
        event = str(row.get("eventName") or "")
        month_rows.append({"time": business, "event": event, "amount": amount, "flow": flow, "inflow": flow == "1"})
        if flow == "1" and amount is not None and amount >= 0:
            inflow_count += 1
            total += amount
            key = event or "(无 eventName)"
            item = by_event.setdefault(key, {"event": key, "count": 0, "sum": 0})
            item["count"] += 1
            item["sum"] += amount
    month_rows.sort(key=lambda r: r["time"], reverse=True)
    by_event_list = sorted(by_event.values(), key=lambda x: (-x["sum"], x["event"]))
    return {
        "kind": kind,
        "month": month,
        "rows": month_rows,
        "by_event": by_event_list,
        "total": total,
        "inflow_count": inflow_count,
        "raw_count": len(rows),
    }


def collect_integral_tasks(conf, token):
    """读取极分账户页（userPage）：余额 + dailyIntegralTaskList 等任务列表 + 规则链接。"""
    res = checkin.api_call(conf, token, USER_PAGE_PATH, "GET", None)
    if str(res.get("code")) != "000000":
        raise RuntimeError(res.get("msg") or res.get("code") or "userPage 查询失败")
    data = res.get("data") or {}
    lists = []
    for key, value in data.items():
        if isinstance(value, list) and any(isinstance(x, dict) for x in value):
            lists.append({"key": key, "items": [x for x in value if isinstance(x, dict)]})
    return {
        "raw": data,
        "lists": lists,
        "balance": data.get("integralValue"),
        "last": data.get("lastIntegralValue"),
        "limitRuleLinkUrl": data.get("limitRuleLinkUrl"),
        "linkUrl": data.get("linkUrl"),
    }


def collect_posting_rules(conf, token, integral):
    """对 userPage 的 mktLimitIntegralTaskList 逐个拉 taskTemplate 规则和我的记录（只读）。"""
    items = []
    for lst in (integral or {}).get("lists", []):
        if lst.get("key") == "mktLimitIntegralTaskList":
            items = lst.get("items", [])
            break
    out = []
    for item in items:
        tid = str(item.get("id") or "")
        rec = {
            "id": tid,
            "name": item.get("name") or "",
            "rewardContent": item.get("rewardContent") or "",
            "topic": item.get("relatedExtTopicName") or "",
            "leftTime": item.get("leftTime"),
            "joinUserNumb": item.get("joinUserNumb"),
            "template": None,
            "template_err": None,
            "flow": None,
            "flow_err": None,
        }
        try:
            res = checkin.api_call(conf, token, TASK_TEMPLATE_PATH, "POST", {
                "optional": {"fetchBbsInfo": True, "fetchStatisticsInfo": False},
                "durationTimeFormat": "MM/dd HH:mm",
                "id": tid,
            })
            if str(res.get("code")) == "000000":
                rec["template"] = res.get("data") or {}
            else:
                rec["template_err"] = f"{res.get('code')}: {res.get('msg') or ''}"
        except Exception as e:  # noqa: BLE001
            rec["template_err"] = f"{type(e).__name__}: {e}"
        try:
            res = checkin.api_call(conf, token, TASK_FLOW_PATH, "POST", {
                "activityRecord": "control_opinion_one",
                "taskTemplateId": tid,
                "optional": {"fetchTaskTemplate": True},
                "current": 1,
                "size": 20,
            })
            if str(res.get("code")) == "000000":
                rec["flow"] = res.get("data") or {}
            else:
                rec["flow_err"] = f"{res.get('code')}: {res.get('msg') or ''}"
        except Exception as e:  # noqa: BLE001
            rec["flow_err"] = f"{type(e).__name__}: {e}"
        out.append(rec)
    return out


def probe_readonly(conf, token):
    """探测候选只读接口；单个失败不影响其他。返回 [{label,path,method,code,msg,preview,ok}]。"""
    results = []
    for item in READ_ONLY_PROBES:
        rec = {
            "label": item["label"],
            "path": item["path"],
            "method": item["method"],
            "code": "",
            "msg": "",
            "preview": "",
            "ok": False,
        }
        try:
            res = checkin.api_call(conf, token, item["path"], item["method"], item["payload"])
            rec["code"] = str(res.get("code") or "")
            rec["msg"] = str(res.get("msg") or res.get("message") or "")
            rec["ok"] = rec["code"] == "000000"
            rec["preview"] = _preview(res.get("data") if isinstance(res, dict) else res)
        except checkin.AuthError as e:
            rec["code"] = "AUTH"
            rec["msg"] = f"认证失败: {e}"
        except Exception as e:  # noqa: BLE001
            rec["code"] = "ERROR"
            rec["msg"] = f"{type(e).__name__}: {e}"
        results.append(rec)
    return results


def _print_detail(lines, title, detail):
    lines.append(title)
    if detail is None:
        lines.append("  ⚠️ 查询失败（详见上方/日志）")
        return
    lines.append(f"  本月记录 {len(detail['rows'])} 条，其中入账(flowType=1) {detail['inflow_count']} 条，合计 {detail['total']}")
    if detail["by_event"]:
        lines.append("  按 eventName 汇总（入账）:")
        for e in detail["by_event"]:
            lines.append(f"    +{e['sum']} × {e['count']}  {e['event']}")
    else:
        lines.append("  （本月暂无入账记录）")
    if detail["rows"]:
        lines.append("  逐条（时间 | 金额 | eventName | flow）:")
        for r in detail["rows"][:150]:
            amt = "?" if r["amount"] is None else f"{r['amount']:+d}"
            mark = "" if r["inflow"] else "（非入账）"
            lines.append(f"    {r['time']} | {amt} | {r['event'] or '(无 eventName)'} | flow={r['flow']}{mark}")
        if len(detail["rows"]) > 150:
            lines.append(f"    … 其余 {len(detail['rows']) - 150} 条未显示")
    lines.append("")


def build_report(conf, token, raw=False):
    """生成只读探测报告文本。"""
    info = checkin.parse_jwt_user_info(token)
    exp = checkin.token_expiry_info(token)
    month = _cst_month()
    lines = []
    lines.append("=" * 68)
    lines.append("极氪积分 / 活动 / 任务 只读探测报告（不领取、不报名、不发帖）")
    lines.append("=" * 68)
    lines.append(f"时间(北京): {_cst_now()}")
    if os.environ.get("GITHUB_REPOSITORY"):
        lines.append(f"仓库: {os.environ.get('GITHUB_REPOSITORY')} | run: {os.environ.get('GITHUB_RUN_ID', '?')}")
    lines.append(f"账号: {info.get('nickname') or '未知'} (ID: {info.get('accountId', '')})")
    lines.append(f"Token平台: {info.get('platform') or '未知'} | 到期: {exp.get('expiry') or '未知'} (剩余 {exp.get('days_left')} 天)")
    lines.append("")

    # 1) 任务列表
    lines.append("[1] 当前任务列表（taskMsg）")
    try:
        tasks = collect_tasks(conf, token)
    except checkin.AuthError as e:
        tasks = []
        lines.append(f"  ❌ 认证失败: {e}")
    except Exception as e:  # noqa: BLE001
        tasks = []
        lines.append(f"  ❌ 查询失败: {type(e).__name__}: {e}")
    if tasks:
        lines.append(f"  共 {len(tasks)} 项:")
        for t in tasks:
            state = "已完成" if t["done"] else "未完成"
            lines.append(f"  - {t['name'] or '(无名称)'}: {t['current']}/{t['max']} [{state}]")
        lines.append("  原始任务摘要（用于发现新任务类型/字段）:")
        for t in tasks:
            text = json.dumps(t["raw"], ensure_ascii=False, separators=(",", ":"))
            lines.append(f"    · {text if raw else _preview(t['raw'], 500)}")
    elif not lines[-1].startswith("  ❌"):
        lines.append("  （空）")
    lines.append("")

    # 2) 极分账户/极分任务
    lines.append("[2] 极分账户 & 极分任务（v2/integral/userPage）")
    try:
        integral = collect_integral_tasks(conf, token)
    except checkin.AuthError as e:
        integral = None
        lines.append(f"  ❌ 认证失败: {e}")
    except Exception as e:  # noqa: BLE001
        integral = None
        lines.append(f"  ❌ 查询失败: {type(e).__name__}: {e}")
    if integral is not None:
        lines.append(f"  当前极分余额: {integral['balance']} | lastIntegralValue: {integral['last']}")
        if integral.get("linkUrl"):
            lines.append(f"  积分说明: {integral['linkUrl']}")
        if integral.get("limitRuleLinkUrl"):
            lines.append(f"  发帖任务规则/记录页: {integral['limitRuleLinkUrl']}")
        for lst in integral["lists"]:
            lines.append(f"  {lst['key']}（{len(lst['items'])} 项）:")
            if "Task" in lst["key"]:
                for item in lst["items"]:
                    fields = []
                    for k in ("id", "ruleName", "name", "taskName", "rewardValue", "status", "showSort", "subTitle", "rewardContent", "relatedExtTopicName"):
                        if k in item and item[k] not in (None, ""):
                            fields.append(f"{k}={item[k]}")
                    lines.append("    - " + " | ".join(fields))
                    extra = {k: v for k, v in item.items() if k not in ("id", "ruleName", "name", "taskName", "rewardValue", "status", "showSort", "subTitle", "rewardContent", "relatedExtTopicName")}
                    if extra:
                        lines.append("      " + _preview(extra, 500))
            else:
                names = [str(x.get("name") or x.get("ruleName") or "?") for x in lst["items"]]
                lines.append("    " + ", ".join(names[:12]) + ("…" if len(names) > 12 else ""))
        list_keys = {lst["key"] for lst in integral["lists"]}
        other_keys = [k for k in integral["raw"].keys() if k not in ("integralValue", "lastIntegralValue", "linkUrl", "limitRuleLinkUrl") and k not in list_keys]
        if other_keys:
            lines.append("  其他字段: " + _preview({k: integral["raw"].get(k) for k in other_keys}, 500))
    lines.append("")

    # 3) 发帖活动规则
    lines.append("[3] 发帖活动规则（taskTemplate/get + taskFlow；只读）")
    if integral is None:
        lines.append("  ⚠️ 极分账户/任务未获取，跳过发帖活动规则查询")
    else:
        try:
            posting = collect_posting_rules(conf, token, integral)
        except Exception as e:  # noqa: BLE001
            posting = []
            lines.append(f"  ❌ 查询失败: {type(e).__name__}: {e}")
        if posting:
            lines.append(f"  发现 {len(posting)} 个发帖瓜分/任务活动:")
            for rec in posting:
                lines.append(
                    f"  - {rec['name']}（id={rec['id']}）| 奖励: {rec['rewardContent'] or '?'} | 话题: {rec['topic'] or '?'}"
                    f" | 参与人数: {rec['joinUserNumb']} | 剩余: {rec['leftTime']}ms"
                )
                if rec.get("template_err"):
                    lines.append(f"    ❌ 规则获取失败: {rec['template_err']}")
                else:
                    tpl = rec.get("template") or {}
                    if tpl.get("reachRewardRule") is not None:
                        lines.append(f"    奖励规则(reachRewardRule): {_preview(tpl.get('reachRewardRule'), 300)}")
                    if tpl.get("taskLimit") is not None:
                        lines.append(f"    发帖要求(taskLimit): {_preview(tpl.get('taskLimit'), 900)}")
                    theme = tpl.get("theme") or {}
                    for tt in theme.get("textThemes") or []:
                        if not isinstance(tt, dict):
                            continue
                        nodes = tt.get("nodes") or []
                        text = " / ".join(str(n) for n in nodes)
                        if text:
                            lines.append(f"    {tt.get('name') or tt.get('code') or '文本'}: {text[:1500]}")
                    rest = {k: v for k, v in tpl.items() if k not in ("taskLimit", "reachRewardRule", "theme")}
                    if rest:
                        lines.append(f"    其他模板字段: {_preview(rest, 700)}")
                if rec.get("flow_err"):
                    lines.append(f"    ⚠️ 我的记录查询: {rec['flow_err']}")
                else:
                    flow = rec.get("flow") or {}
                    records = flow.get("records") if isinstance(flow, dict) else None
                    total = flow.get("total") if isinstance(flow, dict) else None
                    lines.append(f"    我的记录: total={total} records={len(records) if isinstance(records, list) else '?'}"
                                 + (f" | {_preview(records[:1], 400)}" if isinstance(records, list) and records else ""))
        else:
            lines.append("  （未发现 mktLimitIntegralTaskList 发帖活动）")
    lines.append("")

    # 4) 极分明细
    try:
        points_detail = collect_official_detail(conf, token, "points", month)
        points_err = None
    except Exception as e:  # noqa: BLE001
        points_detail = None
        points_err = f"{type(e).__name__}: {e}"
    _print_detail(lines, f"[4] 本月极分明细（官方，{month}）", points_detail)
    if points_err:
        lines.append(f"  查询失败: {points_err}")
        lines.append("")

    # 5) 极值明细
    try:
        extreme_detail = collect_official_detail(conf, token, "extreme", month)
        extreme_err = None
    except Exception as e:  # noqa: BLE001
        extreme_detail = None
        extreme_err = f"{type(e).__name__}: {e}"
    _print_detail(lines, f"[5] 本月极值明细（官方，{month}）", extreme_detail)
    if extreme_err:
        lines.append(f"  查询失败: {extreme_err}")
        lines.append("")

    # 6) 只读接口探测
    lines.append("[6] 只读接口探测（活动/积分/发帖任务候选；仅查询，不执行任何报名/领取/发帖）")
    probes = probe_readonly(conf, token)
    for p in probes:
        status = "OK" if p["ok"] else "FAIL"
        msg = f" msg={p['msg']}" if p["msg"] else ""
        lines.append(f"  - [{status}] {p['label']} {p['method']} {p['path']} -> code={p['code']}{msg}")
        if p["preview"]:
            lines.append(f"      data: {p['preview']}")
    lines.append("")

    lines.append("[7] 说明")
    lines.append("  · 以上全部为只读查询；未调用报名(sign)/领取(claim/collect/apply)/发帖(submit)/删除(delete)等接口。")
    lines.append("  · 极值(KR, zeekrValue) 与 极分(integralValue) 是两套独立账本，本报告分开展示。")
    lines.append("  · 若某活动接口返回 400/参数缺失：需在 App 打开对应页面抓包，拿到真实 URL 与请求体后再接入。")
    lines.append("  · 发帖创建接口未在公开路由中确认，需要抓包「发布长文/短动态」请求；请勿在本报告中粘贴 Token。")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="极氪积分/活动/任务 只读探测（不领取/不报名/不发帖）")
    parser.add_argument("--token", help="极氪 Token（含 Bearer；不推荐放命令行，会进 PowerShell 历史）")
    parser.add_argument("--token-file", help="从文件读取极氪 Token")
    parser.add_argument("--out", help="把报告写入指定文件")
    parser.add_argument("--raw", action="store_true", help="打印完整任务 JSON（默认截断 500 字符）")
    args = parser.parse_args(argv)

    raw_token = ""
    if args.token:
        raw_token = args.token
    elif args.token_file:
        path = os.path.abspath(args.token_file)
        if not os.path.exists(path):
            print(f"❌ Token 文件不存在: {path}")
            return 1
        raw_token = open(path, "r", encoding="utf-8", errors="replace").read()
    elif os.environ.get("ZEEKR_TOKEN"):
        raw_token = os.environ["ZEEKR_TOKEN"]
    else:
        raw_token = input("极氪 Token（整行，含 Bearer 前缀；粘贴后回车）: ")
    token = clean_token(raw_token)
    if not token:
        print("❌ 没有读到有效 Token")
        return 1

    exp = checkin.token_expiry_info(token)
    if exp.get("expired"):
        print(f"❌ Token 已过期（{exp.get('expiry')}），无法探测；请先用 src/login.py 重新获取")
        return 1

    conf = checkin.load_config()
    report = build_report(conf, token, raw=args.raw)
    print(report)
    if args.out:
        out_path = os.path.abspath(args.out)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        print(f"报告已写入: {out_path}")
    print("⚠️ 报告中含账号/活动/积分信息，请勿公开粘贴含 Token 的内容。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已取消")
        sys.exit(130)
