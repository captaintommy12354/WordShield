# 词盾 WordShield v1.13.4 上线前全量代码审计

审计范围：`src/`（main_v13.py、models/、services/、ui/、translations/）、`main_v13.spec`、`tools/` 自测套件。
审计日期：2026-09-24。所有行号均来自本次实际读码，未标注行号的条目已明确写"存疑"。

---

## 一、总评

**结论：不能按现状上线。**

功能性完成度确实高（去重规则、同步墓碑、双语、授权验签的数学实现都是对的），但存在 **5 个 P0**：
退出后进程不退出、密码/登录信息会被抓进库、用户数据库默认放在安装目录（升级即丢）、
大列表下每次捕获触发 42 秒级卡顿、付费授权文件会被软件自己删掉。
其中前 4 个属于"用户第一天就会撞上"或"会毁掉付费口碑"的问题。

**上线前必须修完 P0（5 项）+ P1 中的 6、9、12、13、14、15（共 11 项）**。其余 P1 可在 1.13.5 修。

> 本次审计有 2 项是实测复现，不是读码推断：
> 1. 退出后事件循环继续跑（`app.setQuitOnLastWindowClosed(False)` + 无 `quit()`），已用 PyQt6 offscreen 实测确认。
> 2. 5000 条记录时 `load_data()` 耗时 **42.41 秒**，已在同环境实测确认（O(N²) 源自 `itemChanged` 全表扫描回调）。

---

## 二、问题清单

| 编号 | 维度 | 级别 | 文件:行 | 问题描述 | 影响 | 建议修法 |
|---|---|---|---|---|---|---|
| P0-1 | 健壮性 | P0阻断 | `ui/main_window.py:1269-1283`（`_on_exit`）、`ui/main_window.py:1350-1368`、`main_v13.py:225` | 点"退出"只 `self.close()`，全局无 `app.quit()`；而 `setQuitOnLastWindowClosed(False)` 关掉了最后窗口退出 | 窗口消失但进程常驻、键盘钩子仍在、SQLite 句柄未关；再次双击因互斥体被僵尸实例占用而"点了没反应"；关机时可能挂住 | `_on_exit` 末尾 `QApplication.instance().quit()`；或在 `closeEvent` 的 `_force_quit` 分支里调 `quit()` |
| P0-2 | 安全/隐私 | P0阻断 | `services/active_capture.py:498-546`（`_handle_key`）、`169-203`（`_uia_read_focus_text`）、`services/source_manager.py:415-435`（`should_capture`） | 键盘钩子把每个按键拼进 `_buffer`，UIA 直接读焦点控件 Value，**全程没有密码框判定**；浏览器按窗口标题 `'chatgpt.com'`/`'grok'` 等命中白名单 | 在 ChatGPT/Claude 登录页输入的**邮箱与密码**会被原样写进 prompts.db 明文库；开了 VIP「捕获所有应用」后等于一台系统级 keylogger | ① UIA 读之前判 `IsPassword`（uiautomation 的 `IsPassword` 属性）；② 控件 `ControlType` 为 Edit 且 `IsPassword` 时整段丢弃并清空 buffer；③ 浏览器白名单加"非登录页"判定（标题含 login/sign in/登录 直接跳过）；④ 排除表补 `keepass/bitwarden/1password/mstsc/WindowsTerminal` 等 |
| P0-3 | 数据安全 | P0阻断 | `version.py:18-22`、`version.py:28-36`、`services/app_settings.py:98-102`、`services/app_settings.py:274-275` | 默认数据目录 = 软件安装目录，`prompts.db` 落在 `<安装目录>\_internal\prompts.db`。与本项目自己写在 `app_settings.py:5-6` 的"必须放 APPDATA，onedir 升级会整目录替换"原则**直接冲突** | 用户解压 v1.13.5 覆盖/换目录安装 → 几个月攒的提示词全没了；卸载软件 = 数据一起没 | 默认数据目录改成 `%APPDATA%\WordShield\data\`；首次启动时若安装目录有旧库则自动迁移过来；`_internal` 里不再放任何用户数据 |
| P0-4 | 性能 | P0阻断 | `ui/main_window.py:653`（`itemChanged`→`_refresh_sel_label`）、`761`（`setCheckState` 每条都触发）、`916-927`（`_checked_prompts` 全表扫描）、`894-906`（每次捕获都 `load_data()`） | `load_data()` 逐条 `setCheckState` → 每条触发一次 O(N) 全表扫描 → **O(N²)**；且每次捕获到一条新提示词就完整重载一次 | 实测 5000 条耗时 **42.41 秒**。用户库到几千条后每抓一条卡 40 秒，表现为"软件死了"；这是必然发生的退款点 | `load_data()` 期间 `blockSignals(True)`/`setUpdatesEnabled(False)`；`_refresh_sel_label` 改为增量计数（`itemChanged` 里只 ±1）；列表改分页/懒加载（先 200 条，滚动追加） |
| P0-5 | 安全/付费 | P0阻断 | `services/license.py:276-281`（`_load` 失败即 `_invalidate`）、`286-293`（`os.remove(license.dat)`）、`352-365`（`check_clock`）、`338-344`（`activate` 的 clock_back 分支） | 校验失败就**永久删除** license.dat。触发条件包括：WMI 读不到硬件信息（服务被禁/权限/瞬时失败）、系统时间回拨 >1 小时（CMOS 电池没电、跨时区、手动改时间） | 付费用户被自己的软件锁死：授权码丢了就得重新找作者，用户体验等于"买了盗版"；WMI 抖动是随机事件，一定会发生 | 校验失败**只置失效状态不删文件**；`bad_machine` 与 `bad_sign` 分开处理（签名错才删）；硬件指纹采集加"上次成功指纹"回退：本次读不全时用上次成功的指纹再验一次；时钟回拨改为"警告+降级"而非删文件 |
| P1-1 | 数据安全 | P1 | `models/database.py:671-675`（`_ts`）、`735-744`、services 无时钟校正 | last-write-wins 用本地墙钟时间戳字符串比较，两台设备时钟差几分钟就会系统性出错 | 时钟偏快的那台永远赢：**时钟偏慢那台的新编辑会被对方的旧内容覆盖**（真实丢数据）；"删除"也可能同步不过去 | 改用 Lamport 时钟或 `(counter, wall_clock, device_id)` 元组；至少做一次启动时的偏移估计 |
| P1-2 | 数据安全 | P1 | `models/database.py:782-788`（`toggle_star`）、`790-793`（`update_tags`）、`626-669`（`all_records_for_sync`） | 星标与标签变更**不更新 `updated_at`**；同步导出的是 `prompts.tags` 列，而 UI 改标签写的是 `prompt_tags` 表，两者根本不是一份数据 | 星标/标签永远同步不到另一台设备；`upsert_sync_record` 的 UPDATE（`747-765`）压根没写 `tags` 字段 | 星标/标签变更时 bump `updated_at`；同步以 `prompt_tags` 为准（导出时 GROUP_CONCAT 出来，导入时回写关联表） |
| P1-3 | 隐私 | P1 | `services/sync.py:81-106`（`_write_snapshot`）、`models/database.py:626-669` | 全部提示词（含已删除墓碑）以**明文 JSON** 写到网盘目录 `WordShieldSync/<device>.json` | 用户把最敏感的输入内容明文托管给 OneDrive/坚果云；网盘账号泄露或目录被误共享即全量泄露 | 用本地派生密钥（DPAPI 或口令派生）加密快照；至少对 `content` 字段加密 |
| P1-4 | 数据安全 | P1 | `models/database.py:357-358`、`services/dedupe.py:214`、`286-297`、`ui/main_window.py:896-900` | 去重判定为 `skip_*` 时 `save_prompt` 直接 `return 0`，用户刚敲的完整内容**一个字都不存**，UI 只在状态栏闪一句"已存在" | 规则2b 的"方向 B"（新内容 ≥80% 被旧内容覆盖就丢）和规则3（相似度 0.92）会静默吞掉真实的新提问；没有回收站、没有撤销 | 被"跳过"的内容写入 `rejected` 表或带 `is_deduped` 标记保留 30 天；设置里给"查看被跳过的内容"入口 |
| P1-5 | 数据安全 | P1 | `ui/dialogs.py:553-580`（`_tidy_existing`）、`models/database.py:228-322`（`dedupe_existing`） | "立即整理存量"直接对全库软删除且**无预览、无撤销**；组内两两比对是 O(n²)，4000 条时单次 `decide()` 还要跑 SequenceMatcher | 点一下就不可逆地合并掉一批记录；大数据量下界面长时间假死（只有一个 WaitCursor） | 先出"将要合并 N 对"的预览列表让用户勾选；合并前自动备份 db 文件；放到后台线程 |
| P1-6 | 性能 | P1 | `ui/main_window.py:408-426`（`_sync_now`） | 注释写"后台执行"，实际 `res = _run()` 同步跑在 GUI 线程；`_auto_sync` 每 10 分钟一次 | 上万条时同步期间界面完全卡死，用户以为崩了 | 丢进 QThread 或用 `QTimer` 分片；至少先 `QApplication.processEvents()` |
| P1-7 | 打包部署 | P1 | `main_v13.py:27-35`（`_crash_log`）、`main_v13.spec:113`（`console=False`） | 崩溃日志写到 `dirname(__file__)` = 安装目录 `_internal\词盾_crash.log` | ① 装在 Program Files 时无写权限 → 静默失败，线上崩溃完全无法定位；② 写在安装目录 → 升级即丢 | 日志改到 `%APPDATA%\WordShield\logs\`；启动早期先探测可写性，不可写时降级到 `%TEMP%` |
| P1-8 | 安全/商业 | P1 | `services/builtin_engine.py:22-30`（`_dec`）、`45-49`（`_URL/_KEY/_MODEL`）、`104-128`（配额读写） | API Key 用固定 16 字节 XOR + base64 混淆，密钥就在同一文件里；`ai_usage.json` 是用户可改的明文 JSON | 任何人反编译 5 分钟就能拿到你的 Key 无限刷；配额限制改一个数字就绕过（代码注释自己也承认了） | 关键：内置通道改走你自己的服务端代理（Key 只在服务端）；过渡期至少把配额校验放到服务端。`ai_usage.json` 加 HMAC |
| P1-9 | 安全/授权 | P1 | `services/license.py:110-118`（`collect_hardware`）、`144-159`（`_fingerprints`） | 指纹 = `sha256(cpu|board|bios)`。`Win32_BaseBoard.SerialNumber` 在大量 OEM 机/虚拟机上是空串或 `To Be Filled By O.E.M.`；三项全空时所有机器得到**同一个 main 指纹** | ① 一台机器买的授权码在同类机型上通用（收入漏）；② 反过来，BIOS 升级/换主板/虚拟机克隆会随机失效（误伤） | 指纹改用"可用项加权 + 至少 N 项有效"策略，缺项时用次选（磁盘序列号/MAC/机器 GUID）补齐；签发端存 `alt` 集合做宽松匹配（已有 `loose` 机制，但要保证 alt 非空） |
| P1-10 | 隐私/合规 | P1 | `ui/llm_dialog.py:487-512`（`_run`）、`services/analysis_modes.py:40-71` | 点"运行"就把最多 60 条（或"全部"范围 1000 条）用户提示词原文发给第三方 API，**没有任何二次确认，也没告诉用户会发多少内容** | 用户不知情地把全部提示词（可能含业务敏感内容）上传；一旦被追问"我的数据去哪了"无法交代 | 首次使用弹一次性告知 + 每次"全部/近30天"范围运行时弹确认框，明确显示"将发送 N 条 / 共 X 字 到 <base_url>" |
| P1-11 | 健壮性 | P1 | `ui/main_window.py:1350-1379`（`closeEvent` 非强制分支 `event.ignore()` + `hide()`）、无 `commitDataRequest`/`WM_ENDSESSION` 处理 | 关机/注销时 Windows 发关闭请求，窗口被 `ignore()` 掉 | 可能挂住系统关机（"此应用正在阻止关机"），且关机属于 `closeEvent` 而非 `_on_exit`，SQLite 不会 `close()`，异常断电时有损坏风险 | 接管 `QApplication.commitDataRequest`，会话结束/关机时走强制退出路径（关钩子 + `storage.close()` + `quit()`）|
| P1-12 | 健壮性 | P1 | `services/active_capture.py:549-618`（`_run` 钩子线程）、`498-501`（每次按键 `_refresh_active_app`） | WH_KEYBOARD_LL 是全局低级钩子：回调里做 `psutil.Process().name()`（每次按键开一次进程句柄）+ IME 查询；钩子被系统摘除或线程抛异常后**无看门狗、无重启、界面无任何提示** | 捕获静默失效，用户以为在记录，几周后发现一条都没有；每次按键的 psutil 调用拉高钩子延迟 | 钩子回调里只记录 vkCode，处理逻辑移到轮询线程；加心跳自检（30 秒无按键事件则重装钩子），失效时托盘告警 |
| P1-13 | 商业 | P1 | `services/plans.py:44-54` | PayPal 用已废弃的 `cmd=_xclick`，金额写在 URL query 里（`amount=99.9`），收款账户是个人邮箱 `tommy.liang@163.com` 且硬编码进 exe | 用户复制 URL 改金额即可低价付款；个人邮箱收商业款有封号风险且被写进二进制可被滥用 | 换 PayPal 托管按钮（hosted_button_id，金额在 PayPal 侧锁定）或走 Stripe/微信商户；邮箱不要硬编码，改为服务端下发 |
| P1-14 | 数据安全 | P1 | `services/capture_worker.py:34-41` | 超过 `max_chars`（默认 2000）直接 `text[:max_chars]` 截断保存，UI 仍提示"已捕获" | 长提示词被静默砍掉尾巴，用户以为存全了 | 截断时 UI 明确提示"已截断保存（原 X 字）"；或允许设置上限更大并提示 |
| P1-15 | 安全 | P1 | `services/llm_client.py:24`（`CONFIG_PATH = os.path.join(_BASE, 'llm_config.json')`）、`version.py:21` | 用户自填的 API Key 以明文 JSON 存在**安装目录**（`_BASE` = `dirname(sys.executable)`） | 升级即丢（用户要重填 Key）；明文落盘；装在受保护目录时保存静默失败（无提示即"保存成功"） | 移到 `%APPDATA%\WordShield\llm_config.json`；用 DPAPI（`CryptProtectData`）加密 api_key；`save()` 失败要弹错 |
| P1-16 | 健壮性 | P1 | `ui/main_window.py:318`（`LicenseManager()`）、`1133`（`get_manager()`）、`services/license.py:417-424` | 主窗口自建一个 `LicenseManager`，升级弹窗又换成全局 `get_manager()`，两个实例并存 | 激活后 `self.license` 指向的对象可能不是刚写入的那个，出现"激活成功但界面还是免费版" | 全程只用 `get_manager()`，激活后调用一次 reload |
| P1-17 | 打包部署 | P1 | `main_v13.spec:103-120`（`icon=None`）、无签名步骤 | exe 没有图标、没有代码签名 | 发布后用户下载会遇到 SmartScreen"Windows 已保护你的电脑"，付费转化率直接受损；任务管理器里显示默认图标 | 加 `.ico`；买 OV 代码签名证书（或至少在下载页给 SHA256 校验值 + 明确的安装指引） |

### P2（可延后，列表）

| 编号 | 维度 | 文件:行 | 问题 |
|---|---|---|---|
| P2-1 | 架构 | `ui/main_window.py` 全文件 1379 行 | 上帝类：同时负责 UI 构建、绘制委托、数据加载、去重策略、同步调度、授权门禁、托盘、Win32 窗口操作。建议拆出 `PromptListModel`、`SyncController`、`TrayController` |
| P2-2 | 架构 | `src/config.py` 全文件 | 遗留的 `Config` 类（默认路径 `APPDATA/WordShield/config.json`），与 `AppSettings` 完全重叠，无人引用。删掉，避免后来者误用 |
| P2-3 | 逻辑 | `models/database.py:305-316` | `dedupe_existing` 注释写"时间保留短的"，实际只给**被删除的短记录**设了 `created_at`，长记录（保留下来的那条）时间没变。注释与实现不符 |
| P2-4 | 性能 | `models/database.py:195-226` | `_dedupe` 只比对最近 500 条（`dedupe_scope_limit`），库大了之后去重形同虚设 |
| P2-5 | 性能 | `services/active_capture.py:498-501` | 每个按键都 `psutil.Process(pid).name()`，一次进程打开+查询，高频输入下有开销（与 P1-12 同源） |
| P2-6 | 性能/体积 | `main_v13.spec:81-85` | `collect_all('PyQt6')` 把整个 Qt（含 uic/lupdate）拖进包，`_internal` 里还带上了 numpy。产物体积虚高 |
| P2-7 | 数据安全 | `services/sync.py:81-106` | 墓碑永不清理，快照文件随删除量单调增长，长期同步的库会越来越大 |
| P2-8 | 隐私 | `services/source_manager.py:95-153` | 排除表只有办公+聊天，没覆盖密码管理器（keepass/bitwarden/1password）、远程桌面（mstsc）、终端（WindowsTerminal/powershell）、网银客户端 |
| P2-9 | 健壮性 | `services/source_manager.py:156-174` | 浏览器 AI 判定用标题子串，`'grok'`、`'kimi'` 这类短词极易误命中（任意含该词的页面都被当成 AI 站） |
| P2-10 | 健壮性 | `ui/llm_dialog.py:543-550` | `_safe_kill_workers` 用 `QThread.terminate()` 强杀正在 `urlopen` 的线程，极端情况会留下 GIL/句柄问题 |
| P2-11 | 体验 | `ui/llm_dialog.py:458-474` | 内置引擎"测试连接"也消耗一次每日配额 |
| P2-12 | 部署 | — | 没有卸载程序、没有版本检查/更新通道；`prompts.db`、注册表自启项、APPDATA 配置在卸载后全部残留（存疑：未见任何卸载脚本，如有请忽略） |
| P2-13 | 健壮性 | `ui/dialogs.py:667`、`src/ui/main_window.py:1038` | 多处 `os.startfile` / 文件写盘无异常提示（如导出失败静默） |

---

## 三、P0 展开说明

### P0-1 退出后进程不退出（已实测复现）

**证据**
- `main_v13.py:225`：`app.setQuitOnLastWindowClosed(False)`
- `ui/main_window.py:1269-1283`：`_on_exit` 最后一行是 `self.close()`，全程没有 `quit()`
- `ui/main_window.py:1350-1368`：`closeEvent` 在 `_force_quit=True` 时停线程、关库、`event.accept()`，但**没有触发应用退出**
- 全仓库 grep `quit(` / `aboutToQuit` / `lastWindowClosed`：`src/` 下除 `dist_*` 里的 PyQt6 自带脚本外，**零命中**

**复现**（本机 PyQt6 offscreen 实测）
```
app.setQuitOnLastWindowClosed(False); w.show(); w.close()
→ 关闭后 QTimer 继续触发，exec() 不返回
输出：TIMER FIRED AFTER CLOSE -> event loop still running
```

**为什么必然发生**：`setQuitOnLastWindowClosed(False)` 唯一的作用就是关闭"最后窗口即退出"这条路径，而代码里没有任何地方补上替代的退出调用。

**用户侧表现**
1. 托盘点"退出" → 窗口消失、托盘图标消失 → 打开任务管理器，`词盾_v1.13.4.exe` 还在，键盘钩子还挂着，prompts.db 句柄没关。
2. 再双击 exe → `main_v13.py:57` 判定 `ERROR_ALREADY_EXISTS` → `_activate_existing_window()` → `sys.exit(0)` → 用户看到"双击了什么都没有"。
3. 系统关机时这个无窗口进程不会响应关闭，可能触发"此应用阻止关机"。

**修法**：`_on_exit` 末尾 `QApplication.instance().quit()`（或 `qApp.quit()`）。同时建议把 `main_v13.py:225` 保留（托盘最小化需要），但退出路径必须显式 quit。

---

### P0-2 密码与登录信息会被抓进数据库

**证据**
- `services/active_capture.py:544-546`：
  ```python
  ch = _vk_to_char(vk, scan)
  if ch and ch.isprintable():
      self._append(ch)
  ```
  这是键盘钩子重建路径，**没有任何"当前控件是不是密码框"的判断**。
- `services/active_capture.py:186-194`：UIA 路径 `ctrl = auto.GetFocusedControl()` → `ctrl.GetValuePattern().Value`，同样不查 `IsPassword`。
- `services/source_manager.py:415-435`：`should_capture` 只判进程名 + 浏览器窗口标题子串；命中即全量捕获。
- `services/source_manager.py:427-433`：开了 VIP「捕获所有应用」后，除办公/聊天外的**所有进程**都抓（密码管理器、远程桌面、终端、网银客户端都在内）。

**两个具体触发路径**
1. **浏览器路径（免费用户也会中）**：`is_ai_app` 对 `chrome.exe` 用窗口标题匹配 `'chatgpt.com'`/`'claude.ai'` 等。打开 ChatGPT 登录页时标题通常含 "ChatGPT" / "Login - ChatGPT" → **命中白名单** → 输入的邮箱与密码被逐键拼进 `_buffer`，超过 30 字即入库。
2. **VIP 全应用路径**：开了「捕获所有应用」后，在 Bitwarden/1Password 主界面、远程桌面窗口、网银客户端里的输入全都会被抓。

**为什么严重**：prompts.db 是**明文 SQLite**，无任何加密（全仓库无 encrypt/AES/Cipher 命中）。密码一旦入库，会：明文落盘 → 明文出现在同步快照 JSON（`sync.py:88-98`）→ 被上传到网盘 → 可能在 AI 解读时（"全部"范围）被发给第三方模型。

**修法**：见问题清单 P0-2 建议列。最低限度三条：UIA 判 `IsPassword`；键盘路径在检测到 `IsPassword` 或控件 `AutomationId/Name` 含 pass/pwd 时整段丢弃；浏览器白名单加"登录页排除"。另外强烈建议在 `EXCLUDED_*` 里补上密码管理器与远程桌面。

---

### P0-3 用户数据默认放在安装目录，升级即丢

**证据**
- `services/app_settings.py:98-102`：`default_data_dir()` 返回 `os.path.dirname(version.resource_path('prompts.db'))`
- `version.py:18-22`：`_base_dir()` 在 frozen 时返回 `os.path.dirname(sys.executable)` = 安装目录
- `version.py:28-36`：`resource_path` 返回 `<安装目录>\_internal\prompts.db`
- `services/app_settings.py:274-275`：`db_path()` = `data_dir()/prompts.db`

**矛盾点**：同一个文件 `app_settings.py:5-6` 的注释写着"**必须放 APPDATA**：onedir 部署升级会整目录替换安装目录，放安装目录里的配置会在用户升级软件时被抹掉"。这条原则被正确应用到了 `app_settings.json`、`license.dat`、`source_settings.json`，**唯独用户数据 prompts.db 违反了它**。`ui/main_window.py:429-438` 的注释也写反了（"打包后必须在 _internal，否则用户已捕获的提示词会丢"）。

**触发**：用户拿到 v1.13.5 压缩包，解压到 `D:\WordShield`（覆盖）或解压到新目录 → 旧 `_internal\prompts.db` 被替换/不在新路径 → 打开是空库。没有任何自动迁移（`_migrate_data_dir` 只在用户**手动**改设置目录时才跑，`ui/main_window.py:881`）。

**修法**：默认目录改 `%APPDATA%\WordShield\data\`；启动时检测安装目录旧库，存在且 APPDATA 无库则自动复制迁移并提示用户。

---

### P0-4 大列表下每次捕获都触发 42 秒卡顿（已实测复现）

**证据链**
1. `ui/main_window.py:653`：`self.prompt_list.itemChanged.connect(self._refresh_sel_label)`
2. `ui/main_window.py:761`：`load_data()` 里对每条记录 `item.setCheckState(Qt.CheckState.Unchecked)` → **每条都触发一次 `itemChanged`**
3. `ui/main_window.py:918-927`：`_checked_prompts()` 从 0 到 `count()` 全表遍历
4. 于是 `load_data()` 是 O(N²)
5. `ui/main_window.py:894-906`：`_on_capture` 每捕获一条就 `load_data()` + `refresh_sources()`

**实测**（本机 PyQt6，5000 条、每条约 224 字的中文内容，完全复刻 `load_data` 的 addItem + setCheckState + itemChanged 回调）：
```
addItem+setCheckState 5000 条耗时 42.41s
```
（同环境下 PromptDelegate 的换行计算只占 ~0.1s，可忽略；瓶颈 100% 在 itemChanged 的全表扫描。）

**用户侧表现**：库到 3000~5000 条时，每在 ChatGPT 里打完一段话，词盾就冻结几十秒。用户判断是"软件崩了"，直接卸载/退款。而 5000 条恰恰是重度用户几个月就能达到的量，且 `DEFAULT_LIMIT = 5000`（`models/database.py:41`）意味着这是设计上限，不是异常情况。

**修法**：
- `load_data()` 开头 `self.prompt_list.blockSignals(True)`，结束再放开，并 `setUpdatesEnabled(False)`；
- `_refresh_sel_label` 改成维护一个 `self._checked_count` 计数器，`itemChanged` 里只 ±1；
- 列表分页（首屏 200 条，滚动到底追加），`load_data` 只在筛选条件变化时全量重建。

---

### P0-5 付费授权文件会被软件自己删掉

**证据**
- `services/license.py:276-281`：
  ```python
  try:
      self._data = parse_license(code)
  except LicenseError as e:
      self._data = None
      self._error = str(e)
      self._invalidate(reason=e.code)   # ← 直接删文件
  ```
- `services/license.py:286-293`：`_invalidate` 里 `os.remove(_license_path())`
- `services/license.py:352-365`：`check_clock()` 检测到 `now < prev - 3600` → `_invalidate('clock_back')`（同样删文件），而 `check_clock()` 在 `ui/main_window.py:318-322` **每次启动都跑**
- `services/license.py:338-344`：`activate()` 时的 clock_back 分支也是 `os.remove`

而 `parse_license` 抛 `LicenseError` 的原因包含 `bad_machine`（`services/license.py:231-236`），它的判据是 `collect_hardware()`（`110-118`，走 WMI）的结果。

**两种真实触发**
1. **WMI 抖动**：`Win32_Processor.ProcessorId` / `Win32_BaseBoard.SerialNumber` / `Win32_BIOS.SerialNumber` 任一项读不到（WMI 服务未启动、权限受限、虚拟机、某些 OEM 机返回空），`main` 指纹就变了 → `bad_machine` → license.dat 被删。这是一次性、不可逆的。
2. **系统时间回拨 >1 小时**：CMOS 电池没电、跨时区出差、用户手动改时间、双系统时间不同步 —— 全部会触发。`check_clock` 每次启动都跑，所以只要开机时时间不对一次，授权就没了。

**为什么是 P0**：这不是"功能不可用"，是**销毁用户的付费凭证**。用户花钱买了终身版，某天开机发现变成免费版，且授权码很可能已经找不到了。对一个刚要收费的产品，这直接摧毁口碑，且退款压力全在你身上。RSA 验签本身实现是对的（`rsa_verify` 的 PKCS#1 v1.5 全量 EM 比较 + 常数时间比较，无 Bleichenbacher 类绕过），问题纯粹在"失败后的处置策略"。

**修法**：见清单 P0-5。核心三条：失败只置状态不删文件；只有签名错误才删；硬件指纹做"上次成功"回退。

---

## 四、测试盲区

自测 519 项全绿（`tools/_regress_out.txt`），但看 `tools/` 各套件的 import 就能看出分布：

| 模块 | 覆盖 | 说明 |
|---|---|---|
| `models/database.py` | 有 | 各版本套件都测，最充分 |
| `services/dedupe.py` | 有 | test_v1131 覆盖 |
| `services/sync.py` | 有 | test_v129 有基础用例 |
| `services/license.py` | 部分 | verify_v127 / test_v127 有，但**不覆盖失败处置** |
| `services/i18n.py` | 有 | 键一致性 |
| `services/app_settings.py` / `plans.py` / `analysis_modes.py` | 有 | test_v1132 |
| `ui/*` 对话框 | 有 | test_ui / test_v1130 有构造级冒烟 |
| **`services/active_capture.py`** | **无** | 键盘钩子、IME、UIA 三条捕获路径完全裸奔，P0-2 就在这里 |
| **`main_v13.py`** | **无** | 单实例互斥体、QLocalServer 唤醒、退出路径全无测试，P0-1 就在这里 |
| **退出/关闭路径** | **无** | `closeEvent` / `_on_exit` 无任何断言，P0-1 因此漏网 |
| **大数据量性能** | **无** | 全部用例都是几十条级别，P0-4 因此漏网 |
| **同步冲突场景** | **无** | 时钟偏差、同秒写入、墓碑复活、断网半截文件，一条都没测 |
| **license 失败处置** | **无** | 没有"WMI 返回空 → license.dat 是否被删"的用例，P0-5 因此漏网 |
| **打包产物冒烟** | **无** | `console=False` 下 excepthook 是否生效、`resource_path` 在 onedir 下是否正确、`_crash_log` 是否有写权限，均无验证 |
| **`services/autostart.py`** | **无** | 注册表读写未测（升级后路径重写是它的核心职责） |
| **`services/builtin_engine.py`** | **无** | 解密还原、配额边界未测 |
| **`ui/main_window.py` 的 `PromptDelegate`** | **无** | 自定义绘制委托的渲染与尺寸计算未测 |

**结论**：519 项集中在"纯函数 + 小数据 + 对话框能构造出来"，而这次 5 个 P0 里有 4 个落在盲区里（捕获、退出、大数据量、授权失败处置）。建议补两组：
1. **进程级冒烟**：起 QApplication → 构造 MainWindow → 调 `_on_exit()` → 断言 `QApplication.instance()` 在 1 秒内退出事件循环。
2. **5000 条性能回归**：固定断言 `load_data()` < 1.5s。

---

## 五、我认为被低估的风险（3 条）

### 1. 键盘钩子 = 事实上的 keylogger，杀软误报会让你"根本发不出去"
`WH_KEYBOARD_LL` 全局低级钩子 + `imm32` 读输入法组合串，这是几乎所有杀毒软件/EDR 的行为特征签名。Windows Defender 与 360/火绒对"安装全局键盘钩子且无签名的 exe"高概率报毒或静默拦截。这不是"可能"，是这类产品的头号分发杀手——用户下载后打不开，一句解释都没有。**建议**：① 尽快上代码签名（P1-17）；② 优先把 UIA 做成唯一主路径、键盘钩子降级为可选（在设置里默认关闭，UIA 抓不到时才让用户手动开），能显著降低风险面；③ 在官网和帮助里明确写清"为什么需要键盘钩子 + 不抓密码（修完 P0-2 才敢这么写）"。

### 2. 性能悬崖不是"有点卡"，是产品不可用 —— 而它会精确地砸在你的付费用户身上
P0-4 实测 42 秒。注意它的触发规律：**免费用户体验不到（库小），重度用户体验最狠（库大）**。而这批重度用户正是你最想转化/最不该得罪的人。他们会得出"付费前还不如免费版流畅"的结论。性能问题在功能测试里永远测不出来（519 项全绿），只能靠压测。建议把"5000 条下 load_data < 1.5s"写成硬性回归门槛。

### 3. 授权体系把"失败处置"做反了：安全强度很高，容错为零
RSA-2048 + 硬件绑定 + 时钟回拨检测这套设计本身是对的，验签代码也写对了。但**所有失败路径都选择了"永久删除凭证"这个最严厉的动作**，而触发条件（WMI 读不到、时钟偏差）是用户环境里随机、常见、且用户无法理解的事情。安全系统的铁律是"宁可放行一次，不可误伤一次"——你现在是反过来的。付费产品里，误伤一个真用户的代价（退款 + 差评 + 找作者重新发码的人力）远高于放过一个盗版用户。这一条请优先于任何新功能。

---

## 六、修完后建议的最小验证清单

- [ ] 托盘退出 → 任务管理器里进程确实消失（P0-1）
- [ ] 在 ChatGPT 登录页输入 `test@x.com` + 32 位密码 → prompts.db 里查不到（P0-2）
- [ ] 装 v1.13.4 抓 10 条 → 覆盖安装 v1.13.5 → 10 条还在（P0-3）
- [ ] 造 5000 条 → 敲一段话触发捕获 → 界面卡顿 < 1.5s（P0-4）
- [ ] 激活授权 → 手动把系统时间调回 3 小时 → 重启 → 授权仍在（顶多提示，不删文件）（P0-5）
- [ ] 两台机器时钟差 10 分钟 → 两边各编辑一条 → 同步后两边都保留各自最新内容（P1-1）
