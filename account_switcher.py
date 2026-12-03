"""QQ 多账号切换：设置 -> 账号与安全 -> 账号管理 -> 点击目标账号。

设计原则：
  - 默认关闭，由 runtime/qq_level_accounts.json 的 enabled 决定。
  - 任何一步进入未知页面、需要验证或切换失败，都返回失败，由主流程直接退出。
  - 只依赖注入的设备/OCR/点击能力，不依赖具体任务逻辑。
"""

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable

from .paths import RUNTIME_DIR

ACCOUNTS_FILE = os.path.join(RUNTIME_DIR, "qq_level_accounts.json")

AVATAR_LOCATORS = [
    {"description": "账户及设置"},
    {"descriptionContains": "账户及设置"},
    {"resourceId": "com.tencent.mobileqq:id/conversation_head"},
    '//*[@content-desc="账户及设置"]',
    '//*[@resource-id="com.tencent.mobileqq:id/conversation_head"]',
]
SETTINGS_LOCATORS = [
    {"text": "设置"},
    {"description": "设置"},
    '//*[@text="设置" or @content-desc="设置"]',
]
ACCOUNT_SECURITY_LOCATORS = [
    {"text": "账号与安全"},
    '//*[@text="账号与安全" or @content-desc="账号与安全"]',
]
ACCOUNT_MANAGE_TOKENS = ("账号管理", "账号与安全", "添加或注册账号")
VERIFY_TOKENS = ("身份验证", "安全验证", "短信验证", "验证码", "请输入密码", "登录验证")
ERROR_TOKENS = ("切换失败", "登录失败", "账号异常", "网络异常", "操作频繁")


@dataclass
class SwitchRuntime:
    """账号切换所需的运行时能力，由 runner 注入。"""

    device: Any
    ocr: Callable[..., Any]
    click_first: Callable[..., Any]
    tap_item: Callable[..., Any]
    locator_exists: Callable[..., Any]
    log: Callable[..., Any]
    log_detail: Callable[..., Any]
    log_result: Callable[..., Any]
    poll_delay: float = 0.1
    max_loops: int = 20


def load_config(path=ACCOUNTS_FILE):
    """读取账号配置；默认关闭，配置异常时返回 disabled。"""
    config = {"enabled": False, "accounts": [], "note": ""}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            enabled = data.get("enabled", False)
            if isinstance(enabled, str):
                enabled = enabled.strip().lower() in ("true", "1", "yes", "on")
            config["enabled"] = bool(enabled)
            accounts = data.get("accounts", [])
            if isinstance(accounts, list):
                config["accounts"] = [a for a in accounts if isinstance(a, dict) and (a.get("qq") or a.get("name"))]
    except FileNotFoundError:
        pass
    except Exception as e:
        config["note"] = f"配置读取失败：{e}"
    return config


def find_text(items, tokens):
    return next(
        (item for item in items if any(token in item.get("text", "") for token in tokens)),
        None,
    )


def wait_tokens(ctx: SwitchRuntime, tokens, max_loops=None):
    """等待任一 token 出现，返回 OCR items 或 None。"""
    loops = max_loops or ctx.max_loops
    for _ in range(loops):
        screen = ctx.device.screenshot(format="opencv") if ctx.device else None
        items = ctx.ocr(screen) if screen is not None else []
        if find_text(items, tokens):
            return items
        time.sleep(ctx.poll_delay)
    return None


def detect_risk(ctx: SwitchRuntime, items):
    """检测验证/错误页面，返回风险描述或 None。"""
    hit = find_text(items, VERIFY_TOKENS)
    if hit:
        return f"需要验证：{hit['text']}"
    hit = find_text(items, ERROR_TOKENS)
    if hit:
        return f"页面报错：{hit['text']}"
    return None


def open_drawer(ctx: SwitchRuntime):
    """从当前页面回到个人页（抽屉）。"""
    for _ in range(ctx.max_loops):
        screen = ctx.device.screenshot(format="opencv") if ctx.device else None
        items = ctx.ocr(screen) if screen is not None else []
        text = " ".join(item.get("text", "") for item in items)
        if "设置" in text and ("会员中心" in text or "个性装扮" in text or "相册" in text):
            return True
        if find_text(items, ("消息", "频道", "联系人", "动态")) and len(items) > 10:
            if ctx.click_first(AVATAR_LOCATORS, "点头像进入个人页"):
                time.sleep(ctx.poll_delay * 2)
                continue
            hit = find_text(items, ("头像", "个人资料"))
            if ctx.tap_item(hit, "点头像进入个人页（OCR）"):
                time.sleep(ctx.poll_delay * 2)
                continue
        if "账号与安全" in text or "设置" in text:
            ctx.device.press("back")
            time.sleep(ctx.poll_delay)
            continue
        ctx.device.press("back")
        time.sleep(ctx.poll_delay)
    return False


def open_account_manage(ctx: SwitchRuntime):
    """个人页进入设置 -> 账号与安全 -> 账号管理页。"""
    if not ctx.click_first(SETTINGS_LOCATORS, "点设置"):
        ctx.log_detail("未找到设置入口")
        return False
    if not wait_tokens(ctx, ("账号与安全", "消息通知", "隐私设置"), max_loops=10):
        ctx.log_detail("设置页未加载")
        return False
    if not ctx.click_first(ACCOUNT_SECURITY_LOCATORS, "点账号与安全"):
        screen = ctx.device.screenshot(format="opencv") if ctx.device else None
        items = ctx.ocr(screen) if screen is not None else []
        hit = find_text(items, ("账号与安全",))
        if not ctx.tap_item(hit, "点账号与安全（OCR）"):
            ctx.log_detail("未找到账号与安全入口")
            return False
    if not wait_tokens(ctx, ACCOUNT_MANAGE_TOKENS, max_loops=12):
        ctx.log_detail("账号管理页未加载")
        return False
    return True


def find_account_row(ctx: SwitchRuntime, account, items):
    """在账号管理列表里定位目标账号行：QQ 号优先，昵称兜底。"""
    qq = str(account.get("qq", "")).strip()
    name = str(account.get("name", "")).strip()
    if qq:
        hit = find_text(items, (qq,))
        if hit:
            return hit
    if name:
        hit = find_text(items, (name,))
        if hit:
            return hit
    return None


def is_current_account(ctx: SwitchRuntime, account, items):
    """判断目标账号是否已是当前账号：优先看勾标记，其次看账号顺序。"""
    hit = find_account_row(ctx, account, items)
    if not hit:
        return False
    qq = str(account.get("qq", "")).strip()
    name = str(account.get("name", "")).strip()

    # 账号行右侧的勾：OCR 有时能识别，有时识别不到，作为优先信号。
    checked = [
        item for item in items
        if item.get("cx", 0) > hit.get("cx", 0) + 200
        and abs(item.get("cy", 0) - hit.get("cy", 0)) < 40
        and any(token in item.get("text", "") for token in ("✓", "√", "对勾", "已选中"))
    ]
    if checked:
        return True

    # 勾识别不到时，用当前账号排在列表首位的经验规则兜底。
    # 若目标账号不在首位，不能认为已登录，避免过度优化误判。
    first = items[0] if items else None
    if first is not None and (qq and qq in first.get("text", "") or name and name in first.get("text", "")):
        return True
    return False


def page_signature(items):
    """页面文字签名，用于判断点击账号后页面是否真的发生变化。"""
    return tuple((item.get("text", ""), item.get("cy", 0)) for item in items)


def switch_to_account(ctx: SwitchRuntime, account):
    """切换到指定账号。返回 (成功, 说明)。"""
    label = f"{account.get('name', '')}({account.get('qq', '')})"
    if not open_drawer(ctx):
        return False, "无法回到个人页"
    if not open_account_manage(ctx):
        return False, "无法进入账号管理页"

    items = wait_tokens(ctx, ACCOUNT_MANAGE_TOKENS, max_loops=10)
    if not items:
        return False, "账号管理页不可见"
    risk = detect_risk(ctx, items)
    if risk:
        return False, risk

    if is_current_account(ctx, account, items):
        ctx.log_detail(f"目标账号已是当前账号，跳过切换：{label}")
        return True, "已是当前账号"

    hit = find_account_row(ctx, account, items)
    if not hit:
        ctx.log_detail(f"账号列表中未找到：{label}")
        return False, f"账号列表中未找到：{label}"

    before = page_signature(items)
    if not ctx.tap_item(hit, f"切换账号：{label}"):
        return False, f"点击账号失败：{label}"

    # 切换会触发页面刷新或列表重排；页面完全不变说明点击没有生效。
    after = wait_tokens(ctx, ACCOUNT_MANAGE_TOKENS, max_loops=15)
    if after is None:
        return False, "切换后页面无响应"
    risk = detect_risk(ctx, after)
    if risk:
        return False, risk
    if page_signature(after) == before:
        return False, "点击账号后页面无变化，切换未生效"

    # 勾选标记多为图标，OCR 不一定能识别；只要页面发生变化且无风险提示，
    # 就认为切换已触发，后续任务流程会验证当前账号是否可执行任务。
    ctx.log_result(True, f"账号切换已触发：{label}")
    return True, "切换已触发"
