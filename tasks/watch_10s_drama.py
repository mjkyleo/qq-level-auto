import re
import time

from .base import TaskRuntime

TASK = {
    "order": 10,
    "difficulty": 4,
    "key": "watch_10s_drama",
    "name": "看10秒漫剧",
    "aliases": ["漫剧", "短剧"],
    "buttons": ["去完成", "已完成"],
    "reward": "+0.5天",
    "button": "去完成",
    "kind": "free",
    "status": "todo",
}

PAGE_TOKENS = ("后奖励", "剧场", "榜单", "推荐", "漫剧")
REWARD_TOKENS = ("已奖励", "奖励已领", "领取成功")
COUNTDOWN_PATTERN = re.compile(r"(\d+)\s*s\s*后奖励")


def parse_countdown(text):
    match = COUNTDOWN_PATTERN.search(text)
    return int(match.group(1)) if match else None


def wait_drama_done(ctx: TaskRuntime, default_seconds=10, max_wait=40):
    """等待漫剧页倒计时结束；不使用广告任务的“后可获得奖励”规则。"""
    start = time.monotonic()
    deadline = start + max_wait
    page_at = None
    countdown_at = None
    countdown_seconds = None

    while time.monotonic() < deadline:
        now = time.monotonic()
        items = ctx.snapshot_items()
        texts = [item["text"] for item in items]

        if page_at is None and any(token in text for text in texts for token in PAGE_TOKENS):
            page_at = now
            ctx.log_detail("漫剧页已就绪")

        current_seconds = None
        for text in texts:
            seconds = parse_countdown(text)
            if seconds is not None:
                current_seconds = seconds
                if countdown_at is None:
                    countdown_at = now
                    countdown_seconds = seconds
                    deadline = max(deadline, now + seconds + 10)
                    ctx.log_detail(f"漫剧倒计时：{seconds}s")

        if any(token in text for text in texts for token in REWARD_TOKENS):
            ctx.log_detail("检测到漫剧奖励完成提示")
            return True

        if current_seconds is None and countdown_at is not None:
            if now - countdown_at >= countdown_seconds + 2:
                ctx.log_detail("漫剧倒计时已结束")
                return True

        if current_seconds is None and page_at is not None and now - page_at >= default_seconds:
            ctx.log_detail(f"漫剧观看约 {now - page_at:.1f}s")
            return True

        time.sleep(ctx.poll_delay)

    ctx.log_detail("漫剧等待结束，按返回键继续")
    return False


def execute(ctx: TaskRuntime, row):
    """点去完成 -> 等待漫剧倒计时结束 -> 返回任务页。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    wait_drama_done(ctx)
    ctx.return_to_level_page()
    return True
