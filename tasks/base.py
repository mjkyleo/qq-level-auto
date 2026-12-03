import time
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class TaskRuntime:
    """任务模块可复用的运行时能力，避免任务之间互相依赖。"""

    navigator: Any
    device: Any
    ocr: Callable[..., Any]
    tap_item: Callable[..., Any]
    click_first: Callable[..., Any]
    locator_exists: Callable[..., Any]
    return_to_level_page: Callable[..., Any]
    defer_task: Callable[..., Any]
    log: Callable[..., Any]
    log_detail: Callable[..., Any]
    log_result: Callable[..., Any]
    max_loops: int = 20
    poll_delay: float = 0.1

    def snapshot_items(self):
        screen = self.device.screenshot(format="opencv") if self.device else None
        return self.ocr(screen) if screen is not None else []

    def wait_for_stable_page(self, tokens=(), max_loops=None):
        """等待目标页面稳定；tokens 命中或连续两帧一致即认为完成。"""
        loops = max_loops or self.max_loops
        last_signature = None
        stable = 0
        for _ in range(loops):
            items = self.snapshot_items()
            signature = tuple(sorted(
                item["text"] for item in items if item.get("score", 0) >= 0.7
            ))[:30]
            token_hit = any(
                token in item["text"] for item in items for token in tokens
            )
            if signature == last_signature or token_hit:
                stable += 1
            else:
                stable = 0
            if stable >= 2:
                self.log_detail("目标页面已稳定")
                return True
            last_signature = signature
            time.sleep(self.poll_delay * 2)
        self.log_detail("目标页面稳定检测超时")
        return False
