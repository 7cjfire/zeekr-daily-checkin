#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把已有的极氪 Token 写入 GitHub 仓库 Secret。

目标仓库：<owner>/zeekr-daily-checkin-<尾号>（如 -1、-2689）
  * 目标仓库不存在：自动创建并把本地当前代码推上去；
  * 写入 Secret：ZEEKR_TOKEN（必填）、BARK_KEY（可选）；
  * 可选 --run：写入后触发一次 GitHub Actions 手动运行。

用法（在仓库根目录执行）：
    python src/sync_github.py --suffix 1 --token-file .zeekr_token_1.txt
    python src/sync_github.py --suffix 2689 --token-file token.txt --bark-key "你的BarkKey"
    python src/sync_github.py --suffix 1 --run
    # 不传 --token / --token-file 时：依次读环境变量 ZEEKR_TOKEN，或交互输入（交互输入不会进 PowerShell 命令历史）

GitHub 凭据：优先环境变量 GH_TOKEN/GITHUB_TOKEN，其次 Windows 凭据管理器（git push 的登录态）。
验证：默认会先调一次极氪只读查询接口确认 Token 有效；不想验证可加 --no-verify。
"""
import argparse
import os
import sys

import checkin
import github_sync

READONLY_PATH = "/zeekrlife-mp-val/v1/carEnergy/getUncollectedBallsPageNew"


def clean_token(raw):
    """清洗 Token：去空白/引号，规范 Bearer 前缀。"""
    s = "".join(str(raw or "").split()).strip("\"'")
    if not s:
        return ""
    if s.lower().startswith("bearer"):
        s = s[6:]
    return "Bearer " + s


def verify_token(token):
    """校验 Token：过期时间 + 调一次只读接口确认鉴权有效。返回 (info, expiry_info)。"""
    info = checkin.parse_jwt_user_info(token)
    exp = checkin.token_expiry_info(token)
    if not info.get("accountId"):
        raise github_sync.GitHubError("Token 解析失败：不是有效的极氪 Token（应包含三段式 JWT 与账号信息）")
    if exp.get("expired"):
        raise github_sync.GitHubError(f"Token 已过期（{exp.get('expiry')}）")
    try:
        res = checkin.api_call(
            {"APP_VERSION": "5.0.8"}, token, READONLY_PATH, "POST",
            {"accountId": info["accountId"]},
        )
    except checkin.AuthError as e:
        raise github_sync.GitHubError(f"Token 校验失败（{e}）")
    if str(res.get("code")) != "000000":
        raise github_sync.GitHubError(f"Token 校验失败: {res.get('msg') or res.get('code')}")
    return info, exp


def main(argv=None):
    parser = argparse.ArgumentParser(description="把极氪 Token 写入 GitHub 仓库 Secret（按尾号自动定位/创建仓库）")
    parser.add_argument("--suffix", help="目标仓库尾号（如 1 / 2689 → zeekr-daily-checkin-<尾号>）；不填则提示输入")
    parser.add_argument("--token", help="极氪 Token（整行，含 Bearer 前缀）；注意命令行会进入 PowerShell 历史，建议改用 --token-file 或交互输入")
    parser.add_argument("--token-file", help="从文件读取极氪 Token（如 .zeekr_token_1.txt / token.txt）")
    parser.add_argument("--bark-key", default=os.environ.get("BARK_KEY", ""), help="可选的 Bark Key，一并写入 BARK_KEY Secret（也可用环境变量 BARK_KEY）")
    parser.add_argument("--run", action="store_true", help="写入 Secret 后触发一次 GitHub Actions 手动运行")
    parser.add_argument("--owner", default="", help="GitHub 账号（默认自动取当前登录账号）")
    parser.add_argument("--no-verify", action="store_true", help="跳过极氪接口校验（仅做 JWT 解析/过期检查）")
    args = parser.parse_args(argv)

    print("=" * 56)
    print("极氪 Token → GitHub 仓库 Secret（按尾号自动放置）")
    print("=" * 56)

    # 1) 读取 Token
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

    # 2) 校验 Token
    try:
        info = checkin.parse_jwt_user_info(token)
        exp = checkin.token_expiry_info(token)
        if exp.get("expired"):
            raise github_sync.GitHubError(f"Token 已过期（{exp.get('expiry')}）")
        if not args.no_verify:
            info, exp = verify_token(token)
    except github_sync.GitHubError as e:
        print("❌ " + str(e))
        return 1
    print(f"账号: {info.get('nickname') or '未知'} (ID: {info.get('accountId', '')})")
    print(f"签发平台: {info.get('platform') or '未知'} | 过期时间: {exp.get('expiry') or '未知'}")
    if exp.get("days_left") is not None and 0 <= exp["days_left"] < 7:
        print(f"⚠️ Token 剩余 {exp['days_left']} 天，请尽快更新")

    # 3) 目标仓库尾号
    raw_suffix = args.suffix if args.suffix else input("目标仓库尾号（如 1 或 2689）: ").strip()
    try:
        suffix = github_sync.normalize_suffix(raw_suffix)
    except github_sync.GitHubError as e:
        print("❌ " + str(e))
        return 1
    repo_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # 4) 同步
    try:
        github_token = github_sync.get_github_token()
        owner = args.owner.strip() or github_sync.resolve_owner(github_token)
        res = github_sync.sync_account(
            suffix, token, bark_key=args.bark_key or "",
            github_token=github_token, owner=owner, local_repo_dir=repo_dir,
            run_workflow=args.run,
        )
    except github_sync.GitHubError as e:
        print("❌ 写入 GitHub 失败: " + str(e))
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"❌ 写入 GitHub 失败: {type(e).__name__}: {e}")
        return 1

    print(f"✅ 已写入 GitHub Secrets: {', '.join(res.get('secrets', []))} @ {owner}/{res.get('repo')}")
    if res.get("created"):
        print("   （目标仓库为本次自动创建，已推送当前本地代码）")
    print(f"   仓库: {res.get('url')}")
    if args.bark_key:
        print("   已一并写入 BARK_KEY")
    else:
        print("   未提供 Bark Key；需要推送可加 --bark-key 或在仓库 Secrets 里手动添加 BARK_KEY")
    dispatch = res.get("dispatch")
    if dispatch:
        if dispatch.get("ok"):
            print("   🚀 已触发一次 GitHub Actions 手动运行（约 3~9 分钟完成）")
        else:
            print(f"   ⚠️ 触发运行失败: {dispatch.get('msg') or dispatch.get('status')}")
    print("⚠️ 安全提示：Token 相当于账号密码，请勿发到群聊/截图/提交到 Git。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已取消")
        sys.exit(130)
