# QQ 等级加速自动化（qq_level）

> 【标注】本文使用 `【标签】` 标注每类信息：`【简介】`、`【特性】`、`【目录】`、`【准备】`、`【运行】`、`【配置】`、`【任务】`、`【扩展】`、`【隐私】`、`【产出】`、`【注意】`、`【免责】`。

---

## 【简介】

一个独立的 Python 自动化项目：在 Android 手机上自动进入 QQ「额外活跃」任务列表，逐个完成已启用的免费任务，完成后回到等级页触发等级加速。

项目特点：
- 【简介】任务逻辑完全解耦：每个任务一个独立 py 文件，主入口只负责调度。
- 【简介】任务状态集中管理：全部任务登记在 `tasks/catalog.py` 的 `TASK_SPECS`，通过 `enabled` 控制是否执行。
- 【简介】支持多账号轮换：默认关闭，启用后按顺序切换账号并重复执行任务。
- 【简介】隐私优先：代码中不写入任何个人昵称、QQ 号等敏感信息。

> 【注意】本项目为学习/研究用途的自动化脚本，使用时请遵守相关平台的服务条款。

---

## 【特性】

- 【特性】状态机导航：启动 QQ → 头像 → 资料卡 → 等级页 → 额外活跃，全程 OCR + 控件定位。
- 【特性】动态等待：根据页面倒计时和文字变化决定等待时长，避免固定 sleep。
- 【特性】任务隔离：单个任务失败不影响其他任务，未知状态延后重试。
- 【特性】完成态识别：统一识别「已完成」「已领取」「已获得」，避免重复执行。
- 【特性】广告/漫剧区分：广告用「后可获得奖励」，漫剧用「后奖励」，互不混淆。
- 【特性】多账号切换：个人页 → 设置 → 账号与安全 → 账号管理 → 切换，异常即退出。

---

## 【目录】

```
qq_level/                          # 项目根目录（本 README 所在目录）
├── README.md                      # 本文档
├── .gitignore                     # 排除 runtime 隐私数据与缓存
├── __init__.py                    # 包入口（空）
├── paths.py                       # 独立路径解析（runtime 指向本项目目录）
├── runner.py                      # 唯一主入口：状态机 + 调度 + 多账号循环
├── account_switcher.py            # 多账号切换模块
└── tasks/                         # 任务包
    ├── __init__.py                # 导出 TaskRuntime / TASK_SPECS / get_executor
    ├── catalog.py                 # 【核心】24 个任务目录，统一管理任务状态
    ├── registry.py                # 执行器注册表，合并目录与模块元数据
    ├── base.py                    # TaskRuntime 共享运行时能力
    ├── daily_sign_in.py           # 日签打卡
    ├── browse_qzone_feeds.py      # 浏览十条空间好友动态
    ├── login_qfarm.py             # 每日登录 QQ 经典农场
    ├── video_task.py              # 完成视频任务（广告）
    ├── watch_10s_drama.py         # 看 10 秒漫剧
    ├── get_vip_coupon.py          # QQ 会员福利社领福利券
    └── publish_qzone_post.py      # 盲盒签发布至空间

运行时文件（项目内 runtime/，首次运行自动创建，全部被 .gitignore 排除）：
runtime/
├── qq_level_live.log              # 运行日志
├── qq_level_rules.json            # 等级规则 + 全部任务目录
├── qq_level_free_tasks.json       # 免费任务清单（24 项）
├── qq_level_extra_tasks.json      # 任务页 OCR 报告
├── qq_level_task_state.json       # 延后任务状态
├── qq_level_accounts.json         # 【隐私】多账号配置，需自行填写
├── qq_level_ui/                   # UI 控件树快照
└── debug_clicks/                  # 调试截图

> 【注意】如需复用父项目的 runtime 目录，可设置环境变量 `QQ_LEVEL_RUNTIME_DIR` 指向目标路径。
```

---

## 【准备】

### 【准备】运行环境

- 【准备】Python 3.10+
- 【准备】Android 手机，开启 USB 调试，安装 QQ 并登录第一个账号
- 【准备】电脑可通过 USB 或 atx-agent 连接手机

### 【准备】安装依赖

```bash
pip install opencv-python numpy rapidocr-onnxruntime uiautomator2
```

### 【准备】设备连接

- 【准备】方式一：设置环境变量 `MOBILEAUTO_ADDRESS=http://手机IP:7912`（atx-agent）
- 【准备】方式二：设置环境变量 `ATX_AGENT_URL=http://127.0.0.1:7912`
- 【准备】方式三：USB 连接并执行 `python -m uiautomator2 init`
- 【准备】程序会自动尝试上述方式及上次缓存地址，连接失败会打印提示并退出

---

## 【运行】

### 【运行】单账号模式（默认）

```bash
# 方式一：直接进入本项目目录运行（推荐，独立运行）
cd src/mobileauto/qq_level
python runner.py

# 方式二：作为包运行
cd src/mobileauto
python -m qq_level.runner

# 方式三：作为主项目子包运行（仍可用）
cd src
python -m mobileauto.qq_level.runner
```

> 【注意】三种方式都使用本项目内的 `runtime/` 目录。独立 clone 后无需依赖主项目的 `mobileauto` 包。

> 【运行】脚本会自动导航到额外活跃页并执行启用的任务，日志输出到 `runtime/qq_level_live.log`。

### 【运行】多账号模式

1. 【运行】手动登录 `accounts` 中的第 1 个账号
2. 【运行】编辑 `runtime/qq_level_accounts.json`，填入账号并设置 `enabled: true`
3. 【运行】按上述命令启动，程序会自动切换后续账号并逐个执行任务

---

## 【配置】

### 【配置】环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `QQ_LEVEL_NICKNAME` | 空 | 个人昵称，仅用于 OCR 定位兜底，不写入代码 |
| `MOBILEAUTO_PACKAGE` | `com.tencent.mobileqq` | QQ 包名 |
| `MOBILEAUTO_ADDRESS` | 空 | atx-agent 地址 |
| `ATX_AGENT_URL` | 空 | atx-agent 地址（兼容） |
| `QQ_LEVEL_MIN_POLL` | `0.1` | 最小轮询间隔（秒） |
| `QQ_LEVEL_MAX_POLL` | `1.0` | 最大轮询间隔（秒） |
| `QQ_LEVEL_MAX_STEPS` | `90` | 状态机最大动作数 |
| `QQ_LEVEL_MAX_RETRY` | `3` | 单状态最大重试次数 |
| `QQ_LEVEL_MAX_SCROLLS` | `20` | 任务列表最大滚动次数 |
| `QQ_LEVEL_RUNTIME_DIR` | 项目内 `runtime/` | 运行时目录路径，可指向父项目 runtime |

### 【配置】多账号配置

文件：`runtime/qq_level_accounts.json`（位于本项目 runtime 目录，默认关闭）

```json
{
  "enabled": true,
  "accounts": [
    {"name": "账号1", "qq": "QQ号1"},
    {"name": "账号2", "qq": "QQ号2"}
  ]
}
```

- 【配置】第 1 个账号使用当前已登录账号（需先手动登录），从第 2 个开始自动切换
- 【配置】`qq` 用于精确匹配账号管理列表，`name` 作为兜底匹配
- 【配置】任一账号切换失败或任务异常，直接退出剩余账号

---

## 【任务】

> 【任务】数据权威源为 `tasks/catalog.py` 的 `TASK_SPECS`，共 24 项。`status` 为页面实测快照，实际是否执行以 `enabled` + 运行时 OCR 判断为准。

### 【任务】已实现并启用（7 项）

| 任务 | key | 完成态按钮 | 说明 |
|---|---|---|---|
| 去日签打卡一次卡 | `daily_sign_in` | 已完成 | 打卡后立即返回任务页 |
| 浏览十条空间好友动态 | `browse_qzone_feeds` | 已完成 | 滚动约 10 页后返回 |
| 每日登录 QQ 经典农场 | `login_qfarm` | 已完成 | 进入农场页后返回 |
| 完成视频任务获得加速时长 | `video_task` | 已完成 | 广告：等「xx秒后可获得奖励」结束 |
| 去 QQ 会员福利社领福利券 | `get_vip_coupon` | 已完成 | 未知分支延后重试 |
| 看 10 秒漫剧 | `watch_10s_drama` | 已完成 | 漫剧：等「xx秒后奖励」结束 |
| 参与盲盒签并成功发布至空间 | `publish_qzone_post` | **已领取** | 保存并发布 → 私密 → 发表 → 继续 |

### 【任务】已登记但暂不启用（17 项）

- 【任务-VIP】6 项付费/会员相关：超级会员连续包月、大会员连续包月、大会员超级包月、SVIP-STAR、黄钻连续包月、SVIP26 周年礼包。需手动开通，不自动付费。
- 【任务-活动】3 项：至尊榜限定奖励、等级战令奖励、创建小游戏擂台（已完成，后续可能变化）。
- 【任务-待实现】8 项：连续登录、加好友、发布一条空间说说、看免费小说、体验小游戏 15s、听歌领金币、会员官网签到、元宝体验技能。仅登记，无 py 文件。

---

## 【扩展】

### 【扩展】新增一个任务

1. 【扩展】在 `tasks/catalog.py` 的 `TASK_SPECS` 中登记任务，设置 `key`、`name`、`enabled=True`、`kind` 等字段
2. 【扩展】新建 `tasks/<key>.py`，定义 `TASK` 字典（含 `aliases`/`buttons`）和 `execute(ctx, row)` 函数
3. 【扩展】在 `tasks/registry.py` 的导入列表和 `MODULES` 中注册该模块
4. 【扩展】任务通过 `TaskRuntime` 使用导航、OCR、点击、返回等能力，不直接依赖其他任务

### 【扩展】任务执行器约定

```python
from .base import TaskRuntime

TASK = {
    "key": "your_task_key",
    "name": "任务显示名称",
    "aliases": ["别名1", "别名2"],
    "buttons": ["去完成", "已完成"],
}

def execute(ctx: TaskRuntime, row) -> bool:
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    # ... 任务逻辑 ...
    ctx.return_to_level_page()
    return True
```

---

## 【隐私】

- 【隐私】代码中无硬编码昵称、QQ 号，昵称通过 `QQ_LEVEL_NICKNAME` 环境变量运行时注入
- 【隐私】账号配置模板见本文【配置】章节；本项目 `.gitignore` 已排除整个 `runtime/` 目录，隐私数据不会被提交
- 【隐私】日志与报告文件（`qq_level_live.log`、`qq_level_extra_tasks.json` 等）可能包含运行时 OCR 出的账号信息，分享前请检查
- 【隐私】调试截图目录 `runtime/debug_clicks/` 可能含界面截图，注意不要外传

---

## 【注意】

- 【注意】完成等级任务后必须回到等级页触发加速，否则不计入当日加速天数
- 【注意】任务列表每日 0 点刷新，加速计算区间为 00:00-23:59
- 【注意】冻结期内等级成长全面暂停，任务与加速特权均不生效
- 【注意】VIP/付费任务需手动开通，脚本不自动付费，默认不启用
- 【注意】未知任务状态写入 `runtime/qq_level_task_state.json` 延后重试，不影响其他任务
- 【注意】广告任务（`后可获得奖励`）与漫剧任务（`后奖励`）使用不同倒计时规则，勿混用
- 【注意】多账号模式下第 1 个账号必须预先手动登录

---

## 【免责】

【免责】本项目仅供学习与个人研究使用。自动化操作可能违反 QQ 服务条款，使用风险由使用者自行承担。作者不对账号封禁、数据丢失或任何间接损失负责。请遵守平台规则，理性使用。
