import time

from .base import TaskRuntime

TASK = {
    "order": 5,
    "difficulty": 3,
    "key": "publish_qzone_post",
    "name": "参与盲盒签并成功发布至空间",
    "aliases": ["盲盒签"],
    "buttons": ["去完成", "已完成", "已领取"],
    "reward": "+0.5天",
    "button": "去完成",
    "kind": "free",
    "status": "todo",
}

SAVE_PUBLISH_LOCATORS = [
    {"text": "保存并发布"},
    {"textContains": "保存并发布"},
    '//*[@text="保存并发布" or @content-desc="保存并发布"]',
]
PERMISSION_LOCATORS = [
    {"textContains": "权限设置"},
    '//*[@text="权限设置" or @content-desc="权限设置"]',
]
PRIVATE_LOCATORS = [
    {"text": "私密"},
    '//*[@text="私密"]',
]
DONE_LOCATORS = [
    {"text": "完成"},
    '//*[@text="完成"]',
]
PUBLISH_LOCATORS = [
    {"text": "发表"},
    '//*[@text="发表"]',
]
CONTINUE_LOCATORS = [
    {"text": "继续"},
    '//*[@text="继续"]',
]

WRITE_TOKENS = ("写说说", "发表", "权限设置", "这一刻的想法")
PERMISSION_TOKENS = ("谁能看见", "QQ好友", "私密", "仅自己可见")
PRIVATE_OK_TOKENS = ("仅自己可见", "私密")
PUBLISH_DIALOG_TOKENS = ("你已添加标签", "公开权限", "继续")
PERMISSION_ENTRY_TOKENS = ("权限设置", "权限", "谁可见", "谁能看见")


def find_text(items, tokens):
    return next(
        (item for item in items if any(token in item["text"] for token in tokens)),
        None,
    )


def wait_for(ctx: TaskRuntime, tokens, max_loops=None):
    loops = max_loops or ctx.max_loops
    for _ in range(loops):
        items = ctx.snapshot_items()
        if find_text(items, tokens):
            return items
        time.sleep(ctx.poll_delay)
    return None


def click_or_defer(ctx, locators, label, key, reason, tokens=None):
    ok = ctx.click_first(locators, label)
    if not ok:
        items = ctx.snapshot_items()
        hit = find_text(items, tokens or [label])
        ok = ctx.tap_item(hit, label)
    if not ok:
        ctx.defer_task(key, reason)
        return False
    time.sleep(0.4)
    return True


def close_keyboard(ctx):
    ctx.device.press("back")
    ctx.log_detail("尝试关闭手机键盘")


def execute(ctx: TaskRuntime, row):
    """盲盒签 -> 保存并发布 -> 设为私密 -> 发表。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False

    if not wait_for(ctx, ["保存并发布"]):
        ctx.defer_task(TASK["key"], "未进入盲盒签结果页")
        return False
    if not click_or_defer(ctx, SAVE_PUBLISH_LOCATORS, "保存并发布",
                          TASK["key"], "未找到保存并发布按钮"):
        return False

    if not wait_for(ctx, WRITE_TOKENS):
        ctx.defer_task(TASK["key"], "未进入写说说页面")
        return False

    close_keyboard(ctx)
    if not wait_for(ctx, WRITE_TOKENS):
        ctx.defer_task(TASK["key"], "关闭键盘后离开写说说页面")
        return False

    width, height = ctx.device.window_size()
    permission_hit = None
    for attempt in range(5):
        permission_hit = find_text(ctx.snapshot_items(), PERMISSION_ENTRY_TOKENS)
        if permission_hit:
            break
        ctx.device.swipe(
            width // 2,
            int(height * (0.55 - attempt * 0.05)),
            width // 2,
            int(height * (0.30 - attempt * 0.04)),
            0.3,
        )
        ctx.log_detail(f"向下滚动查找权限设置（第 {attempt + 1} 次）")
        time.sleep(ctx.poll_delay * 2)
    if not permission_hit:
        ctx.defer_task(TASK["key"], "未找到权限设置")
        return False
    if not ctx.click_first(PERMISSION_LOCATORS, "点权限设置") and not ctx.tap_item(permission_hit, "点权限设置（OCR）"):
        ctx.defer_task(TASK["key"], "权限设置点击失败")
        return False
    time.sleep(0.4)

    if not wait_for(ctx, PERMISSION_TOKENS):
        ctx.defer_task(TASK["key"], "未进入谁能看见页面")
        return False
    if not click_or_defer(ctx, PRIVATE_LOCATORS, "私密", TASK["key"], "未找到私密选项"):
        return False
    if not click_or_defer(ctx, DONE_LOCATORS, "完成", TASK["key"], "未找到完成按钮"):
        return False

    if not wait_for(ctx, PRIVATE_OK_TOKENS, max_loops=10):
        ctx.defer_task(TASK["key"], "权限未变为私密/仅自己可见")
        return False
    ctx.log_detail("权限已确认为私密/仅自己可见")
    if not click_or_defer(ctx, PUBLISH_LOCATORS, "发表", TASK["key"], "未找到发表按钮"):
        return False

    items = wait_for(ctx, PUBLISH_DIALOG_TOKENS, max_loops=15)
    if items:
        ctx.log_detail("发表后出现提示弹窗，尝试点击继续")
        click_or_defer(ctx, CONTINUE_LOCATORS, "继续", TASK["key"], "未找到继续按钮")

    ctx.return_to_level_page()
    return True
