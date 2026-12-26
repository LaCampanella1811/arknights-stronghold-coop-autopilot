# -*- coding: utf-8 -*-
"""
卫戍协议 · 联机（终极模拟）全自动逐轮连刷启动器
=====================================================
用法（一般由同目录的 .bat / 桌面快捷方式调起）:
    runtime\\python\\python.exe -X utf8 -s -E ws_coop_loop.py
    (不带参数时默认: --mode auto --play-mode coop --brain onnx --model alphaark --no-hotkeys)

本脚本不改 StrongholdMAA 原版任何源码文件，只在运行时做两件事:

A. MuMu 多屏触控修复（2026-12-24 实测）:
   MuMu 15 / Android 15 把游戏放在 display 2、桌面在 display 0：
   - MaaTouch / Minitouch / AdbShell 点击落 display 0 → 一敲就切回桌面；
   - EmulatorExtras（MuMu IPC，自带 display_id=2）点击正常、截屏 12ms，但 touch_move 是空操作；
   - 所以：点击走 EmulatorExtras，swipe / touch_down-move-up 走 `adb shell input -d 2 …`
     （坐标按 1280x720 截图空间 ×1.25 → 1600x900 设备空间）；
   - 多台 ADB 设备时固定选 127.0.0.1:16384 这台（其它实例是用户自己的，不碰）。

B. 联机大厅闭环（原版联机只做局内托管，不会自己重开房间/重排）:
   在 Stronghold_AutoPlay 的 next 链里插入三个 OCR 点击节点（ROI/文案已用真机截图离线验证）:
     Stronghold_CoopLoopEnterAlliance   活动首页  → 点「同盟模拟」
     Stronghold_CoopLoopCreateAlliance  选择同盟方式 → 点「创建同盟」
     Stronghold_CoopLoopStartSearch     同盟房间  → 点「开始搜寻」
   这样：对局结算 → 返回主页 → 同盟模拟 → 创建同盟 → 开始搜寻 → 匹配路人 → 1/3 → … → 下一局，
   一轮接一轮无限循环。（自建同盟与搜寻同盟都是随机匹配路人，两条路等价，这里固定走建房这条路）
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

APP_ROOT = Path(__file__).resolve().parent          # …\StrongholdAI-V8.3.1-FullExperience-Portable
SM_ROOT = APP_ROOT / "stronghold_maa"
TARGET_ADDRESS = "127.0.0.1:16384"
SCALE = 1600.0 / 1280.0                             # 截图 1280x720 → 设备 1600x900

if str(SM_ROOT) not in sys.path:
    sys.path.insert(0, str(SM_ROOT))
os.chdir(SM_ROOT)

# ---------------------------------------------------------------- A. 触控：MuMu 触控增强（2026-12-24 20:20）
# 背景：
#   MuMu 15 / Android 15 多屏：游戏在 display 2、桌面在 display 0；
#   MaaTouch / Minitouch / AdbShell 的触控默认落 display 0 → 一点就切桌面，
#   所以输入方式必须是 EmulatorExtras（MuMu IPC，自带 display_id=2；截屏 12ms、点击 13ms）。
#   但 MaaFramework 的 MuMuPlayerExtras 只实现了 touch_down / touch_up（nemu_input_event_finger_touch_down/up），
#   post_touch_move 是空操作、post_swipe 只等于起点 down→up —— 所以之前把 down/move/up/swipe 全退回
#   `adb shell input -d 2 motionevent …`：每条命令都要起一个 app_process 进程（百毫秒级），
#   一次 drag_with_hold = down + 6×move + up 共 8 条命令、一次部署两段拖拽（落格 + 定朝向）→ 要好几秒，
#   25s 的联机休整期根本不够用（R3/R5/R8/R9/R10/R11/R12 的「剩余约 Ns 不足以…」都是这么超时的）。
#
# 现在（对齐 MAA 源码 src/MaaCore/Controller/MumuExtras.cpp 的「MuMu 触控增强」）：
#   MAA 的 MumuExtras::touch_move 就是「重复 touch_down 同一 contact」：
#       // mumu 没有单独的 move，重复 touch_down 即可
#       bool MumuExtras::touch_move(int contact, int x, int y) { return touch_down(contact, x, y); }
#   MuMu 的 external_renderer_ipc.dll 也确实只有 nemu_input_event_finger_touch_down / _up（没有 move）。
#   所以：post_touch_down / post_touch_up 用 MaaFramework 原生 EmulatorExtras（毫秒级），
#        post_touch_move 改成再发一次原生 post_touch_down（同 contact）；
#        post_swipe 用 down → 插值 down… → up 合成（坐标直接传 1280x720 截图空间，MaaFramework 内部换算 ×1.25）。
#   WS_TOUCH_MODE=adbshell 可切回旧的 `input -d 2 motionevent` 路径（保底）。

import time as _time  # noqa: E402
import maa.controller as _mc  # noqa: E402

WS_TOUCH_MODE = os.environ.get("WS_TOUCH_MODE", "mumu").strip().lower()
_ORIG_TOUCH_DOWN = _mc.Controller.post_touch_down
_ORIG_TOUCH_UP = _mc.Controller.post_touch_up


class _SyntheticJob:
    """同步触控的假 Job：actions._touch 只用到 wait() / succeeded。"""
    __slots__ = ("_ok",)

    def __init__(self, ok: bool = True) -> None:
        self._ok = ok

    @property
    def succeeded(self) -> bool:
        return self._ok

    def wait(self):
        return self


if WS_TOUCH_MODE == "adbshell":
    # 旧路径（保底）：全部走 `adb shell input -d 2 …`，坐标按 1280x720 → 1600x900 ×1.25 换算。
    _last = {"x": 800, "y": 450}

    def _scaled(x, y):
        return int(round(x * SCALE)), int(round(y * SCALE))

    def _post_swipe(self, x1, y1, x2, y2, duration, contact=0, pressure=1):
        X1, Y1 = _scaled(x1, y1)
        X2, Y2 = _scaled(x2, y2)
        d = int(duration) if duration else 300
        return self.post_shell(f"input -d 2 swipe {X1} {Y1} {X2} {Y2} {d}", 20000)

    def _post_touch_down(self, x, y, contact=0, pressure=1):
        X, Y = _scaled(x, y)
        _last["x"], _last["y"] = X, Y
        return self.post_shell(f"input -d 2 motionevent DOWN {X} {Y}", 20000)

    def _post_touch_move(self, x, y, contact=0, pressure=1):
        X, Y = _scaled(x, y)
        _last["x"], _last["y"] = X, Y
        return self.post_shell(f"input -d 2 motionevent MOVE {X} {Y}", 20000)

    def _post_touch_up(self, contact=0):
        return self.post_shell(f"input -d 2 motionevent UP {_last['x']} {_last['y']}", 20000)

    _mc.Controller.post_swipe = _post_swipe
    _mc.Controller.post_touch_down = _post_touch_down
    _mc.Controller.post_touch_move = _post_touch_move
    _mc.Controller.post_touch_up = _post_touch_up
else:
    # MuMu 触控增强：全部走 MuMu IPC 原生 finger_touch_down / _up，move = 再发一次 down。
    def _mumu_touch_down(self, x, y, contact=0, pressure=1):
        return _ORIG_TOUCH_DOWN(self, x, y, contact, pressure)

    def _mumu_touch_move(self, x, y, contact=0, pressure=1):
        # MAA MumuExtras::touch_move 同款：mumu 没有单独的 move，重复 touch_down 同一 contact 即可
        return _ORIG_TOUCH_DOWN(self, x, y, contact, pressure)

    def _mumu_touch_up(self, contact=0):
        return _ORIG_TOUCH_UP(self, contact)

    def _mumu_swipe(self, x1, y1, x2, y2, duration, contact=0, pressure=1):
        duration = max(1, int(duration or 1))
        steps = max(2, min(16, duration // 16 or 2))
        t0 = _time.monotonic()
        _ORIG_TOUCH_DOWN(self, x1, y1, contact, pressure).wait()
        for i in range(1, steps):
            t = i / steps
            cx = int(round(x1 + (x2 - x1) * t))
            cy = int(round(y1 + (y2 - y1) * t))
            _ORIG_TOUCH_DOWN(self, cx, cy, contact, pressure).wait()
            delay = t0 + duration * t / 1000.0 - _time.monotonic()
            if delay > 0:
                _time.sleep(delay)
        _ORIG_TOUCH_DOWN(self, x2, y2, contact, pressure).wait()
        delay = t0 + duration / 1000.0 - _time.monotonic()
        if delay > 0:
            _time.sleep(delay)
        _ORIG_TOUCH_UP(self, contact).wait()
        return _SyntheticJob(True)

    _mc.Controller.post_swipe = _mumu_swipe
    _mc.Controller.post_touch_down = _mumu_touch_down
    _mc.Controller.post_touch_move = _mumu_touch_move
    _mc.Controller.post_touch_up = _mumu_touch_up

import run_live  # noqa: E402
from agent.coop_support import PLAY_MODE_COOP, normalize_play_mode  # noqa: E402


def _select_target(preference, windows, devices):
    if preference in ("auto", "adb") and devices:
        for d in devices:
            if str(getattr(d, "address", "")) == TARGET_ADDRESS:
                print(f"[WS-PATCH] 选中 MuMu 实例 {TARGET_ADDRESS}（共 {len(devices)} 台 ADB 设备）", flush=True)
                return "adb", d
        if len(devices) > 1:
            return "", None
        return "adb", devices[0]
    if preference in ("auto", "win32") and windows:
        return "win32", windows[0]
    return "", None


_orig_resolve = run_live._resolve_adb_input_methods


def _resolve_adb_input_methods(target_obj):
    if str(getattr(target_obj, "address", "")) == TARGET_ADDRESS:
        from maa.controller import MaaAdbInputMethodEnum as Input

        print(
            f"[WS-PATCH] 触控 = EmulatorExtras (MuMu IPC, display_id=2) · WS_TOUCH_MODE={WS_TOUCH_MODE}"
            + (" · 触控增强：move=重复 finger_touch_down" if WS_TOUCH_MODE != "adbshell" else " · 旧路径 input motionevent"),
            flush=True,
        )
        return Input.EmulatorExtras
    return _orig_resolve(target_obj)


run_live._select_target = _select_target
run_live._resolve_adb_input_methods = _resolve_adb_input_methods

# ---------------------------------------------------------------- B. 联机大厅闭环
COOP_LOOP_NODES: dict[str, Any] = {
    "Stronghold_CoopLoopSwitchToCoopTab": {
        "doc": "联机循环：卫戍协议大厅若停在个人模拟页（底部有『独立模拟』按钮，无『同盟模拟』），点右下『联合模拟』页签切到联机大厅",
        "recognition": "OCR",
        "expected": "独立模拟",
        "roi": [960, 600, 300, 110],
        "action": "Click",
        "target": [1146, 568],
        "post_delay": 1800,
        "next": ["Stronghold_AutoPlay"],
    },
    "Stronghold_CoopLoopEnterAlliance": {
        "doc": "联机循环：活动首页 OCR 命中『同盟模拟』→ 点击进入选择同盟方式",
        "recognition": "OCR",
        "expected": "同盟模拟",
        "roi": [720, 588, 300, 124],
        "action": "Click",
        "post_delay": 1800,
        "next": ["Stronghold_AutoPlay"],
    },
    "Stronghold_CoopLoopCreateAlliance": {
        "doc": "联机循环：选择同盟方式页 OCR 命中『创建同盟』→ 点击创建同盟房间",
        "recognition": "OCR",
        "expected": "创建同盟",
        "roi": [700, 270, 560, 120],
        "action": "Click",
        "post_delay": 2000,
        "next": ["Stronghold_AutoPlay"],
    },
    "Stronghold_CoopLoopStartSearch": {
        "doc": "联机循环：同盟房间页 OCR 命中『开始搜寻』→ 点击开始匹配路人",
        "recognition": "OCR",
        "expected": "开始搜寻",
        "roi": [940, 600, 340, 120],
        "action": "Click",
        "post_delay": 2500,
        "next": ["Stronghold_AutoPlay"],
    },
    "Stronghold_CoopLoopBackToAlliance": {
        "doc": "联机循环：联机结算页 OCR 命中『回到同盟』→ 点击回到同盟房间（原版 FlowReturnHome 的 ROI/模板是单人的，联机结算页对不上）",
        "recognition": "OCR",
        "expected": "回到同盟",
        "roi": [1010, 615, 270, 110],
        "action": "Click",
        "post_delay": 2500,
        "next": ["Stronghold_AutoPlay"],
    },
}


def _load_base_autoplay_next() -> list[str]:
    p = SM_ROOT / "resource" / "base" / "pipeline" / "stronghold.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    return list(data["Stronghold_AutoPlay"]["next"])


_orig_auto_flow = run_live._auto_flow_override


def _auto_flow_override_with_coop_loop(auto_next, common, *, at_opening=False, play_mode="solo"):
    nodes = _orig_auto_flow(auto_next, common, at_opening=at_opening, play_mode=play_mode)
    if auto_next and normalize_play_mode(play_mode) == PLAY_MODE_COOP:
        base_next = _load_base_autoplay_next()
        new_next: list[str] = []
        for name in base_next:
            new_next.append(name)
            # 插在「进入卫戍协议活动」之后（离窗口/等待节点远一点，避免被兜底节点抢先）
            if name == "Stronghold_FlowEnterStrongholdEvent":
                for extra in COOP_LOOP_NODES:
                    if extra not in new_next:
                        new_next.append(extra)
        for extra in COOP_LOOP_NODES:
            if extra not in new_next:
                new_next.append(extra)
        nodes["Stronghold_AutoPlay"] = {"next": new_next}
        for name, node in COOP_LOOP_NODES.items():
            nodes.setdefault(name, dict(node))
    return nodes


run_live._auto_flow_override = _auto_flow_override_with_coop_loop

DEFAULT_ARGS = [
    "--mode", "auto",
    "--play-mode", "coop",
    "--brain", "onnx",
    "--model", "alphaark",
    "--no-hotkeys",
]


def _ensure_manual_control_unattended() -> None:
    """无人值守前置：清掉上次留下的 paused 遮罩，并打开「遇障强制继续」。

    StrongholdMAA 遇不确定状态会写 paused=true 停下等人工（如 18:15 的三连回核失败）。
    全自动连刷时没人盯着：force_continue=true 时它的兜底是「清遮罩重读→仍不行就强点准备就绪跳过该回合」。
    """
    p = SM_ROOT / "debug" / "manual_control.json"
    data: dict[str, Any] = {}
    try:
        if p.is_file():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = raw
    except Exception:
        data = {}
    changed = False
    if data.get("paused"):
        data["paused"] = False
        changed = True
    if not data.get("force_continue"):
        data["force_continue"] = True
        changed = True
    if changed:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print("[WS-COOP-LOOP] manual_control.json: paused→False, force_continue→True（无人值守·遇障强制继续）", flush=True)


if __name__ == "__main__":
    _ensure_manual_control_unattended()
    args = sys.argv[1:] or DEFAULT_ARGS
    sys.argv = [str(SM_ROOT / "run_live.py"), *args]
    print("[WS-COOP-LOOP] 联机全自动逐轮连刷：结算→返回主页→同盟模拟→创建同盟→开始搜寻→下一局", flush=True)
    try:
        raise SystemExit(run_live.main())
    except SystemExit:
        raise
    except Exception:
        import traceback

        traceback.print_exc()
        raise SystemExit(1)