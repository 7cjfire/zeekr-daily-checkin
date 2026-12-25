# -*- coding: utf-8 -*-
"""极氪 Token 自动同步到 GitHub 仓库 Secret。

目标仓库：<owner>/zeekr-daily-checkin-<尾号>（例如 -1、-2689）
  * 目标仓库不存在：自动在 owner 账号下新建同名仓库，并把当前本地仓库 main 推上去；
  * 写入 Secrets：ZEEKR_TOKEN（必填）、BARK_KEY（可选）；
  * 可选：写入后触发一次 GitHub Actions 手动运行。
GitHub 凭据读取顺序：
  1. 环境变量 GH_TOKEN / GITHUB_TOKEN
  2. Windows 凭据管理器中的 git:https://github.com（即平时 git push 用的登录态）
  3. ~/.git-credentials 或 ~/.config/gh/hosts.yml
"""
import base64
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request

API_URL = "https://api.github.com"
REPO_PREFIX = "zeekr-daily-checkin-"
DEFAULT_LOCAL_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class GitHubError(Exception):
    """GitHub 相关失败（凭据缺失/API 报错/推送失败等）。"""


def _default_local_repo_dir():
    return DEFAULT_LOCAL_REPO


def get_github_token():
    """读取 GitHub 凭据；返回值只用于内存中的 API 请求，不落盘、不打印。"""
    for key in ("GH_TOKEN", "GITHUB_TOKEN"):
        value = (os.environ.get(key) or "").strip()
        if value:
            return value

    if os.name == "nt":
        token = _read_windows_credential("git:https://github.com")
        if token:
            return token

    # 常见本地凭据文件兜底（Linux/macOS 或未用 GCM 的 Windows）
    candidates = [
        os.path.join(os.path.expanduser("~"), ".git-credentials"),
        os.path.join(os.path.expanduser("~"), ".config", "git", "credentials"),
    ]
    for path in candidates:
        try:
            if not os.path.exists(path):
                continue
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    m = re.search(r"https://[^:\s]+:([^@\s]+)@github\.com", line.strip())
                    if m:
                        return m.group(1)
        except Exception:
            pass
    try:
        hosts = os.path.join(os.path.expanduser("~"), ".config", "gh", "hosts.yml")
        if os.path.exists(hosts):
            text = open(hosts, "r", encoding="utf-8", errors="ignore").read()
            m = re.search(r"github\.com:.*?oauth_token:\s*(\S+)", text, re.S)
            if m:
                return m.group(1).strip("'\"")
    except Exception:
        pass

    raise GitHubError(
        "未找到 GitHub 凭据：请先在仓库目录执行 `git push` 登录 GitHub（或配置 git 凭据管理器），"
        "或设置环境变量 GH_TOKEN（需要 repo 权限的 PAT）。"
    )


def _read_windows_credential(target="git:https://github.com"):
    """从 Windows 凭据管理器读取 Generic 凭据中的 GitHub Token（UTF-16LE）。"""
    try:
        import ctypes
        from ctypes import wintypes

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR),
            ]

        advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
        advapi32.CredReadW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)
        ]
        advapi32.CredReadW.restype = wintypes.BOOL
        advapi32.CredFree.argtypes = [ctypes.c_void_p]

        ptr = ctypes.c_void_p()
        if not advapi32.CredReadW(target, 1, 0, ctypes.byref(ptr)):  # 1 = CRED_TYPE_GENERIC
            return ""
        try:
            cred = ctypes.cast(ptr, ctypes.POINTER(CREDENTIAL)).contents
            raw = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
            blob = raw.decode("utf-16-le", errors="ignore")
            m = re.search(r"(?:github_pat_|gh[pousr]_)[A-Za-z0-9_]+", blob)
            if m:
                return m.group(0)
            # 少数情况是 UTF-8 存法
            blob2 = raw.decode("utf-8", errors="ignore")
            m = re.search(r"(?:github_pat_|gh[pousr]_)[A-Za-z0-9_]+", blob2)
            if m:
                return m.group(0)
        finally:
            advapi32.CredFree(ptr)
    except Exception:
        pass
    return ""


def _err_msg(data):
    if isinstance(data, dict):
        return str(data.get("message") or data.get("error") or data)
    return str(data)[:200]


def _api(method, path, token, body=None, timeout=30):
    """调用 GitHub REST API，返回 (status_code, parsed_dict)；HTTP 错误不抛异常。"""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        API_URL + path, data=data, method=method,
        headers={
            "Authorization": "token " + token,
            "User-Agent": "zeekr-daily-checkin-sync",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            text = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status = e.code
        try:
            text = e.read().decode("utf-8", "replace")
        except Exception:
            text = ""
    except Exception as e:  # noqa: BLE001
        raise GitHubError(f"GitHub API 请求失败（{method} {path}）：{e}")
    try:
        parsed = json.loads(text) if text else {}
    except Exception:
        parsed = {"message": text[:300]}
    return status, parsed


def resolve_owner(github_token):
    """取当前 GitHub 凭据对应的账号名。"""
    status, data = _api("GET", "/user", github_token)
    if status != 200 or not isinstance(data, dict) or not data.get("login"):
        raise GitHubError(f"读取 GitHub 账号失败（HTTP {status}）：{_err_msg(data)}")
    return str(data["login"])


def normalize_suffix(suffix):
    """尾号规范化：允许 '1' / '-1' / ' 2689 '；拒绝空值、斜杠、空格等。"""
    s = str(suffix or "").strip().lstrip("-").strip()
    if not s or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", s):
        raise GitHubError("尾号格式不对：只能包含字母/数字/._-，例如 1、2689")
    return s


def repo_name_for(suffix):
    """按尾号得到目标仓库名：zeekr-daily-checkin-<尾号>。"""
    return REPO_PREFIX + normalize_suffix(suffix)


def repo_url(owner, repo_name):
    return f"https://github.com/{owner}/{repo_name}"


def _push_local_repo(github_token, owner, repo_name, local_repo_dir, branch="main"):
    """把本地仓库当前 HEAD 推到新建目标仓库的 main 分支（token 仅在内存/命令参数中使用）。"""
    url = f"https://{owner}:{github_token}@github.com/{owner}/{repo_name}.git"
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_ASKPASS"] = ""
    last_err = ""
    for attempt in range(3):
        try:
            proc = subprocess.run(
                ["git", "-C", local_repo_dir, "-c", "credential.helper=", "push", url, f"HEAD:{branch}"],
                capture_output=True, text=True, timeout=180, env=env,
            )
        except Exception as e:  # noqa: BLE001
            last_err = str(e)
        else:
            if proc.returncode == 0:
                return True
            last_err = ((proc.stderr or "") + (proc.stdout or "")).replace(github_token, "***").strip()
        if attempt < 2:
            time.sleep(2)
    raise GitHubError(
        "新建仓库后推送代码失败：" + (last_err[:300] or "未知错误") +
        "（请确认本地仓库已有提交且当前在仓库目录；也可手动 git push 后重试）"
    )


def ensure_repo(github_token, owner, repo_name, local_repo_dir=None, branch="main"):
    """确保目标仓库存在；不存在则在 owner 账号下新建并推送本地代码。返回是否新建。"""
    status, data = _api("GET", f"/repos/{owner}/{repo_name}", github_token)
    if status == 200:
        return False
    if status != 404:
        raise GitHubError(f"查询仓库失败（HTTP {status}）：{_err_msg(data)}")

    status, data = _api("POST", "/user/repos", github_token, {
        "name": repo_name,
        "description": "极氪 App 每日日常任务与权益助手（按尾号自动创建的账号副本）",
        "private": False,
        "auto_init": False,
        "has_issues": False,
        "has_projects": True,
        "has_wiki": False,
    })
    if status not in (201, 202):
        raise GitHubError(f"创建仓库失败（HTTP {status}）：{_err_msg(data)}")

    _push_local_repo(github_token, owner, repo_name, local_repo_dir or _default_local_repo_dir(), branch=branch)

    # 新仓库 Actions 默认开启；若被关闭则打开
    try:
        st, perms = _api("GET", f"/repos/{owner}/{repo_name}/actions/permissions", github_token)
        if st == 200 and not perms.get("enabled", True):
            _api("PUT", f"/repos/{owner}/{repo_name}/actions/permissions", github_token,
                 {"enabled": True, "allowed_actions": "all"})
    except Exception:
        pass
    return True


def set_secret(github_token, owner, repo_name, secret_name, secret_value):
    """用仓库公钥加密后写入 Actions Secret。"""
    try:
        from nacl import public as nacl_public
    except Exception as e:  # noqa: BLE001
        raise GitHubError("缺少 PyNaCl 依赖，无法加密写入 GitHub Secret：请先执行 pip install pynacl（" + str(e) + "）")

    status, data = _api("GET", f"/repos/{owner}/{repo_name}/actions/secrets/public-key", github_token)
    if status != 200 or not isinstance(data, dict) or not data.get("key") or not data.get("key_id"):
        raise GitHubError(f"读取仓库公钥失败（HTTP {status}）：{_err_msg(data)}")
    try:
        public_key = nacl_public.PublicKey(base64.b64decode(data["key"]))
        encrypted = base64.b64encode(nacl_public.SealedBox(public_key).encrypt(str(secret_value).encode("utf-8"))).decode("ascii")
    except Exception as e:  # noqa: BLE001
        raise GitHubError("Secret 加密失败：" + str(e))

    status, data = _api(
        "PUT", f"/repos/{owner}/{repo_name}/actions/secrets/{secret_name}", github_token,
        {"encrypted_value": encrypted, "key_id": data["key_id"]},
    )
    if status not in (201, 204):
        raise GitHubError(f"写入 Secret {secret_name} 失败（HTTP {status}）：{_err_msg(data)}")
    return True


def trigger_workflow(github_token, owner, repo_name, workflow="checkin.yml", ref="main"):
    """触发一次 workflow_dispatch（手动运行）。返回 (status, data)。"""
    return _api("POST", f"/repos/{owner}/{repo_name}/actions/workflows/{workflow}/dispatches", github_token, {"ref": ref})


def sync_account(suffix, zeekr_token, bark_key="", github_token=None, owner=None,
                 local_repo_dir=None, run_workflow=False):
    """按尾号把 Token 写入 GitHub：自动建仓（如缺失）→ 写 ZEEKR_TOKEN/BARK_KEY → 可选触发运行。"""
    suffix = normalize_suffix(suffix)
    local_repo_dir = local_repo_dir or _default_local_repo_dir()
    github_token = github_token or get_github_token()
    if not owner:
        owner = resolve_owner(github_token)
    repo_name = repo_name_for(suffix)
    created = ensure_repo(github_token, owner, repo_name, local_repo_dir)

    set_secret(github_token, owner, repo_name, "ZEEKR_TOKEN", zeekr_token)
    secrets = ["ZEEKR_TOKEN"]
    if bark_key:
        set_secret(github_token, owner, repo_name, "BARK_KEY", bark_key)
        secrets.append("BARK_KEY")

    dispatch = None
    if run_workflow:
        st, data = trigger_workflow(github_token, owner, repo_name)
        dispatch = {
            "ok": st in (201, 204),
            "status": st,
            "msg": "" if st in (201, 204) else _err_msg(data),
        }

    return {
        "owner": owner,
        "repo": repo_name,
        "url": repo_url(owner, repo_name),
        "created": created,
        "secrets": secrets,
        "dispatch": dispatch,
    }
