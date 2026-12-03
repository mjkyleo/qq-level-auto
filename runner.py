"""QQ 等级加速 - 第一步：进入「额外活跃」任务列表。

当前只实现入口导航，不做具体任务：
  启动 QQ -> 点头像 -> 点等级页 -> 点「额外活跃」-> 停在任务列表并保存 OCR 结果。

后续每个任务的实现方式不同，等入口稳定后再逐个补。

已记录的等级加速规则：
  每日提升的等级天数 = 基础活跃天数 × 付费加速倍数 + 额外活跃天数。

  基础活跃天数：
    - QQ电脑版当天累计登录满 2 小时：+0.5 天
    - QQ手机版当天连续登录满 6 小时：+1 天
    - 当天在线时长计算区间：00:00-23:59

  额外活跃天数：
    - 做任务可获得额外活跃天数。
    - 每个人的任务列表每日只刷新一次，每日 0 点更新当天任务列表。
    - 在 00:00-23:59 内完成任务，对应活跃天数才会计入当日加速天数。
    - 完成等级任务后，必须回到等级页面触发加速，才算加速成功。

  暂停加速说明：
    - 账号被平台冻结时，冻结期内 QQ 等级成长全面暂停，等级加速任务、
      等级加速包等成长相关道具和特权均不生效。
    - 账号恢复正常后，从次日起重新开始等级成长；冻结期内应成长的等级、
      等级加速特权等不会恢复。
"""

import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

# 兼容两种运行方式：作为包运行（python -m ...）和直接运行脚本（python runner.py）。
try:
    from .paths import RUNTIME_DIR, ensure_runtime_dirs
    from . import account_switcher
    from .tasks import TASK_SPECS, TaskRuntime, get_executor
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from qq_level.paths import RUNTIME_DIR, ensure_runtime_dirs
    from qq_level import account_switcher
    from qq_level.tasks import TASK_SPECS, TaskRuntime, get_executor

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if callable(_reconfigure):
        _reconfigure(encoding="utf-8")

ensure_runtime_dirs()

APP_PACKAGE = os.environ.get("MOBILEAUTO_PACKAGE", "com.tencent.mobileqq")
# 个人昵称不写入代码，运行时按需用环境变量注入，避免暴露隐私。
PROFILE_NICKNAME = os.environ.get("QQ_LEVEL_NICKNAME", "").strip()
MIN_POLL = float(os.environ.get("QQ_LEVEL_MIN_POLL", "0.1"))
MAX_POLL = float(os.environ.get("QQ_LEVEL_MAX_POLL", "1.0"))
MAX_STEPS = int(os.environ.get("QQ_LEVEL_MAX_STEPS", "90"))
MAX_RETRY = int(os.environ.get("QQ_LEVEL_MAX_RETRY", "3"))
MAX_SCROLLS = int(os.environ.get("QQ_LEVEL_MAX_SCROLLS", "20"))
TAP_GAP = 0.35
UI_SAVE_COOLDOWN = MAX_POLL * 5
LOG_FILE = os.path.join(RUNTIME_DIR, "qq_level_live.log")
DEBUG_DIR = os.path.join(RUNTIME_DIR, "debug_clicks")
REPORT_FILE = os.path.join(RUNTIME_DIR, "qq_level_extra_tasks.json")
RULES_FILE = os.path.join(RUNTIME_DIR, "qq_level_rules.json")
FREE_TASKS_FILE = os.path.join(RUNTIME_DIR, "qq_level_free_tasks.json")
TASK_STATE_FILE = os.path.join(RUNTIME_DIR, "qq_level_task_state.json")
UI_XML_DIR = os.path.join(RUNTIME_DIR, "qq_level_ui")
LAST_DEVICE_FILE = os.path.join(RUNTIME_DIR, "last_device_address.txt")
LINE = "=" * 58
BAD_LEVEL_TOKENS = ("730", "vip", "svip", "勋章", "medal", "会员", "权益", "能量")
TASK_START_TOKENS = ("今日加速", "额外活跃", "QQ等级加速任务")
TASK_END_TOKENS = ("展开", "收起")
DONE_ACTION_TOKENS = ("已完成", "已领取", "已获得")
TASK_ACTION_TOKENS = ("去完成", "去打卡", "去添加", "去领取", "去使用", "签到") + DONE_ACTION_TOKENS
TASK_EXPLANATION_TOKENS = (
    "可增加", "已增加", "次生效", "每日加速", "签到第", "可获得",
    "提问", "已连续登录", "最高", "上限", "还需",
)
TASK_IGNORE_NAMES = (
    "连续登录QQ", "第1天", "第2天", "第3天", "第4天", "第5天", "第6天", "第7天",
)

LOCATORS = {
    "qq_tab": [
        {"resourceId": "com.tencent.mobileqq:id/kbi", "text": tab}
        for tab in ("消息", "频道", "联系人", "动态")
    ] + [
        '//*[@resource-id="com.tencent.mobileqq:id/kbi" and (@text="消息" or @text="频道" or @text="联系人" or @text="动态")]',
        '//*[@text="消息" or @text="频道" or @text="联系人" or @text="动态"]',
    ],
    "avatar": [
        {"resourceId": "com.tencent.mobileqq:id/ba1", "description": "账户及设置"},
        {"description": "账户及设置"},
        {"resourceId": "com.tencent.mobileqq:id/conversation_head"},
        '//*[@resource-id="com.tencent.mobileqq:id/head"]',
        '//*[@resource-id and contains(@resource-id, "avatar")]',
    ] + ([f'//*[@text="{PROFILE_NICKNAME}"]/preceding-sibling::*[1]'] if PROFILE_NICKNAME else []),
    "profile_card": [
        {"descriptionContains": "头像"},
        '//*[@resource-id and contains(@resource-id, "profile_card")]',
    ] + ([
        {"text": PROFILE_NICKNAME},
        f'//*[@text="{PROFILE_NICKNAME}"]/preceding-sibling::*[1]',
        f'//*[@text="{PROFILE_NICKNAME}"]/..',
    ] if PROFILE_NICKNAME else []),
    "profile": [
        {"textContains": "资料完成度"},
        {"textContains": "编辑资料"},
    ],
    "level_marker": [
        {"textContains": "我的等级"},
        {"textContains": "今日加速"},
    ],
    "level_entry": [
        '//*[@resource-id and contains(@resource-id, "level") and not(contains(@resource-id, "vip")) and not(contains(@resource-id, "energy"))]',
        '((//*[contains(@text, "730") or contains(@content-desc, "730")])[1]/../..//*[@clickable="true" and not(contains(@text, "730")) and not(contains(@content-desc, "730")) and not(contains(@text, "VIP")) and not(contains(@content-desc, "VIP")) and not(contains(@text, "能量")) and not(contains(@content-desc, "能量")) and not(contains(@text, "勋章")) and not(contains(@content-desc, "勋章"))])[1]',
        '((//*[contains(@text, "730") or contains(@content-desc, "730")])[1]/../preceding-sibling::*[@clickable="true" and not(contains(@text, "VIP")) and not(contains(@content-desc, "VIP")) and not(contains(@text, "能量")) and not(contains(@content-desc, "能量")) and not(contains(@text, "勋章")) and not(contains(@content-desc, "勋章"))])[last()]',
    ],
    "extra": [
        {"text": "额外活跃"},
        {"descriptionContains": "额外活跃"},
        '//*[@text="额外活跃" or @content-desc="额外活跃"]',
        '//*[@text and contains(@text, "额外活跃")]/..',
    ],
    "expand": [
        {"text": "展开"},
        '//*[@text="展开"]',
    ],
    "collapse": [
        {"text": "收起"},
        '//*[@text="收起"]',
    ],
    "signin_page": [
        {"text": "日签卡"},
        {"textContains": "日签卡"},
        '//*[@text="日签卡" or @content-desc="日签卡"]',
    ],
    "signin_button": [
        {"text": "立即打卡"},
        {"textContains": "立即打卡"},
        '//*[@text="立即打卡" or @content-desc="立即打卡"]',
    ],
    "signin_done": [
        {"textContains": "已打卡"},
        {"textContains": "打卡成功"},
        {"textContains": "明日再来"},
    ],
}

class Page(str, Enum):
    INIT = "INIT"
    OFF_APP = "OFF_APP"
    QQ_HOME = "QQ_HOME"
    DRAWER = "DRAWER"
    PROFILE = "PROFILE"
    LEVEL = "LEVEL"
    EXTRA = "EXTRA"
    UNKNOWN = "UNKNOWN"


class Goal(str, Enum):
    START_QQ = "START_QQ"
    OPEN_DRAWER = "OPEN_DRAWER"
    OPEN_PROFILE = "OPEN_PROFILE"
    OPEN_LEVEL = "OPEN_LEVEL"
    OPEN_EXTRA = "OPEN_EXTRA"
    DONE = "DONE"


@dataclass
class RunContext:
    page: Page = Page.INIT
    goal: Goal = Goal.START_QQ
    action_count: int = 0
    attempts: dict[str, int] = field(default_factory=dict)
    last_action: str = ""
    last_result: str = ""
    profile_click_pending: bool = False
    level_reported: bool = False
    waiting_for_page: Page | None = None
    wait_from_page: Page | None = None
    wait_until: float = 0.0
    action_started_at: float = 0.0
    wait_timeouts: int = 0
    poll_delay: float = MIN_POLL
    transition_samples: dict[str, list[float]] = field(default_factory=dict)
    history: list[str] = field(default_factory=list)

    def note(self, text):
        self.history.append(text)
        log_detail(text)

    def reset_attempts(self):
        self.attempts[self.page.value] = 0

    def bump_attempts(self):
        key = self.page.value
        self.attempts[key] = self.attempts.get(key, 0) + 1
        return self.attempts[key]

    def wait_key(self):
        return self.waiting_for_page.value if self.waiting_for_page else ""

    def dynamic_wait_timeout(self):
        samples = self.transition_samples.get(self.wait_key(), [])
        base = max(samples[-3:]) if samples else MAX_POLL * 2
        return max(MIN_POLL * 2, base * 1.5)

    def mark_transition(self, elapsed):
        key = self.wait_key()
        if key:
            samples = self.transition_samples.setdefault(key, [])
            samples.append(elapsed)
            del samples[:-5]
        self.poll_delay = max(MIN_POLL, min(self.poll_delay, elapsed / 4 or MIN_POLL))

    def backoff_poll(self):
        self.poll_delay = min(self.poll_delay * 1.5, MAX_POLL)

    def clear_wait(self):
        self.waiting_for_page = None
        self.wait_from_page = None
        self.wait_until = 0.0
        self.wait_timeouts = 0


class RunController:
    """统一管理当前页面、下一步动作、失败恢复和整体生命周期。"""

    PAGE_GOALS = {
        Page.INIT: Goal.START_QQ,
        Page.OFF_APP: Goal.START_QQ,
        Page.QQ_HOME: Goal.OPEN_DRAWER,
        Page.DRAWER: Goal.OPEN_PROFILE,
        Page.PROFILE: Goal.OPEN_LEVEL,
        Page.LEVEL: Goal.OPEN_EXTRA,
        Page.EXTRA: Goal.DONE,
    }

    ACTION_LABELS = {
        Goal.START_QQ: "启动 QQ",
        Goal.OPEN_DRAWER: "点头像进入个人页",
        Goal.OPEN_PROFILE: "点个人资料卡片",
        Goal.OPEN_LEVEL: "点等级入口",
        Goal.OPEN_EXTRA: "点额外活跃",
    }

    EXPECTED_PAGES = {
        Goal.START_QQ: Page.QQ_HOME,
        Goal.OPEN_DRAWER: Page.DRAWER,
        Goal.OPEN_PROFILE: Page.PROFILE,
        Goal.OPEN_LEVEL: Page.LEVEL,
        Goal.OPEN_EXTRA: Page.EXTRA,
    }

    def __init__(self):
        self.ctx = RunContext()
        self.last_items = []
        self.profile_saved = False
        log_detail(f"状态机就绪：页面={self.ctx.page.value} 目标={self.ctx.goal.value}")

    def detect_page(self, items=None):
        package = current_package()
        if package and APP_PACKAGE not in package:
            return Page.OFF_APP
        if locator_exists(LOCATORS["qq_tab"]):
            return Page.QQ_HOME
        text_page = classify(items) if items else "UNKNOWN"
        if text_page == "EXTRA":
            return Page.EXTRA
        if locator_exists(LOCATORS["profile"]):
            return Page.PROFILE
        if locator_exists(LOCATORS["level_marker"]):
            return Page.LEVEL
        try:
            return Page(text_page)
        except ValueError:
            return Page.UNKNOWN

    def transition(self, page, items, screen):
        if page == self.ctx.page:
            return
        log_state(self.ctx.page.value, page.value, brief(items))
        self.ctx.page = page
        self.ctx.reset_attempts()
        if screen is not None:
            save_debug(screen, page.value)
        if page == Page.PROFILE and not self.profile_saved:
            save_ui_hierarchy("profile")
            self.profile_saved = True
        if page == Page.LEVEL and not self.ctx.level_reported:
            write_report(items, "reached_account_info")
            log_detail("已进入账号信息页，准备点击「额外活跃」")
            self.ctx.level_reported = True
        self.ctx.note(f"页面切换：{page.value}")

    def run_action(self, goal, items):
        if goal == Goal.START_QQ:
            return start_qq()
        if goal == Goal.OPEN_DRAWER:
            return click_avatar(items)
        if goal == Goal.OPEN_PROFILE:
            return click_profile_card(items)
        if goal == Goal.OPEN_LEVEL:
            return click_profile_level_row(items)
        if goal == Goal.OPEN_EXTRA:
            return click_extra_active(items)
        return False

    def recover(self, reason):
        page = self.ctx.page
        self.ctx.note(f"恢复策略：{reason}（当前页面={page.value}）")
        if device is None:
            return
        if page in (Page.QQ_HOME, Page.OFF_APP, Page.INIT):
            start_qq()
        elif page in (Page.UNKNOWN, Page.DRAWER, Page.PROFILE):
            device.press("back")
        elif page == Page.LEVEL:
            scroll_down_once()
        self.ctx.profile_click_pending = False
        self.ctx.reset_attempts()

    def step(self, screen, items, page_hint=None):
        page = page_hint or self.detect_page(items)
        self.last_items = items
        self.transition(page, items, screen)

        if page == Page.EXTRA:
            self.ctx.goal = Goal.DONE
            self.ctx.note("状态机完成：已进入额外活跃")
            return "DONE"

        if self.ctx.waiting_for_page:
            if page != self.ctx.wait_from_page:
                elapsed = time.time() - self.ctx.action_started_at
                self.ctx.mark_transition(elapsed)
                self.ctx.note(f"页面切换完成：耗时 {elapsed:.2f}s，轮询间隔 {self.ctx.poll_delay:.2f}s")
                self.ctx.clear_wait()
            elif time.time() < self.ctx.wait_until:
                return "CONTINUE"
            else:
                self.ctx.wait_timeouts += 1
                self.ctx.backoff_poll()
                if self.ctx.wait_timeouts >= MAX_RETRY:
                    self.ctx.note("动态等待多次无变化，重新执行动作")
                    self.ctx.clear_wait()
                else:
                    elapsed = time.time() - self.ctx.action_started_at
                    self.ctx.wait_until = time.time() + max(elapsed, self.ctx.dynamic_wait_timeout())
                    self.ctx.note(
                        f"继续实时检测：第 {self.ctx.wait_timeouts} 次动态延长，"
                        f"轮询间隔 {self.ctx.poll_delay:.2f}s"
                    )
                    return "CONTINUE"

        if page == Page.UNKNOWN and self.ctx.profile_click_pending:
            self.recover("等级入口疑似点错页面")
            return "CONTINUE"

        if page == Page.UNKNOWN:
            self.recover("未知页面")
            return "CONTINUE"

        goal = self.PAGE_GOALS.get(page, Goal.START_QQ)
        self.ctx.goal = goal
        label = self.ACTION_LABELS.get(goal, goal.value)
        self.ctx.last_action = label
        self.ctx.action_count += 1
        ok = self.run_action(goal, items)
        self.ctx.last_result = "成功" if ok else "失败"

        if goal == Goal.OPEN_LEVEL:
            self.ctx.profile_click_pending = ok
        if page == Page.LEVEL:
            self.ctx.profile_click_pending = False

        if ok:
            self.ctx.reset_attempts()
            self.ctx.note(f"{label} 成功")
            expected = self.EXPECTED_PAGES.get(goal)
            if expected:
                self.ctx.waiting_for_page = expected
                self.ctx.wait_from_page = page
                self.ctx.action_started_at = time.time()
                self.ctx.wait_timeouts = 0
                timeout = self.ctx.dynamic_wait_timeout()
                self.ctx.wait_until = self.ctx.action_started_at + timeout
                self.ctx.note(
                    f"实时检测页面切换：{page.value} -> {expected.value}，"
                    f"动态超时 {timeout:.2f}s"
                )
            return "CONTINUE"

        attempts = self.ctx.bump_attempts()
        self.ctx.note(f"{label} 失败（第 {attempts} 次）")
        if attempts >= MAX_RETRY:
            self.recover(f"{label} 连续失败 {attempts} 次")
        return "CONTINUE"


@dataclass
class TaskRow:
    name: str
    action: str
    name_box: dict[str, Any]
    action_box: dict[str, Any]
    y: int


def is_task_explanation(text):
    return any(token in text for token in TASK_EXPLANATION_TOKENS)


def parse_task_rows(items):
    """按右侧按钮配对左侧任务名，自动忽略说明文字。"""
    actions = [item for item in items if item["text"].strip() in TASK_ACTION_TOKENS]
    tolerance = max(50, screen_size[1] * 0.055)
    rows = []
    for action in actions:
        candidates = [
            item for item in items
            if item is not action
            and item["cx"] < action["cx"] - 80
            and abs(item["cy"] - action["cy"]) <= tolerance
            and not is_task_explanation(item["text"])
            and not any(ignore in item["text"] for ignore in TASK_IGNORE_NAMES)
        ]
        if not candidates:
            continue
        name_item = min(
            candidates,
            key=lambda item: (
                0 if item["cy"] <= action["cy"] else 1,
                abs(item["cy"] - action["cy"]),
                -item["cx"],
            ),
        )
        rows.append(TaskRow(
            name=name_item["text"],
            action=action["text"],
            name_box=name_item,
            action_box=action,
            y=action["cy"],
        ))
    rows.sort(key=lambda row: row.y)
    return rows


def analyze_task_page(items) -> dict[str, Any]:
    """识别任务列表起点、终点、当前是否展开和可见任务行。"""
    starts = [item for item in items if any(token in item["text"] for token in TASK_START_TOKENS)]
    ends = [item for item in items if any(token in item["text"] for token in TASK_END_TOKENS)]
    return {
        "expanded": any("收起" in item["text"] for item in ends),
        "start_y": min((item["cy"] for item in starts), default=0),
        "end_y": min((item["cy"] for item in ends), default=screen_size[1]),
        "rows": parse_task_rows(items),
    }


QQ_LEVEL_RULES = {
    "formula": "每日提升的等级天数 = 基础活跃天数 × 付费加速倍数 + 额外活跃天数",
    "basic_active_days": [
        {"task": "QQ电脑版当天累计登录满2小时", "days": 0.5},
        {"task": "QQ手机版当天连续登录满6小时", "days": 1.0},
    ],
    "time_window": "00:00-23:59",
    "extra_active": [
        "做任务可获得额外活跃天数",
        "任务列表每日只刷新一次，每日0点更新当天任务列表",
        "在00:00-23:59内完成任务，对应天数才计入当日加速天数",
        "完成等级任务后需回到等级页面触发加速，方可加速成功",
    ],
    "pause": [
        "账号被平台冻结时，冻结期内QQ等级成长全面暂停",
        "冻结期内等级加速任务、等级加速包等成长相关道具和特权均不生效",
        "账号恢复正常后从次日起重新恢复等级成长",
        "冻结期间应成长的等级、等级加速特权等不会恢复",
    ],
    "free_task_note": "以下是免费任务目标；额外活跃当天显示上限为0.5天，任务完成后仍需回到等级页触发加速",
}

FREE_EXTRA_TASKS = TASK_SPECS

device: Any = None
engine: Any = None
screen_size = (1080, 1920)
last_tap_time = 0.0
_ui_save_times: dict[str, float] = {}


def _write(line):
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def log(msg):
    _write(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def log_box(title, *lines):
    _write("")
    _write(LINE)
    _write(f"  {title}")
    for line in lines:
        _write(f"  {line}")
    _write(LINE)
    _write("")


def log_state(old, new, keywords=None):
    kw = ", ".join((keywords or [])[:3])
    _write(f"[{datetime.now().strftime('%H:%M:%S')}] 页面: {old} -> {new}" + (f"   [{kw}]" if kw else ""))


def log_action(label, x=None, y=None):
    pos = f" @({int(x)},{int(y)})" if x is not None and y is not None else ""
    log(f"  -> {label}{pos}")


def log_detail(msg):
    log(f"     {msg}")


def log_result(ok, label, extra=""):
    mark = "[OK]" if ok else "[FAIL]"
    log(f"     {mark} {label}" + (f"  {extra}" if extra else ""))


def ocr(img):
    global engine
    if engine is None:
        from rapidocr_onnxruntime import RapidOCR
        engine = RapidOCR()
    import cv2

    h, w = img.shape[:2]
    scale = 1.0
    work = img
    if w > 960:
        scale = 960.0 / w
        work = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    result, _ = engine(work)
    items = []
    for row in result or []:
        if not row or len(row) < 3:
            continue
        box, text, score = row[0], row[1], float(row[2])
        pts = [(float(p[0]) / scale, float(p[1]) / scale) for p in box]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        items.append({
            "text": str(text),
            "score": round(float(score), 3),
            "cx": int(sum(xs) / len(xs)),
            "cy": int(sum(ys) / len(ys)),
            "x1": int(min(xs)),
            "y1": int(min(ys)),
            "x2": int(max(xs)),
            "y2": int(max(ys)),
        })
    return items


def has(items, keys, exclude=None):
    for item in items:
        text = item["text"]
        if exclude and any(word in text for word in exclude):
            continue
        if any(key in text for key in keys):
            return item
    return None


def has_all(items, groups):
    return all(has(items, group) for group in groups)


def has_in_band(items, keys, y1, y2, exclude=None):
    """只在屏幕纵向区间内找 OCR 项，避免点到同名的其他区域。"""
    h = screen_size[1]
    for item in items:
        text = item["text"]
        if exclude and any(word in text for word in exclude):
            continue
        if not (h * y1 <= item["cy"] <= h * y2):
            continue
        if any(key in text for key in keys):
            return item
    return None


def brief(items):
    keys = ["消息", "联系人", "动态", "头像", "相册", "会员中心", "资料完成度",
            "我的等级", "今日加速", "额外活跃", "去完成", "去添加", "去打卡", "已完成"]
    words = [item["text"] for item in items if any(key in item["text"] for key in keys)]
    return words[:6]


def tap(x, y, label=""):
    global last_tap_time
    if device is None:
        return False
    now = time.time()
    if now - last_tap_time < TAP_GAP:
        return False
    device.click(int(x), int(y))
    last_tap_time = now
    log_action(label, x, y)
    return True


def tap_item(item, label=""):
    if not item:
        return False
    return tap(item["cx"], item["cy"], label or item["text"])


def save_debug(img, tag):
    try:
        import cv2
        os.makedirs(DEBUG_DIR, exist_ok=True)
        cv2.imwrite(os.path.join(DEBUG_DIR, f"qq_level_{tag}_{int(time.time())}.png"), img)
    except Exception:
        pass


def save_ui_hierarchy(tag):
    """保存 u2 dump_hierarchy 原始 XML，便于补 XPath。"""
    if device is None:
        return
    now = time.time()
    if now - _ui_save_times.get(tag, 0) < UI_SAVE_COOLDOWN:
        return
    try:
        os.makedirs(UI_XML_DIR, exist_ok=True)
        path = os.path.join(UI_XML_DIR, f"qq_level_{tag}_{int(now)}.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(device.dump_hierarchy())
        _ui_save_times[tag] = now
        log_detail(f"控件树已保存：{path}")
    except Exception as e:
        log_detail(f"控件树保存失败：{e}")


def current_package():
    if device is None:
        return ""
    try:
        info = device.app_current() or {}
        return str(info.get("package", ""))
    except Exception:
        return ""


def start_qq():
    if device is None:
        return False
    try:
        device.app_start(APP_PACKAGE, wait=True)
        log_action("启动 QQ（wait）")
        return True
    except Exception as e:
        log_detail(f"启动 QQ 失败：{e}")
        return False


def classify(items):
    # 已进入额外活跃任务列表：同时出现顶部卡片和任务按钮
    if has(items, ["额外活跃"]) and has(items, ["去完成", "去添加", "去打卡", "已完成"]):
        return "EXTRA"
    # 账号信息/等级页：我的等级、今日加速、额外活跃
    if has(items, ["账号信息", "我的等级", "今日加速", "去加速", "付费加倍", "日常活跃", "额外活跃"]):
        return "LEVEL"
    # 个人资料页：有资料完成度、QQ空间、我的游戏、个性名片
    if has(items, ["资料完成度", "QQ空间", "我的游戏", "个性名片", "编辑资料"]):
        return "PROFILE"
    # 个人页/侧边抽屉：需要同时有抽屉项和 QQ 专属入口，避免误判桌面
    if has_all(items, [["相册", "收藏", "文件", "钱包"], ["会员中心", "个性装扮"]]):
        return "DRAWER"
    # QQ 主页：底部任意两个 tab，兼容消息/频道/联系人/动态四个页面
    tabs = [name for name in ("消息", "频道", "联系人", "动态") if has(items, [name])]
    if len(tabs) >= 2:
        return "QQ_HOME"
    return "UNKNOWN"


def get_xpath_source():
    if device is None:
        return None
    try:
        return device.xpath.get_page_source()
    except Exception:
        return None


def get_locator(locator, source=None):
    return device(**locator) if isinstance(locator, dict) else device.xpath(locator, source)


def locator_exists(locators, source=None):
    if device is None:
        return False
    for locator in locators:
        try:
            if isinstance(locator, str) and source is None:
                source = get_xpath_source()
            if get_locator(locator, source).exists:
                return True
        except Exception:
            pass
    return False


def click_first(locators, label, exclude_tokens=None):
    """统一处理 selector / XPath：等待、排除、点击。"""
    if device is None:
        return False
    source = None
    for locator in locators:
        try:
            if isinstance(locator, str) and source is None:
                source = get_xpath_source()
            obj = get_locator(locator, source)
            if not obj.wait(timeout=MIN_POLL * 2):
                continue
            if isinstance(locator, dict):
                meta = " ".join(str((obj.info or {}).get(k, "")) for k in
                                ("text", "contentDescription", "resourceName", "className")).lower()
                target, kind = obj, "selector"
            else:
                target = obj.get_last_match()
                meta = " ".join(str(target.attrib.get(k, "")) for k in
                                ("text", "content-desc", "resource-id", "class")).lower()
                kind = "XPath"
            if exclude_tokens and any(token.lower() in meta for token in exclude_tokens):
                log_detail(f"{kind} 命中但被排除：{locator}  meta={meta}")
                continue
            target.click()
            log_detail(f"{kind} 命中：{locator}")
            log_action(f"{label}（{kind}）")
            return True
        except Exception as e:
            log_detail(f"定位未命中：{locator}  {e}")
    return False


def click_avatar(items):
    """QQ 消息页左上角头像；不再右滑，避免触发系统桌面手势。"""
    if click_first(LOCATORS["avatar"], "点头像"):
        return True
    hit = has(items, ["头像", "个人资料", "我的资料"])
    if tap_item(hit, "点头像（OCR）"):
        return True
    save_ui_hierarchy("avatar_miss")
    log_detail("未找到头像控件，不执行右滑，避免触发系统桌面手势")
    return False


def click_profile_card(items):
    """个人页点头像/昵称卡片，避开「编辑个签」。"""
    if click_first(LOCATORS["profile_card"], "点个人资料卡片"):
        return True
    nickname_tokens = ["切换账号"] + ([PROFILE_NICKNAME] if PROFILE_NICKNAME else [])
    hit = has_in_band(items, nickname_tokens, 0.22, 0.31,
                      exclude=["编辑个签", "展示我的独特态度"])
    return tap_item(hit, "点个人资料卡片（OCR）")


def click_profile_level_row(items):
    """资料页点等级入口：优先用 u2 XPath，OCR 只做文字兜底。"""
    if click_first(LOCATORS["level_entry"], "点等级图标", exclude_tokens=BAD_LEVEL_TOKENS):
        return True
    hit = has_in_band(items, ["等级", "Lv", "LV"], 0.60, 0.85,
                      exclude=["730", "勋章", "VIP", "会员", "权益", "能量"])
    if tap_item(hit, "点等级文字（OCR）"):
        return True
    save_ui_hierarchy("level_miss")
    return False


def click_extra_active(items):
    """账号信息页点击「额外活跃」卡片。"""
    if click_first(LOCATORS["extra"], "点额外活跃"):
        return True
    hit = has_in_band(items, ["额外活跃"], 0.60, 0.95)
    return tap_item(hit, "点额外活跃（OCR）")


def swipe_down_short():
    if device is None:
        return
    device.swipe(screen_size[0] // 2, int(screen_size[1] * 0.62),
                 screen_size[0] // 2, int(screen_size[1] * 0.38), 0.35)
    log_action("短距离向下滑动（兜底）")


def scroll_down_once():
    if device is None:
        return
    try:
        scrollable = device(scrollable=True)
        if scrollable.exists:
            scrollable.scroll(steps=1)
            log_action("向下滚动一小步（Selector）")
            return
    except Exception as e:
        log_detail(f"Selector 滚动失败，改用 swipe：{e}")
    device.swipe(screen_size[0] // 2, int(screen_size[1] * 0.68),
                 screen_size[0] // 2, int(screen_size[1] * 0.42), 0.4)
    log_action("向下滑动一小步")


class TaskListNavigator:
    """在任务列表里滚动、展开并按任务名定位按钮。"""

    def __init__(self):
        self.items = []
        self.poll_delay = MIN_POLL
        self.expanded = False
        self.clicked_expands: set[tuple[int, int]] = set()

    def snapshot(self):
        result = device.screenshot(format="opencv") if device else None
        if result is None:
            return None
        self.items = ocr(result)
        return result

    def expand_target(self):
        """找还没点过、且不属于已展开区域的“展开”。"""
        expands = [item for item in self.items if item["text"].strip() == "展开"]
        if not expands:
            return None
        collapses = [item for item in self.items if "收起" in item["text"]]
        tolerance = max(80, int(screen_size[1] * 0.05))
        collapse_y = max((item["cy"] for item in collapses), default=-1)
        for item in expands:
            key = (item["cx"], item["cy"])
            if key in self.clicked_expands:
                continue
            if collapse_y >= 0 and item["cy"] <= collapse_y + tolerance:
                continue
            return item
        return None

    def expand_once(self):
        info = analyze_task_page(self.items)
        self.expanded = info["expanded"]
        target = self.expand_target()
        if not target:
            return False
        self.clicked_expands.add((target["cx"], target["cy"]))
        return tap_item(target, "展开任务列表")

    def expand_all(self, max_rounds=MAX_SCROLLS):
        changed = False
        for _ in range(max_rounds):
            if self.snapshot() is None:
                break
            if not self.expand_once():
                break
            changed = True
            time.sleep(self.poll_delay)
        return changed

    def find_task(self, name, aliases=None, allowed_actions=None, max_scrolls=MAX_SCROLLS):
        self.expand_all()
        names = [name] + list(aliases or [])
        last_names = None
        stalled = 0
        for _ in range(max_scrolls):
            if self.snapshot() is None:
                return None
            info = analyze_task_page(self.items)
            self.expanded = info["expanded"]

            if self.expand_once():
                last_names, stalled = None, 0
                time.sleep(self.poll_delay)
                continue

            for row in info["rows"]:
                if allowed_actions and row.action not in allowed_actions:
                    continue
                if any(alias in row.name for alias in names):
                    return row
            names = [row.name for row in info["rows"]]
            stalled = stalled + 1 if names == last_names else 0
            if stalled >= 3:
                break
            last_names = names
            if stalled >= 1:
                swipe_down_short()
            else:
                scroll_down_once()
            time.sleep(self.poll_delay)
        return None

    def click_task(self, row, label):
        if not row or row.action in DONE_ACTION_TOKENS:
            return False
        return tap_item(row.action_box, f"{label}：{row.action}")


def return_to_level_page(max_steps=12):
    """完成单个任务后调用：逐层返回到等级页，触发加速。"""
    for _ in range(max_steps):
        if device is None:
            return False
        screen = device.screenshot(format="opencv")
        if screen is not None:
            items = ocr(screen)
            if classify(items) in ("LEVEL", "EXTRA"):
                log_result(True, "回到等级页面，触发加速")
                return True
        device.press("back")
        time.sleep(MIN_POLL * 2)
    log_result(False, "回到等级页面失败")
    return False


def defer_task(key, reason):
    """记录任务延迟原因，下次运行仍会重试。"""
    state = {}
    try:
        with open(TASK_STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        state = {}
    state[str(key)] = {
        "status": "deferred",
        "reason": str(reason),
        "time": datetime.now().isoformat(timespec="seconds"),
    }
    try:
        with open(TASK_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        log_detail(f"任务已延后：{key}  原因：{reason}")
    except Exception as e:
        log_detail(f"任务状态保存失败：{e}")


def write_rules():
    try:
        payload: dict[str, Any] = dict(QQ_LEVEL_RULES)
        payload["free_extra_tasks"] = FREE_EXTRA_TASKS
        with open(RULES_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        with open(FREE_TASKS_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "time": datetime.now().isoformat(timespec="seconds"),
                "note": QQ_LEVEL_RULES["free_task_note"],
                "tasks": FREE_EXTRA_TASKS,
            }, f, ensure_ascii=False, indent=2)
        log_detail(f"规则已保存：{RULES_FILE}")
        log_detail(f"免费任务目标已保存：{FREE_TASKS_FILE}（{len(FREE_EXTRA_TASKS)} 项）")
    except Exception as e:
        log_detail(f"规则保存失败：{e}")


def write_report(items, status="reached_extra_active"):
    report = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "status": status,
        "app": APP_PACKAGE,
        "ocr": items,
        "rule_file": RULES_FILE,
        "reminder": "完成等级任务后需回到等级页面触发加速",
    }
    try:
        with open(REPORT_FILE, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        log_detail(f"任务列表已保存：{REPORT_FILE}")
    except Exception as e:
        log_detail(f"报告保存失败：{e}")


def read_last_device_address():
    try:
        with open(LAST_DEVICE_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def save_last_device_address(address):
    if not address:
        return
    try:
        with open(LAST_DEVICE_FILE, "w", encoding="utf-8") as f:
            f.write(address.strip())
    except Exception:
        pass


def connect_u2_device():
    """按官方实践依次尝试显式地址、atx-agent、缓存设备和自动检测。"""
    import uiautomator2 as u2

    attempts = []
    seen = set()

    def add(name, address):
        address = (address or "").strip()
        key = address or "__auto__"
        if key in seen:
            return
        seen.add(key)
        attempts.append((name, address))

    add("MOBILEAUTO_ADDRESS", os.environ.get("MOBILEAUTO_ADDRESS", ""))
    add("ATX_AGENT_URL", os.environ.get("ATX_AGENT_URL", ""))
    add("本机 atx-agent HTTP", "http://127.0.0.1:7912")
    add("本机 atx-agent 地址", "127.0.0.1:7912")
    add("上次设备地址", read_last_device_address())
    add("ANDROID_SERIAL", os.environ.get("ANDROID_SERIAL", ""))
    add("u2 自动检测", "")

    last_error = None
    for name, address in attempts:
        try:
            log_detail(f"尝试连接：{name}" + (f" -> {address}" if address else ""))
            connected = u2.connect(address) if address else u2.connect()
            connected.window_size()
            save_last_device_address(address)
            log(f"连接成功（{name}）" + (f"：{address}" if address else ""))
            return connected
        except Exception as e:
            last_error = e
            log_detail(f"连接失败：{name}  {e}")

    log_box(
        "无法连接设备",
        f"最后一次错误：{last_error}",
        "请确认手机已连接并授权 USB 调试，或已启动 atx-agent",
        "可设置 ATX_AGENT_URL=http://127.0.0.1:7912 后重试",
        "电脑端可先执行：python -m uiautomator2 init",
    )
    raise SystemExit(1)


def run_current_account_tasks():
    """在当前账号上导航到额外活跃并执行任务；返回 True/False。"""
    global screen_size

    controller = RunController()
    start_qq()

    empty_shots = 0
    while controller.ctx.action_count < MAX_STEPS:
        try:
            screen = device.screenshot(format="opencv")
            if screen is None:
                empty_shots += 1
                if empty_shots >= MAX_STEPS * 5:
                    log_box("截图持续失败", f"连续 {empty_shots} 次未拿到截图", LOG_FILE)
                    return False
                time.sleep(controller.ctx.poll_delay)
                continue
            empty_shots = 0
            import numpy as np

            h, w = np.asarray(screen).shape[:2]
            if (w, h) != screen_size:
                screen_size = (w, h)
                log_detail(f"截图尺寸：{screen_size}")

            page_hint = controller.detect_page(None) if controller.ctx.waiting_for_page else None
            reuse_items = bool(page_hint and page_hint != Page.UNKNOWN and page_hint == controller.ctx.page)
            items = controller.last_items if reuse_items else ocr(screen)
            result = controller.step(
                screen,
                items,
                page_hint=page_hint if page_hint and page_hint != Page.UNKNOWN else None,
            )

            if result == "DONE":
                log_box(
                    "已进入额外活跃任务列表",
                    f"识别到 {len(items)} 条文字",
                    REPORT_FILE,
                )
                write_report(items)

                navigator = TaskListNavigator()
                runtime = TaskRuntime(
                    navigator=navigator,
                    device=device,
                    ocr=ocr,
                    tap_item=tap_item,
                    click_first=click_first,
                    locator_exists=locator_exists,
                    return_to_level_page=return_to_level_page,
                    defer_task=defer_task,
                    log=log,
                    log_detail=log_detail,
                    log_result=log_result,
                    max_loops=MAX_SCROLLS,
                    poll_delay=MIN_POLL,
                )
                targets = [
                    spec for spec in FREE_EXTRA_TASKS
                    if spec.get("enabled", False) and get_executor(spec["key"])
                ]
                enabled_count = sum(1 for spec in FREE_EXTRA_TASKS if spec.get("enabled", False))
                log_detail(f"任务总数：{len(FREE_EXTRA_TASKS)}，启用：{enabled_count}，可调度：{len(targets)}")
                for target in targets:
                    row = navigator.find_task(
                        target["name"],
                        target.get("aliases"),
                        target.get("buttons"),
                    )
                    if not row:
                        log_detail(f"未找到任务：{target['name']}")
                        continue
                    log_detail(f"任务定位成功：{row.name} / {row.action}")
                    if row.action in DONE_ACTION_TOKENS:
                        log_detail(f"任务已完成（{row.action}），跳过：{target['name']}")
                        continue
                    executor = get_executor(target["key"])
                    if not executor:
                        log_detail(f"任务尚未实现：{target['name']}")
                        continue
                    if executor(runtime, row):
                        log_box("任务流程结束", target["name"])
                        return True
                    log_detail(f"任务未完成，继续其他任务：{target['name']}")
                write_report(navigator.items, "all_targets_done")
                log_box("当前任务均已完成或无需执行", REPORT_FILE)
                return True

            time.sleep(controller.ctx.poll_delay)
        except KeyboardInterrupt:
            log("已停止")
            return False
        except Exception as e:
            log(f"错误：{e}")
            time.sleep(controller.ctx.poll_delay * 2)

    log_box(
        "未进入额外活跃页面",
        f"共执行 {controller.ctx.action_count} 个动作，日志：{LOG_FILE}",
    )
    return False


def build_switch_runtime():
    """构造账号切换所需的运行时能力。"""
    return account_switcher.SwitchRuntime(
        device=device,
        ocr=ocr,
        click_first=click_first,
        tap_item=tap_item,
        locator_exists=locator_exists,
        log=log,
        log_detail=log_detail,
        log_result=log_result,
        poll_delay=MIN_POLL,
        max_loops=MAX_SCROLLS,
    )


def run_multi_account(accounts):
    """逐个切换账号执行任务；切换失败或任务异常时直接退出。"""
    switch_ctx = build_switch_runtime()
    results = []
    for index, account in enumerate(accounts, 1):
        label = f"{account.get('name', '')}({account.get('qq', '')})"
        log_box("多账号任务", f"第 {index}/{len(accounts)} 个账号：{label}")
        if index == 1:
            # 脚本启动时 QQ 已登录的就是第 1 个账号，无需切换。
            log_detail(f"使用当前登录账号：{label}")
            ok, reason = True, "当前登录账号"
        else:
            ok, reason = account_switcher.switch_to_account(switch_ctx, account)
        if not ok:
            results.append({"account": label, "success": False, "reason": reason})
            log_box("账号切换失败，退出剩余账号", f"{label}  原因：{reason}")
            break
        task_ok = run_current_account_tasks()
        results.append({"account": label, "success": bool(task_ok), "reason": "任务流程结束" if task_ok else "任务流程未完成"})
        if not task_ok:
            log_box("当前账号任务流程异常，退出剩余账号", label)
            break
    log_box("多账号任务结束", f"共处理 {len(results)} 个账号，日志：{LOG_FILE}")
    return results


def main():
    global device, screen_size

    try:
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write("")
    except Exception:
        pass

    log_box(
        "QQ 等级加速 - 进入额外活跃",
        "启动QQ -> 头像 -> 等级 -> 额外活跃 -> 执行启用的任务",
        f"App：{APP_PACKAGE}   Ctrl+C 停止",
    )
    write_rules()
    task_order = " -> ".join(
        "{0}.{1}(L{2})".format(task["order"], task["name"], task.get("difficulty", "-"))
        for task in FREE_EXTRA_TASKS
    )
    log_detail(f"免费任务顺序：{task_order}")
    log_detail("关键规则：完成等级任务后必须回到等级页触发加速")

    account_config = account_switcher.load_config()
    accounts = account_config.get("accounts", [])
    multi_enabled = bool(account_config.get("enabled")) and bool(accounts)
    log_detail(f"多账号切换：{'启用' if multi_enabled else '关闭'}，账号数：{len(accounts)}")

    log("连接设备...")
    device = connect_u2_device()
    device.implicitly_wait(MIN_POLL)
    try:
        screen_size = tuple(device.window_size())
    except Exception:
        screen_size = (1080, 1920)
    log(f"屏幕尺寸：{screen_size}（运行时以截图尺寸为准）")

    if multi_enabled:
        run_multi_account(accounts)
    else:
        run_current_account_tasks()


if __name__ == "__main__":
    main()
