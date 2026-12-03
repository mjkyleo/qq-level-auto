from .base import TaskRuntime

TASK = {
    "order": 6,
    "difficulty": 3,
    "key": "login_qfarm",
    "name": "每日登录QQ经典农场",
    "aliases": ["QQ经典农场", "经典农场"],
    "buttons": ["去完成", "已完成"],
    "reward": "+0.5天",
    "button": "去完成",
    "kind": "free",
    "status": "todo",
}

READY_TOKENS = ("QQ经典农场", "经典农场", "登录完成", "登录成功")


def execute(ctx: TaskRuntime, row):
    """去完成 -> 等待登录页面稳定 -> 直接返回任务页。"""
    if not ctx.navigator.click_task(row, TASK["name"]):
        return False
    ctx.wait_for_stable_page(READY_TOKENS)
    ctx.return_to_level_page()
    return True
