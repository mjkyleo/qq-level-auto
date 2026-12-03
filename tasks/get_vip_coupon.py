import re
import time

from .base import TaskRuntime

TASK = {
    "order": 9,
    "difficulty": 5,
    "key": "get_vip_coupon",
    "name": "去QQ会员福利社领福利券",
    "aliases": ["会员福利社", "福利券"],
    "buttons": ["去完成", "已完成"],
    "reward": "+0.5天",
    "button": "去完成",
    "kind": "free",
    "status": "todo",
}

CLAIM_LOCATORS = [
    {"text": "立即领取"},
    {"textContains": "立即领取"},
    '//*[@text="立即领取" or @content-desc="立即领取"]',
]
CONFIRM_LOCATORS = [
    {"text": "确认领取"},
    {"textContains": "确认领取"},
    '//*[@text="确认领取" or @content-desc="确认领取"]',
]
SUCCESS_TOKENS = ("已领取", "福利已发放")
PHONE_TOKENS = ("确认手机号并领取福利", "中国+86")
NO_PHONE_TOKENS = ("电话号码",)
AGREEMENT_TOKENS = ("我已阅读并同意",)
PHONE_PATTERN = re.compile(r"1\d{1,2}\*{2,}\d{1,2}")


def find_text(items, tokens):
    return next(
        (item for item in items if any(token in item["text"] for token in tokens)),
        None,
    )


def has_phone(items):
    texts = [item["text"] for item in items]
    if any(token in text for text in texts for token in NO_PHONE_TOKENS):
        return False
    for text in texts:
        if PHONE_PATTERN.search(text):
            return True
        if "中国+86" in text:
            return True
    return False


def wait_branch(ctx: TaskRuntime):
    """等待领取后的分支：成功页 / 手机号确认页。"""
    for _ in range(ctx.max_loops):
        items = ctx.snapshot_items()
        if find_text(items, SUCCESS_TOKENS):
            return "success", items
        if find_text(items, PHONE_TOKENS):
            return "phone", items
        time.sleep(ctx.poll_delay)
    return "unknown", ctx.snapshot_items()


def click_agreement(ctx: TaskRuntime, items):
    agreement = find_text(items, AGREEMENT_TOKENS)
    if not agreement:
        return False
    circle_x = int(agreement.get("x1", agreement["cx"]) - 18)
    return ctx.tap_item(
        {"cx": circle_x, "cy": agreement["cy"], "text": "手机号授权协议勾选框"},
        "勾选手机号授权协议",
    )


def execute(ctx: TaskRuntime, row):
    """领券 -> 如需手机号则判断是否有号码 -> 领取后返回。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    if not ctx.click_first(CLAIM_LOCATORS, "立即领取"):
        items = ctx.snapshot_items()
        hit = find_text(items, ["立即领取"])
        if not ctx.tap_item(hit, "立即领取（OCR）"):
            ctx.defer_task(TASK["key"], "未找到立即领取按钮")
            return False

    branch, items = wait_branch(ctx)
    if branch == "success":
        ctx.return_to_level_page()
        return True

    if branch == "phone":
        if not has_phone(items):
            ctx.defer_task(TASK["key"], "手机号为空，跳过本轮")
            ctx.return_to_level_page()
            return False
        if not click_agreement(ctx, items):
            ctx.defer_task(TASK["key"], "未找到协议勾选框")
            ctx.return_to_level_page()
            return False
        if not ctx.click_first(CONFIRM_LOCATORS, "确认领取"):
            hit = find_text(ctx.snapshot_items(), ["确认领取"])
            if not ctx.tap_item(hit, "确认领取（OCR）"):
                ctx.defer_task(TASK["key"], "未找到确认领取按钮")
                ctx.return_to_level_page()
                return False
        branch, _ = wait_branch(ctx)
        if branch == "success":
            ctx.return_to_level_page()
            return True
        ctx.defer_task(TASK["key"], "确认领取后未识别成功状态")
        ctx.return_to_level_page()
        return False

    ctx.defer_task(TASK["key"], "福利券页面出现未知分支")
    ctx.return_to_level_page()
    return False
