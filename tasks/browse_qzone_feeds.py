import time

from .base import TaskRuntime

TASK = {
    "order": 2,
    "difficulty": 2,
    "key": "browse_qzone_feeds",
    "name": "浏览十条空间好友动态",
    "aliases": ["空间好友动态", "好友动态"],
    "buttons": ["去完成", "已完成"],
    "reward": "+0.5天",
    "button": "去完成",
    "kind": "free",
    "status": "todo",
}

READY_TOKENS = ("好友动态", "QQ空间", "空间动态")
PAGE_TOKENS = ("账号信息", "额外活跃", "今日加速")


def wait_for_qzone_page(ctx: TaskRuntime):
    """确认已离开任务页并进入空间动态页。"""
    for _ in range(ctx.max_loops):
        items = ctx.snapshot_items()
        texts = [item["text"] for item in items]
        if any(token in text for text in texts for token in READY_TOKENS):
            return True
        if not any(token in text for text in texts for token in PAGE_TOKENS):
            return True
        time.sleep(ctx.poll_delay)
    ctx.log_detail("未明确识别空间动态页，仍按页面已切换处理")
    return False


def scroll_pages(ctx: TaskRuntime, pages=10):
    """按整页比例向下滚动，模拟浏览动态。"""
    width, height = ctx.device.window_size()
    for index in range(pages):
        ctx.device.swipe(width // 2, int(height * 0.82),
                         width // 2, int(height * 0.18), 0.35)
        ctx.log_detail(f"向下滚动 {index + 1}/{pages} 页")
        time.sleep(ctx.poll_delay)


def execute(ctx: TaskRuntime, row):
    """点去完成 -> 滚动约 10 页 -> 返回任务页。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    wait_for_qzone_page(ctx)
    scroll_pages(ctx, 10)
    ctx.return_to_level_page()
    return True
