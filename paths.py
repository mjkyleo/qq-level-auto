"""qq_level 独立项目路径解析。

设计目标：
  - 作为独立项目运行时，runtime 目录位于本项目根目录下。
  - 作为 mobileauto 子包运行时，仍可复用主项目的 runtime 目录。
  - 兼容 PyInstaller 打包后的路径解析。
"""

import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
# 独立项目：qq_level/runtime；主项目：../../runtime（由调用方按需覆盖）
RUNTIME_DIR = os.environ.get("QQ_LEVEL_RUNTIME_DIR", "").strip() or os.path.join(PROJECT_DIR, "runtime")

DEBUG_CLICKS_DIR = os.path.join(RUNTIME_DIR, "debug_clicks")
DEBUG_OCR_DIR = os.path.join(RUNTIME_DIR, "debug_ocr")
DEBUG_UI_DIR = os.path.join(RUNTIME_DIR, "debug_ui")
DEBUG_PHONE_DIR = os.path.join(RUNTIME_DIR, "debug_phone")
PAGE_DATA_DIR = os.path.join(RUNTIME_DIR, "page_data")
RULES_DIR = os.path.join(RUNTIME_DIR, "rules")
REPORTS_DIR = os.path.join(RUNTIME_DIR, "reports")


def ensure_runtime_dirs():
    for path in (
        RUNTIME_DIR,
        DEBUG_CLICKS_DIR,
        DEBUG_OCR_DIR,
        DEBUG_UI_DIR,
        DEBUG_PHONE_DIR,
        PAGE_DATA_DIR,
        RULES_DIR,
        REPORTS_DIR,
    ):
        os.makedirs(path, exist_ok=True)
