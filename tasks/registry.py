from typing import Any

from . import (
    browse_qzone_feeds,
    daily_sign_in,
    get_vip_coupon,
    login_qfarm,
    publish_qzone_post,
    video_task,
    watch_10s_drama,
)
from .catalog import TASK_SPECS as CATALOG_SPECS

MODULES = {
    str(daily_sign_in.TASK["key"]): daily_sign_in,
    str(browse_qzone_feeds.TASK["key"]): browse_qzone_feeds,
    str(login_qfarm.TASK["key"]): login_qfarm,
    str(video_task.TASK["key"]): video_task,
    str(get_vip_coupon.TASK["key"]): get_vip_coupon,
    str(watch_10s_drama.TASK["key"]): watch_10s_drama,
    str(publish_qzone_post.TASK["key"]): publish_qzone_post,
}

def _merge_spec(spec):
    """目录管理状态字段，模块补充执行字段（如 aliases/buttons）。"""
    merged = dict(spec)
    module = MODULES.get(spec["key"])
    if module:
        for key, value in dict(module.TASK).items():
            merged.setdefault(key, value)
    return merged


TASK_SPECS = [_merge_spec(spec) for spec in CATALOG_SPECS]


def get_executor(key) -> Any:
    module = MODULES.get(str(key))
    return getattr(module, "execute", None) if module else None
