"""QQ 等级「额外活跃」任务总目录（统一管理全部任务状态）。

所有任务（含 VIP/付费任务）都登记在这里，由 TASK_SPECS 统一管理：
  - 是否启用执行：enabled
  - 是否已有执行模块：implemented
  - 任务类型（免费/VIP/活动）：kind
  - 页面实测完成状态：status（done / todo）
  - 未完成按钮 / 完成后按钮：button / done_button

执行逻辑放在独立模块（tasks/*.py），由 registry.py 映射执行器，runner.py 只做调度。
未实现或无需自动化的任务也可以先登记，不必创建对应 py 文件。

状态说明：
  kind     free=免费任务 / vip=会员付费相关 / activity=活动榜单类
  enabled  True 时 runner 才会尝试调度（仍需 implemented 且已注册执行器）
  status   done=页面实测已完成 / todo=页面实测未完成
  note     补充说明（如 VIP 需手动开通、暂不实现等）

2026-12-03 页面实测：24 项任务，7 项已实现并启用，其余登记但暂不启用。
"""

TASK_SPECS = [
    # ===== VIP / 付费相关（需手动开通，脚本不自动付费，enabled=False）=====
    {"order": 1, "key": "vip_super_member_monthly", "name": "QQ超级会员连续包月特权", "reward": "可增加0.2天，开通后次日生效", "button": "去完成", "done_button": "已完成", "kind": "vip", "enabled": False, "implemented": False, "status": "todo", "note": "需开通 QQ 超级会员连续包月，付费任务不启用"},
    {"order": 2, "key": "vip_big_member_monthly", "name": "QQ大会员连续包月特权专享", "reward": "可增加0.5天，开通超级包月后失效", "button": "去完成", "done_button": "已完成", "kind": "vip", "enabled": False, "implemented": False, "status": "todo", "note": "需开通 QQ 大会员连续包月，付费任务不启用"},
    {"order": 3, "key": "vip_big_member_super_monthly", "name": "QQ大会员超级包月身份专享", "reward": "获得1天额外加速，开通次日生效", "button": "去完成", "done_button": "已完成", "kind": "vip", "enabled": False, "implemented": False, "status": "todo", "note": "需开通 QQ 大会员超级包月，付费任务不启用"},
    {"order": 4, "key": "vip_svip_star", "name": "SVIP-STAR开通用户专享", "reward": "可增加0.5天", "button": "去完成", "done_button": "已完成", "kind": "vip", "enabled": False, "implemented": False, "status": "todo", "note": "需开通 SVIP-STAR，付费任务不启用"},
    {"order": 19, "key": "vip_yellow_diamond_monthly", "name": "黄钻连续包月专享特权", "reward": "可增加0.1天，开通次日生效", "button": "去完成", "done_button": "已完成", "kind": "vip", "enabled": False, "implemented": False, "status": "todo", "note": "需开通黄钻连续包月，付费任务不启用"},
    {"order": 24, "key": "vip_svip26_anniversary", "name": "SVIP26周年庆礼包专享加速", "reward": "次日生效，已加速0.0天，最高4天", "button": "去完成", "done_button": "已完成", "kind": "vip", "enabled": False, "implemented": False, "status": "todo", "note": "需 SVIP26 周年庆礼包，付费/资格相关，不启用"},

    # ===== 活动 / 榜单类 =====
    {"order": 18, "key": "supreme_board_reward", "name": "至尊榜限定加速奖励", "reward": "可增加1天，次日生效", "button": "去完成", "done_button": "已完成", "kind": "activity", "enabled": False, "implemented": False, "status": "todo", "note": "榜单限定奖励，依赖排名，暂不启用"},
    {"order": 17, "key": "level_pass_task", "name": "等级战令奖励任务+0.2~0.7天", "reward": "次日生效，已加速0.0天，最高0.7天", "button": "去完成", "done_button": "已完成", "kind": "activity", "enabled": False, "implemented": False, "status": "todo", "note": "战令类活动，暂不启用"},
    {"order": 20, "key": "create_mini_game_arena", "name": "创建小游戏擂台并取得成绩", "reward": "+0.5天", "button": "已完成", "done_button": "已完成", "kind": "activity", "enabled": False, "implemented": False, "status": "done", "note": "当前页面已完成，暂不实现；后续可能变化再优化"},

    # ===== 免费任务：已实现并启用 =====
    {"order": 8, "key": "daily_sign_in", "name": "去日签打卡一次卡", "reward": "+0.5天", "button": "去打卡", "done_button": "已完成", "kind": "free", "enabled": True, "implemented": True, "status": "done"},
    {"order": 14, "key": "browse_qzone_feeds", "name": "浏览十条空间好友动态", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": True, "implemented": True, "status": "done"},
    {"order": 10, "key": "login_qfarm", "name": "每日登录QQ经典农场", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": True, "implemented": True, "status": "done"},
    {"order": 12, "key": "video_task", "name": "完成视频任务获得加速时长", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": True, "implemented": True, "status": "done", "note": "广告任务：等待「xx秒后可获得奖励」结束，出现「获得奖励」后退出"},
    {"order": 11, "key": "get_vip_coupon", "name": "去QQ会员福利社领福利券", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": True, "implemented": True, "status": "done", "note": "免费领券任务（非付费开通），未知分支会延后重试"},
    {"order": 21, "key": "watch_10s_drama", "name": "看10秒漫剧", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": True, "implemented": True, "status": "done", "note": "漫剧任务：等待「xx秒后奖励」结束，与广告任务区分"},
    {"order": 16, "key": "publish_qzone_post", "name": "参与盲盒签并成功发布至空间", "reward": "+0.5天", "button": "去完成", "done_button": "已领取", "kind": "free", "enabled": True, "implemented": True, "status": "done", "note": "完成态按钮为「已领取」；流程：保存并发布 -> 私密 -> 发表 -> 继续"},

    # ===== 免费任务：已登记但尚未实现（暂不启用，无对应 py 文件）=====
    {"order": 5, "key": "continuous_login", "name": "连续登录QQ", "reward": "可加0.5天，已连续登录1193天", "button": "已完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "done", "note": "登录即自动累计，无需脚本操作"},
    {"order": 6, "key": "add_friend", "name": "加一位好友", "reward": "已增加0.0天，每日加速上限1.5天", "button": "去添加", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "需添加好友，暂不启用"},
    {"order": 7, "key": "publish_qzone_text", "name": "发布一条空间说说", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "与盲盒签为不同任务；暂不启用，待确认流程"},
    {"order": 9, "key": "read_free_novel", "name": "去看免费小说", "reward": "看3分钟增加0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "看3分钟增加0.5天，暂不实现"},
    {"order": 13, "key": "try_mini_game", "name": "体验任一款小游戏15s", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "体验小游戏15秒，暂不实现"},
    {"order": 15, "key": "listen_music_coins", "name": "听歌领金币兑换加速", "reward": "+0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "听歌领金币，暂不实现"},
    {"order": 22, "key": "member_site_sign_in", "name": "会员官网连续签到奖励", "reward": "签到第6天、第13天可获得加速", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "官网签到奖励，暂不实现"},
    {"order": 23, "key": "yuanbao_experience", "name": "去元宝体验技能", "reward": "提问1次，增加0.5天", "button": "去完成", "done_button": "已完成", "kind": "free", "enabled": False, "implemented": False, "status": "todo", "note": "元宝提问体验，暂不实现"},
]
