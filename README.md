# Zeekr Daily Checkin (极氪日常权益助手)

专为极氪车主打造的轻量自动化日常任务工具。每日全自动完成签到、阅读任务与权益收集，支持早中晚随机时段波动打卡及 iOS Bark 实时推送。

---

## 一、 功能亮点

- **全自动日常任务**：每日签到 → 步数上报（完成「步行3000步」）→ 阅读文章 → 每周点赞帖子 → 一键领取全部待领权益（能量球 → 极值 → 碎片 → 七日连签奖励）。
- **Token 健康检查**：剩余不足 7 天时 Bark 提醒；Token 过期或失效（401/403、`000009 登录已失效`）时直接以非零退出（Actions 红叉）并推送告警，不再静默显示绿勾。
- **极值 / 极分分开统计**：官方月度明细分别查询两套独立账本——**极值（KR）**（活跃 / 盲盒 / 其他）与**极分**（碎片 / 生日 / 锦鲤 / 其他），在 Bark 里分行显示，不再合并成「极值积分」。
- **拟人化防风控调度**：
  - **GitHub Actions 模式**：三时窗触发后随机等待 20~180 秒才开始；各任务按「打开页面 → 浏览 → 停留 → 操作」的节奏串行执行并随机停顿（阅读文章停留 25~70 秒、逐个领取间隔 2~6 秒、补领轮等待 75~165 秒等），更接近真人操作；可用 `PACE=fast/off` 调整。
  - **本地 `--cron` 模式**：早（07:30~08:00）、中（12:00~12:30）、晚（19:30~20:00）三时段按概率随机挑选；选中后在 30 分钟窗口内随机延时（15~1785 秒）触发；当日成功一次后锁定，其余时段静默退出。
- **免手动配置**：自动从 JWT 动态解析用户 ID、昵称和车标头像，自动生成合法设备指纹。
- **Bark 实时推送（iOS / 安卓）**：支持 iOS Bark 与安卓 Accnotify（安卓版 Bark）；打卡完成即时推送，并自动按仓库尾号在标题/分组上区分账号（见下文「推送消息怎么区分」）。
- **零依赖与多环境支持**：纯 Python 3 标准库打造，完美支持 **GitHub Actions（免费云端、零服务器）**、**OpenWrt 软路由** 及 **Linux/本地** 运行。

---

## 二、 凭证获取指引 (3分钟快速完成)

### 1. 抓取极氪 Token (Authorization)
> [!TIP]
> **避开干扰请求的核心技巧**：极氪 App 启动时会产生大量图片与监控请求。在抓包工具中**直接全局搜索关键词 `Bearer`**，能秒级定位到核心凭证！

1. 手机连接 Wi-Fi，打开抓包软件（iOS 推荐使用 **Stream**，Android 推荐使用 **Reqable**）。
2. 在抓包工具中开启抓包并信任 HTTPS 证书。
3. 打开手机上的 **极氪 App**，进入【我的】或【社区】页面下拉刷新。
4. 回到抓包软件停止抓包，在历史请求列表中点击搜索，输入关键词：`Bearer`。
5. 点开搜索到的任意一个请求，查看 **请求头 (Request Headers)**。
6. 找到 `Authorization` 字段，完整复制其内容（格式为 `Bearer eyJhbGciOi...` 这一长串）。

### 1.5 免抓包方式：手机号 + 短信验证码登录（自动写入 GitHub Secret）

不想抓包、也不想手动复制 Token 的话，直接跑 `src/login.py`（需要本机 Python 3 + 已登录 GitHub 的 git 凭据）：

```sh
python3 src/login.py --suffix 1            # 写入 7cjfire/zeekr-daily-checkin-1
python3 src/login.py --suffix 2689 --run   # 写入 -2689，并顺手触发一次 Actions 运行
```

流程：输入手机号 → 输入极氪短信验证码 → 自动登录拿到 Token → **自动写入 `zeekr-daily-checkin-<尾号>` 仓库的 Secret `ZEEKR_TOKEN`**（可选 `--bark-key` 一并写 `BARK_KEY`）→ 触发或等待定时运行。

- **按尾号放置**：仓库名为 `<你的GitHub账号>/zeekr-daily-checkin-<尾号>`；不传 `--suffix` 时会提示输入（直接回车用手机尾号 4 位）。
- **目标仓库不存在时自动创建**：在账号下新建同名仓库并把当前本地代码推上去（GitHub 不允许把自己账号的仓库再 fork 回同一账号，所以是内容一致的独立副本，不是 fork 关系）。
- **GitHub 凭据**：优先环境变量 `GH_TOKEN`，否则自动读取 Windows 凭据管理器（即平时 `git push` 的登录态）；没有再读 `~/.git-credentials` / `gh` 配置。
- **Token 备份**：登录成功后先临时写到仓库目录 `.zeekr_token_<尾号>.txt`（已 gitignore），写入成功自动删除；失败时保留并提示路径，可用 `src/sync_github.py` 重试。
- 其他参数：`--bark-key`（写 BARK_KEY）、`--run`（写完后触发 Actions）、`--show-token`（仍显示完整 Token）、`--no-github`（只本地取 Token）、`--out token.txt`（另存文件）。
- 已有 Token 想单独同步：`python3 src/sync_github.py --suffix 1 --token-file .zeekr_token_1.txt`（也可交互粘贴；默认先调只读接口校验 Token 有效）。
- 登录走极氪**微信小程序身份**（`toc_mini_zeekrlife`），与 App 并存，不会把手机上的极氪 App 顶下线；Token 有效期约 1 年，`checkin.py` 会自动识别签发平台并切换请求头。

> ⚠️ Token 相当于账号密码，请勿发到群聊、截图或提交到 Git；自动化产生的 `.zeekr_token_*` 临时文件已加入 `.gitignore`。

### 2. 配置 Bark 推送（iOS / 安卓）

**iOS 用户（官方 Bark，默认模式）**
1. 在 iPhone App Store 下载安装 **Bark**（免费无广告）；
2. 打开 Bark，首页会显示专属链接（如 `https://api.day.app/YOUR_KEY/`）；
3. 复制 `YOUR_KEY` 填进仓库 Secret `BARK_KEY` 即可，无需设置 `BARK_MODE`。

**安卓用户（Accnotify，安卓版 Bark）** — 官方 Bark 只有 iOS，安卓需要用开源兼容实现 [Accnotify](https://github.com/trah01/Accnotify)：
1. 从 [Accnotify Releases](https://github.com/trah01/Accnotify/releases) 下载 APK 安装（Android 8+），按 App 指引开启权限；
2. 首页复制 **Push 链接**（形如 `https://an.trah.cn/push/你的设备密钥`）；
3. 仓库 **Variables** 新增：`BARK_MODE=accnotify`、`BARK_SERVER=https://an.trah.cn`（自建服务器则填自己的地址）；
4. 仓库 **Secret** `BARK_KEY` 填 Push 链接里的**设备密钥**（把整条链接粘进去也会自动提取 key）。

> Accnotify 支持分组；`group` 为 `important` / `work` / `life` 时对应重要提醒 / 工作 / 生活通知渠道，其他自定义分组名作为普通分组。

**推送消息怎么区分（多账号/两人共用一个设备时）**
- 每个仓库各自配自己的 `BARK_KEY` 时，推送各发各的手机，天然不混；
- 若共用同一个 `BARK_KEY`，脚本会自动按仓库尾号区分：
  - 标题：`🚗 极氪日常任务已完成 · 2689`（`-1` 仓库为 `· 1`）；
  - 分组：`极氪-2689` / `极氪-1`；主仓库或本地运行则用账号昵称 / `极氪`；
  - 正文始终带 `👤 账号: 昵称`；
- 想自定义：Variables 里设 `BARK_TAG`（替换标题后缀/标签，如 `爸爸`）和 `BARK_GROUP`（替换分组，如 `家庭`）。

---

## 三、 快速部署方式

### 方式 A：GitHub Actions 云端全自动 (推荐：零成本、免服务器)

车友无需任何软路由或云服务器，直接借助 GitHub 免费云端每日定时执行：

1. **Fork 本仓库** 到你个人的 GitHub 账号。
2. 进入你 Fork 后的仓库页面，点击 **Settings -> Secrets and variables -> Actions**。
3. 点击 **New repository secret**，添加以下两项配置：
   - `ZEEKR_TOKEN`：填入抓包获取的完整 Token（包含 `Bearer ` 前缀）。
   - `BARK_KEY`：填入你的 Bark 专属 Key（可选，不填则不推 Bark）。
   - （可选）在 **Variables**（同一页面切到 Variables 页签）添加 `STEPS` 控制步数上报：不设置=随机 5000~15000；可填固定值（如 `9000`）、区间（如 `5000-15000`）或 `off`。
   - （可选）添加 `PACE` 控制拟人节奏：不设置=`human`（默认拟人节奏，含启动等待整轮约 3~9 分钟）；`fast`（快速，适合调试）；`off`（不等待）。
   - （可选）安卓推送：Variables 添加 `BARK_MODE=accnotify`、`BARK_SERVER=https://an.trah.cn`；消息区分可加 `BARK_TAG` / `BARK_GROUP`（见上文「推送消息怎么区分」）。
4. 点击仓库上方的 **Actions** 标签，点击 `I understand my workflows, go ahead and enable them` 启用工作流。
5. （可选测试）在 Actions 列表中选择 `极氪每日日常任务`，点击右侧的 `Run workflow` 手动测试一次，手机即可收到推送。

---

### 方式 B：OpenWrt 软路由一键安装

适合家中拥有 24 小时在线软路由或 Linux 掌柜：

1. 通过 SSH 登录你的 OpenWrt 软路由后台。
2. 执行以下一键部署脚本：
   ```sh
   curl -sSL https://raw.githubusercontent.com/Zer0xPoint/zeekr-daily-checkin/main/install_openwrt.sh | sh
   ```
3. 按照终端屏幕提示粘贴你的 Token 与 BarkKey。脚本将自动完成环境检测、文件部署（权限 600 安全加锁）以及 Crontab 早中晚三时段调度注入。

---

### 方式 C：本地或服务器直接运行

1. 克隆本仓库：
   ```sh
   git clone https://github.com/Zer0xPoint/zeekr-daily-checkin.git
   cd zeekr-daily-checkin
   ```
2. 复制配置模板并填入信息：
   ```sh
   cp config.example.json config.json
   ```
3. 执行打卡：
   ```sh
   python3 src/checkin.py
   ```

---

## 四、 常见问题 (FAQ)

- **Q: Token 有效期有多久？**
  - A: 极氪 App 的 JWT Token 具有较长的生命周期。只要你不在手机 App 内部主动点击“退出登录”，通常可稳定运行数月至一年。如果 Token 自然过期，Bark 将推送失效预警，重新抓包替换即可。
- **Q: 为什么每天收到推送的时间都不一样？**
  - A: 这是内置的防风控算法。脚本会在早、中、晚三个合理的生活作息时段中随机选择，并在对应时段内随机等待 0~30 分钟再发包，模拟真实人工打卡操作。

---

## 免责声明

1. 本项目仅供 Python 编程技术交流、接口自动化研究与车主自用，严禁用于商业牟利或违规非法用途。
2. 使用本项目造成的任何权益变动、接口限制或相关风险，由使用者自行承担。
