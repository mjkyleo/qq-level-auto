import re
import time

from .base import TaskRuntime

TASK = {
    "order": 7,
    "difficulty": 4,
    "key": "video_task",
    "name": "完成视频任务获得加速时长",
    "aliases": ["视频广告", "看广告视频"],
    "buttons": ["去完成", "已完成"],
    "reward": "+0.5天",
    "button": "去完成",
    "kind": "free",
    "status": "todo",
}

AD_TOKENS = ("后可获得奖励", "获得奖励", "广告")
COUNTDOWN_PATTERN = re.compile(r"(\d+)\s*s\s*后")


def parse_countdown(text):
    match = COUNTDOWN_PATTERN.search(text)
    return int(match.group(1)) if match else None


def reward_ready(text):
    """倒计时中的“26s 后可获得奖励”不算完成，只有“获得奖励”才算。"""
    if "获得奖励" not in text:
        return False
    if "后可获得奖励" in text:
        return False
    return parse_countdown(text) is None


def wait_ad_reward(ctx: TaskRuntime, max_wait=90):
    """实时读取倒计时，结束后返回“获得奖励”状态。"""
    start = time.monotonic()
    deadline = start + max_wait
    saw_ad = False

    while time.monotonic() < deadline:
        items = ctx.snapshot_items()
        texts = [item["text"] for item in items]

        if any(token in text for text in texts for token in AD_TOKENS):
            saw_ad = True

        for text in texts:
            seconds = parse_countdown(text)
            if seconds is not None:
                deadline = max(deadline, time.monotonic() + seconds + 8)

        reward_item = next((item for item in items if reward_ready(item["text"])), None)
        if reward_item:
            ctx.log_detail("广告已结束，出现获得奖励状态")
            return reward_item

        time.sleep(ctx.poll_delay)

    if saw_ad:
        ctx.log_detail("广告倒计时等待结束，尝试关闭广告")
    else:
        ctx.log_detail("未明确识别广告页，退出处理")
    return None


def close_ad(ctx: TaskRuntime, reward_item=None):
    """点击“获得奖励”胶囊右侧的 X；失败则按返回键。"""
    if reward_item:
        x2 = reward_item.get("x2") or (reward_item.get("cx", 0) + 80)
        close_x = x2 + 16
        close_y = reward_item.get("cy", 0)
        if ctx.tap_item(
            {"cx": close_x, "cy": close_y, "text": "广告关闭按钮"},
            "关闭广告",
        ):
            return True
    if ctx.device:
        ctx.device.press("back")
        ctx.log_detail("使用返回键退出广告")
        return True
    return False


def execute(ctx: TaskRuntime, row):
    """点去完成 -> 等广告结束 -> 关闭广告 -> 返回任务页。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    reward_item = wait_ad_reward(ctx)
    close_ad(ctx, reward_item)
    ctx.return_to_level_page()
    return True
