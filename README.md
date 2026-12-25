# Zeekr Daily Checkin（极氪日常权益助手）

极氪 App 每日签到 / 步数 / 阅读 / 每周点赞 / 领取权益的自动化工具。主脚本 `checkin.py` 纯 Python 3 标准库、**零第三方依赖**；支持 **GitHub Actions 云端免费运行**、OpenWrt / Linux / Windows 本地运行；支持 **iOS Bark** 与 **安卓 Accnotify（安卓版 Bark）** 推送。（`login.py` / `sync_github.py` 自动写 GitHub Secret 时需要 `PyNaCl`：`pip install pynacl`。）

> ⚠️ 非官方项目，仅供个人学习与自用；自动化操作可能触发平台风控，风险自担。

---

## 目录

1. [它能做什么 & 实际效果](#一它能做什么--实际效果)
2. [快速开始（GitHub Actions）](#二快速开始github-actions)
3. [获取 Token：短信登录一键写入 Secret（推荐）](#三获取-token短信登录一键写入-secret推荐)
4. [推送配置：iOS Bark / 安卓 Accnotify](#四推送配置ios-bark--安卓-accnotify)
5. [两个人 / 多账号怎么用](#五两个人--多账号怎么用)
6. [本地 / 服务器 / OpenWrt 运行](#六本地--服务器--openwrt-运行)
7. [配置项总表](#七配置项总表)
8. [任务流程与拟人节奏](#八任务流程与拟人节奏)
9. [极值 vs 极分（分开统计）](#九极值-vs-极分分开统计)
10. [安全与隐私](#十安全与隐私)
11. [常见问题与排查](#十一常见问题与排查)
12. [项目结构](#十二项目结构)

---

## 一、它能做什么 & 实际效果

### 每天自动完成的事

按固定顺序**串行**执行，任务之间带拟人随机停顿：

1. **每日签到**（+ 成长值/连续签到天数）
2. **步数上报**：默认随机 `5000~15000` 步，完成「步行3000步」任务（当天已达标则跳过）
3. **阅读文章**：打开今日任务文章，停留 `25~70` 秒，浏览评论/推荐
4. **每周点赞帖子**：广场挑帖（跳过自己/已赞）→ 点赞 → 复查任务；没更新换帖重试；无帖时给今日文章兜底点赞
5. **领取权益**：能量球（步行碳积分）→ 极值 → 碎片（批量，逐项核对）→ 七日连签奖励；等 75~165 秒再补领一轮
6. **官方月度统计**：极值（KR）与极分是两个独立账本，分别查询、分行显示（见[第九节](#九极值-vs-极分分开统计)）
7. **Bark / Accnotify 推送**：成功汇总、Token 到期提醒、鉴权失败告警

### 你会看到的效果

- **日志示例**（GitHub Actions 或本地终端，数值为示例，实际以账号为准）：

```text
==========================================
极氪 App 每日日常任务启动: 2026-12-26 07:31:08 [GitHub Actions 云端执行]
⏱ 执行节奏: human
==========================================
👤 当前车主: 小黑紫的爸爸 (ID: 187321****8160)
  📣 推送区分: 分组=极氪-2689 / 标签=2689
[1/5] 执行每日签到...
  ✅ 每日签到: 今日已签到 (连续签到7天(1/7))
[2/5] 步数上报...
  🚶 步数上报成功: 9120 步
[3/5] 检查日常任务 (阅读文章)...
  📖 正在阅读文章 (ID: 2033731556337631232)...
  ✅ 阅读文章任务已完成
[4/5] 检查每周点赞帖子任务...
  👍 每周点赞帖子: 本周已完成，跳过
[5/5] 检索并领取未领取权益...
  当前碳积分总额: 80, 极值: 12, 待领数量: 2
  ♻️ 能量球已领: +80g
  🏆 极值已领: +1
  ⏳ 奖励异步入账（1~3 分钟），等待 96 秒后补领一轮...
  ✅ 领取完成: 能量球 +80g, 极值 +1
  [官方月度明细] 2026-12（极值 / 极分 分开统计）
  📊 本月极值（官方）：12 KR（活跃 10 · 盲盒 2 · 其他 0）
  📊 本月极分（官方）：9（碎片 3 · 生日 0 · 锦鲤 0 · 其他 6）
任务总结与推送...
  📲 已通过 Bark 发送推送通知
```

- **推送示例**（标题按仓库尾号区分，见[第四节](#四推送配置ios-bark--安卓-accnotify)）：

```text
标题：🚗 极氪日常任务已完成 · 2689
正文：
👤 账号: 小黑紫的爸爸
✅ 每日签到: 今日已签到 (连续签到7天(1/7))
🚶 步数上报: 9120 步
📖 阅读文章: 已完成 (获新碎片)
👍 每周点赞: 本周已完成
🎁 领取权益: 能量球 +80g, 极值 +1, 碎片(雪豹), 七日奖励(极值 5 KR)
📊 本月极值（官方）：12 KR（活跃 10 · 盲盒 2 · 其他 0）
📊 本月极分（官方）：9（碎片 3 · 生日 0 · 锦鲤 0 · 其他 6）
📊 账户资产: 碳积分 80 | 极值 12
⏰ 执行时间: 07:36:42 (GitHub Actions 云端执行)
```

- **Token 失效 / 过期时**：Actions 直接**红叉**（退出码 1），Bark 单独告警（不会再出现“绿勾但没领到”）：

```text
标题：🚨 极氪签到失败: Token 已失效 · 2689
正文：
👤 账号: 小黑紫的爸爸
❌ 认证失败: 登录已失效，请重新登录
⚠️ 请重新抓包更新 ZEEKR_TOKEN，或运行 python src/login.py 重新登录获取 Token
```

- **Token 剩余不足 7 天**：正常推送正文里会多一行提醒：

```text
⚠️ Token 将于 2027-12-20 13:51:15 过期（北京时间，剩余 3 天），请尽快更新！
```

- **每天大约几条推送？** Actions 每天 3 个时窗，每个时窗各跑一次完整流程、各推一条（最多 3 条）；若某次被 GitHub 调度丢弃则少一条。两次之间签到会幂等跳过，但领取/统计照常执行。

### 已经修好的坑（与旧版本相比）

| 项目 | 说明 |
|---|---|
| 能量球/极值领不到 | 改用 `energyIds:[球id]` 逐个领取（旧版传 `accountId` 无效） |
| 碎片虚报 | `batchApply` 逐项核对 `success`，外层成功≠单项成功 |
| 奖励延迟入账 | 第一轮后等 75~165 秒补领一轮；失败原因写入 Bark |
| 极值/极分混用 | 官方两套账本分开查询：极值（KR）/ 极分，各有明细 |
| 步数太高 | 默认随机 5000~15000，可 `STEPS` 自定义或 `off` |
| 鉴权失效假绿 | `401/403/000009/认证失败文案` → 红叉 + Bark 告警 |
| Token 到期无感 | 剩余 <7 天提醒；已过期直接拦截并告警 |
| 复制 Token 带换行 | 自动去除空白/引号/缺 `Bearer` 前缀 |
| 定时太偏 | 冷门分钟 + 拟人节奏（但仍受 GitHub 调度影响，见 FAQ） |
| 手工粘 Token 易丢 | `login.py` 登录后自动写 Secret；失败保留临时备份 |
| 安卓收不到 | 新增 `BARK_MODE=accnotify`（安卓版 Bark） |
| 多账号混在一起 | 按仓库尾号自动生成标题标签/分组 |

---

## 二、快速开始（GitHub Actions）

### 1. 准备仓库

**推荐**：直接在本机执行登录脚本，它会自动创建/更新对应尾号仓库并写入 Secret（见[第三节](#三获取-token短信登录一键写入-secret推荐)）：

```sh
python3 src/login.py --suffix 1
python3 src/login.py --suffix 2689 --run
```

如果手工操作：`git clone` / Fork 本仓库到你的账号；目标是每个账号一个仓库 `zeekr-daily-checkin-<尾号>`。

### 2. 配置 Secrets（必须）

仓库 → **Settings → Secrets and variables → Actions → Secrets**：

| Name | 说明 |
|---|---|
| `ZEEKR_TOKEN` | 极氪 Token（整行，含 `Bearer ` 前缀；脚本会自动清洗空白） |
| `BARK_KEY` | Bark / Accnotify 设备密钥（可选；不填则不推送） |

### 3. 配置 Variables（可选）

同一页面切到 **Variables** 页签：

| Name | 取值 | 说明 |
|---|---|---|
| `STEPS` | 不填 / `9000` / `5000-15000` / `off` | 步数上报；默认随机 5000~15000；`off` 关闭 |
| `PACE` | 不填 / `human` / `fast` / `off` | 拟人节奏；默认 `human`（整轮含启动约 3~9 分钟）；`fast` 调试；`off` 不等待 |
| `BARK_MODE` | 不填 / `bark` / `accnotify` | 不填=iOS Bark；安卓填 `accnotify` |
| `BARK_SERVER` | 如 `https://an.trah.cn` | 自定义推送服务器；iOS 默认 `https://api.day.app`，Accnotify 默认 `https://an.trah.cn` |
| `BARK_GROUP` | 如 `家庭` | 覆盖默认分组（默认按仓库尾号：`极氪-<尾号>`） |
| `BARK_TAG` | 如 `爸爸` | 覆盖标题后缀/标签（默认按仓库尾号或昵称） |

### 4. 启用 Actions 并测试

1. 仓库顶部 **Actions** → 启用 workflow（`I understand my workflows, go ahead and enable them`）；
2. 选「极氪每日日常任务」→ 右侧 **Run workflow**；
3. 等 **3~9 分钟**（拟人节奏，正常现象，不是卡住）；
4. 看手机推送和 Actions 日志：出现 `🎉`/`✅` 与本月极值/极分两行即正常；
5. 若红叉：看 Bark 告警或日志里的 `❌ 认证失败` / `Token 已过期`，按[第三节](#三获取-token短信登录一键写入-secret推荐)重新获取 Token。

### 5. 定时说明

- workflow 的 cron：`30 23,4,11 * * *`（UTC）→ **北京时间 07:30 / 12:30 / 19:30 触发**；
- 触发后按 `PACE` 随机等待（默认 20~180 秒）再开始；整轮 3~9 分钟；
- 三个时窗各执行一次完整流程（最多 3 条推送）；
- ⚠️ GitHub 的 schedule 可能**延迟甚至被丢弃**（整点/半点尤其严重）；漏跑时下一个时窗或次日补领。需要更准时的随机触发，可改用本地/OpenWrt 的 `--cron` 模式（见[第六节](#六本地--服务器--openwrt-运行)）；
- 公开仓库 60 天无提交会被 GitHub 停用 schedule，去 Actions 页点 **Enable workflow** 即可。

---

## 三、获取 Token：短信登录一键写入 Secret（推荐）

### 1. `src/login.py` 能做什么

**手机号 + 短信验证码 → 自动登录 → 自动写入 `zeekr-daily-checkin-<尾号>` 仓库的 `ZEEKR_TOKEN` Secret**。不用抓包、不用手动复制 Token，也不怕电脑中途死机把 Token 弄丢。

前置：
- 本机 Python 3.8+；
- `PyNaCl`（用于加密写入 GitHub Secret）：`pip install pynacl`（本机已装可跳过）；
- GitHub 凭据：优先环境变量 `GH_TOKEN`；否则自动读 **Windows 凭据管理器**（平时 `git push` 的登录态）。若读不到，先 `git push` 一次或设置 `$env:GH_TOKEN="github_pat_..."`（需要 repo 权限）。

### 2. 用法

```powershell
# 在仓库目录执行
python src\login.py --suffix 1              # 写入 zeekr-daily-checkin-1
python src\login.py --suffix 2689 --run     # 写入 -2689，并触发一次 Actions
python src\login.py --suffix 2689 --bark-key "你的BarkKey"
python src\login.py --no-github             # 只在本地取 Token 并显示
```

**执行流程**：

```text
手机号 → 确认尾号（--suffix 或提示，直接回车用手机尾号 4 位）
  → 准备目标仓库（不存在则自动创建并推送当前本地代码）
  → [1/3] 发短信验证码
  → 输入验证码
  → [2/3] 登录（小程序身份，约 1 秒）
  → [3/3] 自检 Token
  → 临时备份 .zeekr_token_<尾号>.txt（gitignore）
  → 立即写入目标仓库 ZEEKR_TOKEN（可选 BARK_KEY）
  → 成功后删除备份；默认不显示完整 Token
```

参数：

| 参数 | 说明 |
|---|---|
| `--suffix <尾号>` | 目标仓库尾号（如 `1`、`2689`、`-2689` 均可）；不填会提示输入 |
| `--bark-key <key>` | 一并写入 `BARK_KEY` Secret；也可用环境变量 `BARK_KEY` |
| `--run` | 写入后触发一次 GitHub Actions 手动运行 |
| `--show-token` | 仍在终端显示完整 Token（默认不显示） |
| `--no-github` | 不写 GitHub，只本地取 Token |
| `--out token.txt` | 另存 Token 文件（注意保密，用完删除） |
| `--phone 138...` | 预先填手机号 |
| `--github-owner` | 指定 GitHub 账号；默认取当前凭据的登录账号 |

**防丢机制**：登录成功后先把 Token 写到仓库目录 `.zeekr_token_<尾号>.txt`（已加入 `.gitignore`），写入 GitHub 成功后自动删除；失败时保留该文件并打印路径，可直接重试：

```powershell
python src\sync_github.py --suffix 2689 --token-file .zeekr_token_2689.txt
```

**目标仓库不存在时**：脚本会在你的账号下新建 `zeekr-daily-checkin-<尾号>` 并把当前本地代码推上去。因为 GitHub 不允许把自己账号的仓库再 fork 回同一个账号，所以它是**内容一致的独立副本**，不是 GitHub 上的 fork 关系。

### 3. 已有 Token 想补写 / 重试 / 校验

```powershell
python src\sync_github.py --suffix 1                       # 交互粘贴 Token（不进 PowerShell 历史）
python src\sync_github.py --suffix 1 --token-file token.txt
python src\sync_github.py --suffix 2689 --bark-key "xxx" --run
python src\sync_github.py --suffix 1 --no-verify            # 跳过极氪只读校验（只检查 JWT/过期）
```

`sync_github.py` 默认先用只读接口校验 Token 有效，避免把截断/失效 Token 写进 Secret；再自动建仓（如缺失）→ 写 Secret → 可选触发运行。

> 不要把 Token 放在 `--token` 命令行参数里（会进入 PowerShell 历史）；用交互输入或 `--token-file`。

### 4. 传统方式：抓包复制 Token（备选）

1. 手机连 Wi-Fi，开抓包工具（iOS：Stream；Android：Reqable），信任 HTTPS 证书；
2. 打开极氪 App →【我的 / 社区】下拉刷新；
3. 抓包历史里搜索 `Bearer`，找到请求头 `Authorization: Bearer eyJ...`，整行复制；
4. 到仓库 Secrets 更新 `ZEEKR_TOKEN`（脚本会自动清洗换行/空白/引号）；
5. 或本地验证：`$env:ZEEKR_TOKEN="Bearer ..."; python src\checkin.py`。

> 极氪有两套 token：只有 `iss=prod, aud=app`、`sub` 里带 `accountInfoDTO` 的那枚才是本脚本用的（约 1 年）；吉利中台那枚 7 天过期且签到接口不认。

### 5. 活动 / 积分探测（只读，不写入）

想先看看有哪些「积分活动」（发帖/答题/活动等）可以做，先跑只读探测脚本 `src/discover.py`——**只查询，不领取、不报名、不发帖、不删除**：

**方式 A：GitHub Actions（推荐，不需要本地 Token）**

1. 打开仓库 **Actions** → 左侧选「**极氪积分活动探测（只读）**」→ **Run workflow**；
2. 等约 1 分钟，点开运行日志；把 `[1]~[6]` 的输出复制出来即可（也可直接发给我）；
3. 该 workflow 用的是仓库 Secret `ZEEKR_TOKEN`，不会执行签到/领取，也不会改任何东西。

**方式 B：本地运行**

```powershell
python src\discover.py                      # 交互粘贴 Token
python src\discover.py --token-file token.txt --raw
python src\discover.py --out discover_report.txt
```

**报告内容**：

1. **当前任务列表**（`taskMsg`）：任务名/进度 + 原始 JSON，用来发现是否有「发帖/答题」等新任务；
2. **极分账户 & 极分任务**（`v2/integral/userPage`）：极分余额、`dailyIntegralTaskList`（如「极物文字评价」「站内发帖」等任务及奖励）、发帖任务规则/记录页链接；
3. **发帖活动规则**（`taskTemplate/get` + 我的记录）：逐个拉取 `mktLimitIntegralTaskList` 里发帖瓜分活动的 `taskLimit`（话题/字数/图片/视频要求）、奖励规则、参与人数、我的参与记录，以及任务介绍/任务规则全文（参与人群、原创要求、AI 限制、发放时间等）；
4. **本月极分明细**（官方账本逐条）：时间、金额、`eventName`，并按 `eventName` 汇总（例如能看出「发布文章」「每日签到」「集碎片赢好礼」各给了多少极分）；
5. **本月极值明细**（同上，KR 口径）；
6. **只读接口探测**：活动列表、我的活动、极分页、极值任务、社区积分、发帖任务记录/进度、积分规则文本等候选接口的 `code/msg/摘要`；返回 `400/参数缺失` 说明需要抓包拿真实参数；
7. 说明与安全边界。

> 说明：报告包含账号/活动/积分信息；公开仓库的 Actions 日志是公开的，介意的话可在本地运行或把仓库设为 private。
> 发帖创建、每周答题的接口目前不在公开路由里；如果探测显示参数缺失，就需要在 App 里抓一次包确认（抓包时务必抹掉 `Authorization`）。
> ⚠️ 发帖活动规则通常**明确禁止 AI 工具代写/生图、搬运、刷数据、同一篇帖子多话题复用、活动期内删除**等，违者取消资格；`discover.py` 只做只读发现/提醒，不会自动发帖。建议用本人原创内容 + 真实图片，在 App 内手动发布。

---

## 四、推送配置：iOS Bark / 安卓 Accnotify

### iOS（官方 Bark，默认）

1. App Store 安装 **Bark**；
2. 打开 App 首页复制专属链接里的 `YOUR_KEY`（`https://api.day.app/YOUR_KEY/`）；
3. 仓库 Secret `BARK_KEY` 填 `YOUR_KEY`；**不需要**设 `BARK_MODE`。

### 安卓（Accnotify，安卓版 Bark）

官方 Bark 只有 iOS；安卓用开源兼容实现 [Accnotify](https://github.com/trah01/Accnotify)（支持 Android 8+）：

1. 从 [Accnotify Releases](https://github.com/trah01/Accnotify/releases) 安装 APK，按 App 指引开启权限，确认首页「服务已连接」；
2. 首页复制 **Push 链接**：`https://an.trah.cn/push/你的设备密钥`；
3. 仓库 Variables 设：`BARK_MODE=accnotify`、`BARK_SERVER=https://an.trah.cn`（自建服务器填自己的地址）；
4. 仓库 Secret `BARK_KEY` 填 Push 链接里的**设备密钥**（整条链接粘进去也会自动提取 key）。

脚本会用 Accnotify 格式发送：`POST {BARK_SERVER}/push/{key}`，body `{title, body, group, icon}`。

> Accnotify 的分组：`group` 为 `important` / `work` / `life` 时对应重要提醒 / 工作 / 生活通知渠道；其他名称（如 `极氪-2689`）作为普通分组。
> 收不到消息时先在 App 里点「学习怎么用」发测试消息，检查权限/保活/服务器地址。

### 推送消息怎么区分

| 场景 | 做法 |
|---|---|
| 每人各自 `BARK_KEY` | 各发各的手机，天然不混 |
| 共用同一个 `BARK_KEY` | 自动按仓库尾号区分：标题 `🚗 极氪日常任务已完成 · 2689` / `· 1`；分组 `极氪-2689` / `极氪-1`；正文带 `👤 账号: 昵称` |
| 主仓库 / 本地运行 | 标题标签 = 账号昵称；分组 `极氪` |
| 自定义 | Variables `BARK_TAG`（如 `爸爸`）替换标签；`BARK_GROUP`（如 `家庭`）替换分组 |
| 失败告警 | `🚨 极氪签到失败: Token 已失效 · 2689`（或 `Token 已过期`） |

---

## 五、两个人 / 多账号怎么用

当前脚本**一次运行只处理一个账号**（一个 `ZEEKR_TOKEN`）。两个人用推荐每人一个仓库：

| 仓库 | 说明 |
|---|---|
| `zeekr-daily-checkin-1` | 第 1 个人：自己的 `ZEEKR_TOKEN`、`BARK_KEY` |
| `zeekr-daily-checkin-2689` | 第 2 个人：自己的 `ZEEKR_TOKEN`、`BARK_KEY` |
| `zeekr-daily-checkin` | 主仓库（可留作模板/自用） |

- 每个仓库用 `python src/login.py --suffix <尾号>` 自动写入对应 Secret；仓库不存在会自动创建；
- 两个仓库是两个独立 workflow run，**通常落在不同 GitHub runner、不同公网 IP**（但不保证，且都属于 GitHub 机房 IP）；如果希望各自家庭宽带 IP，可让两人各自本地/OpenWrt 运行；
- 如果不希望别人共享同一个推送设备，各配各的 `BARK_KEY`；若共用，按仓库尾号自动区分标题/分组（见[第四节](#四推送配置ios-bark--安卓-accnotify)）；
- Actions 域名/IP 无法指定；需要固定不同出口 IP，可用本地/OpenWrt 各自网络，或在 workflow 里自行配置 `HTTPS_PROXY` 环境变量（脚本 `urllib` 会遵循）。
- 如果给不同人用，**各自仓库、各自 Secrets** 比一个仓库里放两个 Token 更安全。

> 本地 `--cron` 模式的“当日已签到锁定”状态是按单账号存的；多账号本地运行请分目录/分 `LOG_FILE` 或使用手动模式。

---

## 六、本地 / 服务器 / OpenWrt 运行

### 本地直接运行

```powershell
cd zeekr-daily-checkin
$env:ZEEKR_TOKEN = "Bearer eyJ..."
$env:BARK_KEY = "your-key"            # 可选
python src\checkin.py --gha           # 推荐：带启动随机等待 + 拟人节奏
python src\checkin.py                 # 手动即时：不启动等待，但仍有任务间拟人停顿
python src\checkin.py --cron          # 本地定时：随机选早/中/晚时段 + 15~1785 秒随机延迟 + 当日锁
python src\checkin.py --check-missed  # 20:00 后开机补签（当日未完成时）
```

本地调试怕等太久（`fast` 仍有启动随机和 90 秒级补领，整轮约 2~5 分钟）：

```powershell
$env:PACE = "fast"     # 接近旧版的短间隔，整轮约 2~5 分钟
python src\checkin.py --gha
```

配置读取优先级：**环境变量 > `config.json` / `zeekr.conf` > 默认值**。可复制 `config.example.json` → `config.json`（已 gitignore）或 `zeekr.conf.example` → `zeekr.conf`（权限建议 600）。`LOG_FILE` 可指定日志路径（默认 `/var/log/zeekr_checkin.log`）。

### OpenWrt / 软路由 / Linux

- `install_openwrt.sh` 为沿用上游的旧一键脚本（可参考），新功能（短信登录、拟人节奏、极值/极分、安卓推送）以仓库内 `src/` + crontab 手动部署为准；
- crontab 示例：`30 7,12,19 * * * cd /opt/zeekr-daily-checkin && /usr/bin/python3 src/checkin.py --cron >> /tmp/zeekr.log 2>&1`；
- 首次可 `python3 src/login.py --no-github` 取 Token 后写入 `zeekr.conf`（或 `config.json`），Token 也可用 `--out` 保存后复制。

---

## 七、配置项总表

| 配置 | 位置 | 默认 | 说明 |
|---|---|---|---|
| `ZEEKR_TOKEN` | Secret / 环境变量 / 配置文件 | — | 极氪 Token（含 `Bearer `），自动清洗 |
| `BARK_KEY` | Secret / 环境变量 / 配置文件 | — | Bark / Accnotify 设备密钥；不填不推送 |
| `STEPS` | Variable / 环境变量 | 随机 5000~15000 | `9000` 固定、`5000-15000` 区间、`off` 关闭 |
| `PACE` | Variable / 环境变量 | `human` | `human` 拟人 / `fast` 快速 / `off` 不等待 |
| `BARK_MODE` | Variable / 环境变量 | `bark` | `bark`（iOS/官方）/ `accnotify`（安卓；别名 `acc`/`android`） |
| `BARK_SERVER` | Variable / 环境变量 | `https://api.day.app`（iOS）/ `https://an.trah.cn`（安卓） | 自定义推送服务器 |
| `BARK_GROUP` | Variable / 环境变量 | 按尾号 `极氪-<尾号>`（主仓库 `极氪`） | 覆盖推送分组 |
| `BARK_TAG` | Variable / 环境变量 | 按尾号 / 昵称 | 覆盖标题后缀/标签 |
| `BARK_ICON` | 配置文件 / 环境变量 | 车标头像 | 推送图标 |
| `DEVICE_ID` | 配置文件 / 环境变量 | 自动 | 手动覆盖设备 ID；小程序 Token 默认用 JWT 里的 `lastLoginDeviceId` |
| `LOG_FILE` | 配置文件 / 环境变量 | `/var/log/zeekr_checkin.log` | 本地日志维护路径（>200KB 自动裁剪） |

`PACE=human` 各阶段等待（秒）：

| 阶段 | 等待 |
|---|---|
| Actions 触发 → 开始 | 20~180 |
| 签到 → 下一步 | 6~15 |
| 步数上报前 / 后 | 3~8 / 3~8 |
| 步数 → 打开文章 | 5~12 |
| 进入正文前 | 2~5 |
| **阅读停留** | **25~70** |
| 浏览评论/推荐前 | 2~5 |
| 读完 → 社区 | 6~15 |
| 挑帖 / 翻页 | 2~5 |
| 点赞 → 复查 | 2~5（换帖 4~8） |
| 文章兜底点赞后 | 3~6 |
| 领取前 | 8~20 |
| 每个能量球 / 极值 | 2~6 |
| 每个七日奖励 | 3~7 |
| **两轮补领之间** | **75~165** |
| 领取后复查步数 | 2~5 |

整轮（含启动等待与补领）约 **3~9 分钟，通常 4~6 分钟**。`fast` 约 **2~5 分钟**（回到接近旧版的短间隔）；`off` 不等待（仅调试用）。

---

## 八、任务流程与拟人节奏

```text
[启动] 随机等待（human 20~180 秒）
  ↓
[1/5] 签到
  ↓ 6~15 秒
      拉任务列表（供步数/阅读判断）
[2/5] 步数上报（「步行3000步」已达标则跳过；默认 5000~15000）
  ↓ 3~8 + 5~12 秒
[3/5] 阅读文章（进入正文 → 停留 25~70 秒 → 评论/推荐）
  ↓ 6~15 秒
[4/5] 每周点赞（广场挑帖 → 点赞 → 复查；换帖重试 / 文章兜底）
  ↓ 8~20 秒
[5/5] 领取：能量球 → 极值 → 碎片 → 七日奖励
  ↓ 等 75~165 秒
      第二轮补领
  ↓
      步数补报（若「步行3000步」仍未达标）
      官方月度极值/极分明细（分开统计）
      Bark / Accnotify 推送
```

- **为什么顺序固定**：能量球入账会推进「减碳 2000g」任务生成新碎片；步数要在领取前；阅读在点赞前以便文章兜底；并发容易风控。
- **随机性**：启动延迟、各阶段停顿、步数数值（默认区间随机）、点赞挑帖；**顺序不乱、并发不发**。
- **Token 检查**：开始前查 `exp`；已过期直接拦截（红叉 + 告警）；剩余 <7 天写入推送提醒。
- **鉴权失效**：任意接口返回 401/403、`000009`、或“认证失败/登录已失效/未授权”等文案 → 立即停止、退出码 1、Bark 告警；Actions 显示红叉。
- **领取失败**：单项失败/未领净会写入日志与 Bark（`⚠️ 领取失败 N 项: ...`），不会静默吞掉。

---

## 九、极值 vs 极分（分开统计）

**极值（KR）** 和 **极分** 是极氪两个独立体系，接口、字段、单位都不同，不能合并成“极值积分”：

| 项目 | 官方接口 | 单位 | 本期拆分 | 说明 |
|---|---|---|---|---|
| **极值** | `/zeekrlife-mp-integral/v1/zeekr/toc/account/zgreen/zeekr/details` | KR | 活跃 / 盲盒 / 其他 | 签到、极值能量球、七日盲盒等 |
| **极分** | `/zeekrlife-mp-integral/v2/integral/toc/zgreen/detail` | 分 | 碎片 / 生日 / 锦鲤 / 其他 | 积分（碎片合成/生日/锦鲤等），可兑换权益 |

- 脚本在领取后分别查询两套官方账本，**只统计当前月（北京时间）、入账 `flowType=1` 的记录**，分页拉全并校验条数；
- 输出两行，互不混用：
  - `📊 本月极值（官方）：X KR（活跃 a · 盲盒 b · 其他 c）`
  - `📊 本月极分（官方）：Y（碎片 f · 生日 b · 锦鲤 k · 其他 o）`
- 任一账本失败只显示 `⚠️ 官方极值/极分明细未获取`，不影响另一项和主流程；Actions 日志会打印 `⚠️ 官方明细查询异常: ...` 便于排查；
- 说明：
  - 这是**本月官方明细**，不是账户余额；当前余额请看 App；
  - 领取里的「极值 +N」只指极值；`ZEEKR_VALUE` 领取不会动极分；
  - 极分不是本脚本领取的（碎片合成动物等会在 App 里到账极分）；脚本只做官方统计；
  - `📊 账户资产: 碳积分 X | 极值 Y` 来自待领接口，与上面的“本月极值/极分”是两组不同来源。

---

## 十、安全与隐私

- **Token / Bark Key 只在 GitHub Secrets**：加密存储、日志自动脱敏、只读不可见；不要在 issue/README/聊天里贴 Token；
- **公开仓库的 Actions 日志**：任何人可看运行日志，内容包含昵称、打码后的 accountId、步数、领取/月度统计；**不含 Token / BARK_KEY / GitHub 凭据**。若介意，可把 `-1`/`-2689` 设为 private（注意私有仓库 Actions 免费额度 2000 分钟/月）；
- **GitHub 账号安全**：只有 owner 一个 collaborator 时，拿到你的账号/写权限才能改 workflow 窃取 Secret；建议开启 2FA、不要加陌生 collaborator；
- **本机 GitHub 凭据**：`login.py` / `sync_github.py` 会从 Windows 凭据管理器读取 `git push` 的 OAuth 凭据（有 repo 写权限）；只在内存使用、不写仓库、不打印；不要让别人使用你的 Windows 账号；
- **Token 备份**：`.zeekr_token_<尾号>.txt` 已 `.gitignore`；同步成功自动删除，`--out` 文件请自行删除；
- **Token 等于账号密码**：有效期约 1 年；如果曾发到聊天/命令行/截图，建议用 `python src/login.py --suffix <尾号>` 换新 Token（旧 Token 是否立即失效由极氪服务端决定，可在 App 退出重登）；
- **Bark / Accnotify key**：泄露最多被发垃圾推送，可在 App 里重置/重新绑定；多人不要共用同一个 key；
- 不要把真实 Token 写进 `config.json`/`zeekr.conf` 后提交；`.gitignore` 已排除 `*.conf`、`*.json`（`config.example.json` 除外）、`*.token`、`*.key`、`.zeekr_token*`。

---

## 十一、常见问题与排查

**Q：`login.py` 登录失败怎么办？**
- `000007 刚刚已经发过了`：等 60 秒再试；
- `700001/700002 验证码不对或已过期`：重新获取验证码；
- `300036 手机号格式不支持`：填 11 位大陆手机号（`13800138000`）；脚本会自动去空格/`+86`；
- `未授权此应用登录`：确认走的是小程序身份（本脚本已处理）；若仍出现，重试登录；
- `无法使用 GitHub 自动写入`：先 `git push` 登录 GitHub，或 `$env:GH_TOKEN="你的PAT"`；也可加 `--no-github` 只取 Token；
- `准备目标仓库失败`：确认本地仓库有提交、已 push；或在 GitHub 手动建 `zeekr-daily-checkin-<尾号>` 后重试。

**Q：Token 失效/过期了？**
- 现象：Actions 红叉 + Bark `🚨 极氪签到失败: Token 已失效/已过期 · <尾号>`；
- 处理：`python src\login.py --suffix <尾号>`（或抓包更新 Secret `ZEEKR_TOKEN`），然后手动 Run 一次。

**Q：为什么 Actions 显示绿色，但某个任务没成功？**
- 鉴权类失败（401/403/000009）现在是红叉；但业务性失败（如点赞没达标、某接口异常、官方明细未获取）仍可能绿勾，Bark 正文会有 `⚠️` 行或 `未获取` 提示，Actions 日志有详情；以 Bark 和日志为准。

**Q：为什么没收到 Bark 推送？**
- 检查 Secret `BARK_KEY`；安卓检查 `BARK_MODE=accnotify`、`BARK_SERVER`、key 是否是 Push 链接里的设备密钥；Accnotify 是否在线/权限/保活；先 App 内「学习怎么用」发测试；
- iOS 检查 key 是否填对、Bark App 通知权限。

**Q：步数太高/想关闭？**
- 默认 5000~15000；Variables `STEPS=5000-8000` 或固定 `7000`；`STEPS=off` 关闭。

**Q：`--cron` 本地模式和 Actions 有什么区别？**
- Actions：固定 07:30 / 12:30 / 19:30 触发 + 启动随机延迟；但 GitHub 可能延迟/丢触发；
- `--cron`：在本地按当前时间判断早/中/晚时段随机命中，再随机延迟 15~1785 秒；当日成功一次后锁定；需要机器/路由器常开。

**Q：怎么调节奏/不要等待？**
- Variables `PACE=human`（默认，整轮约 3~9 分钟）/`fast`（约 2~5 分钟）/`off`（不等待，仅调试/测试）。

**Q：为什么会有 Node.js 20 deprecated 提示？**
- 当前 workflow 用 `actions/checkout@v4`、`actions/setup-python@v5`，GitHub 会提示将被强制跑在 Node 24，不影响功能；想消掉可改为 `@v5`、`@v6`。

**Q：官方明细显示“未获取”？**
- 查看 Actions 日志 `⚠️ 官方明细查询异常: ...`；可能是当月无记录、网络/接口暂不可用或 Token 身份问题；不影响签到/领取；可重跑一次确认。

**Q：每周点赞为什么显示“已尝试，进度暂未更新”？**
- 广场没有可点帖子、点了但任务进度未刷新、或任务改名；脚本会在下一次运行继续尝试；可在 App 里手动点一次确认任务名称。

**Q：Actions 时间不准/少跑？**
- GitHub schedule 高负载会延迟/丢弃，属平台限制；三个时窗是候选，漏一次不影响次日补领；要更可控请本地 `--cron`。

**Q：公开仓库 60 天没跑？**
- 公开仓库 60 天无提交，schedule 会被停用并邮件提醒；到 Actions 页点 **Enable workflow**。

---

## 十二、项目结构

```text
.
├─ .github/workflows/checkin.yml   # Actions：三时窗定时 + 手动触发
├─ .github/workflows/discover.yml  # Actions：只读探测（手动触发，不领取/不发帖）
├─ src/
│  ├─ checkin.py                   # 主脚本：签到/步数/阅读/点赞/领取/极值极分/推送
│  ├─ login.py                     # 手机号+验证码登录，自动写入 GitHub Secret（按尾号）
│  ├─ github_sync.py               # GitHub 凭据读取、加密写 Secret、自动建仓推送
│  ├─ sync_github.py               # 已有 Token 按尾号补写/重试/校验
│  └─ discover.py                  # 只读探测：任务列表/极值极分明细/活动候选接口
├─ config.example.json             # 本地配置模板（复制为 config.json）
├─ zeekr.conf.example              # OpenWrt/本地 conf 模板
├─ install_openwrt.sh              # 上游旧版 OpenWrt 安装脚本（参考）
├─ README.md
└─ .gitignore
```

参考实现与致谢：
- [yixunwl/zeekr-checkin-panel](https://github.com/yixunwl/zeekr-checkin-panel)（登录链路、身份同源、官方账本、调度思路）
- [m20104600/zeekr-checkin](https://github.com/m20104600/zeekr-checkin)（领取/重试/官方月度统计）
- [trah01/Accnotify](https://github.com/trah01/Accnotify)（安卓版 Bark）

---

## 免责声明

1. 本项目仅供 Python 编程技术交流、接口自动化研究与车主自用，严禁用于商业牟利、代签代挂、批量养号或任何违规非法用途。
2. 自动化调用可能触发平台风控，导致签到失败、奖励取消甚至账号受限；使用本项目造成的任何权益变动、接口限制或相关风险，由使用者自行承担。
3. 接口非官方公开 API，随时可能变更；项目不承诺任何签到/领取结果。
