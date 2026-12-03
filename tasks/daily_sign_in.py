import time

from .base import TaskRuntime

TASK = {
    "order": 1,
    "difficulty": 1,
    "key": "daily_sign_in",
    "name": "去日签打卡一次卡",
    "aliases": ["每日签到·领好礼", "日签卡"],
    "buttons": ["去打卡", "签到", "立即打卡", "已完成"],
    "reward": "+0.5天",
    "button": "去打卡",
    "kind": "free",
    "status": "todo",
}

BUTTON_LOCATORS = [
    {"text": "立即打卡"},
    {"textContains": "立即打卡"},
    '//*[@text="立即打卡" or @content-desc="立即打卡"]',
]


def wait_for_signin_page(ctx: TaskRuntime):
    """只有顶部标题或立即打卡按钮存在才算进入日签卡。"""
    for _ in range(ctx.max_loops):
        if ctx.locator_exists([{"text": "日签卡"}]):
            ctx.log_detail("已进入页面：日签卡")
            return True
        items = ctx.snapshot_items()
        top = any(
            "日签卡" in item["text"] and item["cy"] < ctx.device.window_size()[1] * 0.22
            for item in items
        )
        if top or any("立即打卡" in item["text"] for item in items):
            ctx.log_detail("已进入页面：日签卡")
            return True
        time.sleep(ctx.poll_delay)
    ctx.log_detail("未检测到日签卡页面")
    return False


def execute(ctx: TaskRuntime, row):
    """去打卡 -> 日签卡 -> 立即打卡 -> 直接返回任务页。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    if not wait_for_signin_page(ctx):
        return False
    if not ctx.click_first(BUTTON_LOCATORS, "立即打卡"):
        screen = ctx.device.screenshot(format="opencv") if ctx.device else None
        items = ctx.ocr(screen) if screen is not None else []
        hit = next((item for item in items if "立即打卡" in item["text"]), None)
        if not ctx.tap_item(hit, "立即打卡（OCR）"):
            ctx.log_detail("未找到立即打卡按钮")
            return False
    ctx.log_detail("已点击立即打卡，直接返回任务页确认状态")
    ctx.return_to_level_page()
    return True
