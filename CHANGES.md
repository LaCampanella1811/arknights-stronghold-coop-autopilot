# CHANGES — 相对上游 v8.3.1 (2.8.01) 的改动清单

- **基线（上游）**：bluenight258/arknights-stronghold-ai · Arknights Stronghold AI **V8.3.1 (2.8.01)**（MANIFEST 记录 commit `1e7b016af219c801c9c863fc6b22d7e15f9d4044`）
- **修改人**：LaCampanella1811（GitHub）
- **修改日期**：2026-12-24 ~ 2026-12-26
- **提取方式**：把上游 v8.3.1 便携包里的源码与上游仓库快照逐文件比对，只有下面这些文件被我们动过；其余文件（含 `web_ui.py`、`onnx_brain.py` 等 12 个带“便携版脱敏文案”差异的文件）都是上游便携包原样，不在本仓库内。

## 总览

| 文件（相对便携包根目录） | 类型 | 行数变化 | 一句话 |
| --- | --- | --- | --- |
| `ws_coop_loop.py` | 新增 | 325 行 | 联机全自动连刷启动器（触控增强 + 大厅闭环节点注入 + 无人值守前置） |
| `启动-卫戍协议联机全自动.bat` | 新增 | 10 行 | 双击启动 |
| `config/maa_option.json` | 新增 | 7 行 | MAA 运行选项（logging、save_on_error） |
| `stronghold_maa/agent/main.py` | 修改 | **+472 / −16**（31 个 hunk） | 挂机弹窗守卫、开机点屏、卡死看门狗、阵亡退观战、强制继续屏蔽失败动作、续局读名缓存等 |
| `stronghold_maa/agent/vision.py` | 修改 | **+39 / −2**（6 个 hunk） | 详情栏读名过滤联机左侧玩家列 + 调试打印 |
| `stronghold_maa/agent/alphaark_live.py` | 修改 | **+14 / −0**（4 个 hunk） | 详情读失败补点重读 + 记录 `_last_choice` |
| `patches/coop-autopilot.patch` | 参考 | 45 KB | 上面三个 py 文件相对上游源码快照的 unified diff |

> 三个被修改的 py 文件，上游仓库快照与便携包内的原始内容一致（`vision.py` 另带 2 处上游便携版脱敏文案差异，不属于本次改动）。`overlay/` 里放修改后的**完整文件**，覆盖即可使用。

---

## 1. `ws_coop_loop.py`（新增，2026-12-24 起，2026-12-25 21:36 最后更新）

启动方式：`runtime\python\python.exe -X utf8 -s -E ws_coop_loop.py`（默认参数 `--mode auto --play-mode coop --brain onnx --model alphaark --no-hotkeys`）。
不修改原版任何源码文件，只在 import `run_live` / `maa.controller` 后做运行时 monkeypatch 与节点注入：

### A. MuMu 多屏触控修复 + 触控增强（对齐 MAA `MumuExtras::touch_move`）
- MuMu 15 / Android 15 多屏：游戏在 display 2、桌面在 display 0；MaaTouch / Minitouch / AdbShell 的触控落 display 0 → 一敲就切桌面。因此 `_resolve_adb_input_methods` 对 `127.0.0.1:16384` 返回 `Input.EmulatorExtras`。
- MaaFramework 的 MuMu Extras 只有 `post_touch_down` / `post_touch_up`，`post_touch_move` 为空操作、`post_swipe` 只等于起点 down→up。
- 默认模式（`WS_TOUCH_MODE=mumu`）：
  - `post_touch_down` / `post_touch_up` → 原生 EmulatorExtras
  - `post_touch_move` → 再发一次原生 `post_touch_down`（同 contact）——同 MAA 源码 `MumuExtras::touch_move` 的做法「mumu 没有单独的 move，重复 touch_down 即可」
  - `post_swipe` → `down → 插值 down… → up` 合成（按 duration 插值，最多 16 步），返回 `_SyntheticJob`
- `WS_TOUCH_MODE=adbshell`：旧路径保底，全部走 `adb shell input -d 2 motionevent DOWN/MOVE/UP` / `swipe`，坐标 1280×720 × 1.25 → 1600×900。
- `_select_target`：多台 ADB 设备时固定选 `127.0.0.1:16384`。

### B. 联机大厅闭环节点（OCR + Click，注入 `Stronghold_AutoPlay.next`）
| 节点 | expected（OCR 文案） | ROI (1280×720) | 目标点击 / post_delay |
| --- | --- | --- | --- |
| `Stronghold_CoopLoopSwitchToCoopTab` | 独立模拟 | [960, 600, 300, 110] | (1146, 568) / 1800 ms |
| `Stronghold_CoopLoopEnterAlliance` | 同盟模拟 | [720, 588, 300, 124] | 文案中心 / 1800 ms |
| `Stronghold_CoopLoopCreateAlliance` | 创建同盟 | [700, 270, 560, 120] | 文案中心 / 2000 ms |
| `Stronghold_CoopLoopStartSearch` | 开始搜寻 | [940, 600, 340, 120] | 文案中心 / 2500 ms |
| `Stronghold_CoopLoopBackToAlliance` | 回到同盟 | [1010, 615, 270, 110] | 文案中心 / 2500 ms |

注入位置：`run_live._auto_flow_override` 包装；`play_mode == coop` 时把节点插到「进入卫戍协议活动（Stronghold_FlowEnterStrongholdEvent）」之后。
流程：`… → 活动首页 → 同盟模拟 → 创建同盟 → 开始搜寻 → 匹配路人 → 选策 → 准备就绪 → 整局托管 → 结算/阵亡 → 回到同盟 → 再次开始搜寻 → …`

### C. 无人值守前置 `_ensure_manual_control_unattended()`
- 启动时把 `stronghold_maa/debug/manual_control.json` 的 `paused → false`、`force_continue → true`。

### D. 选中设备 / 参数透传
- `run_live._select_target`、`run_live._resolve_adb_input_methods` 打补丁；`sys.argv` 默认 `--mode auto --play-mode coop --brain onnx --model alphaark --no-hotkeys`。

---

## 2. `stronghold_maa/agent/main.py`（修改 +472 / −16）

### 2.1 无人值守守卫（新增 3 个，每帧主循环里调用）
- **`_boot_screen_tap`**：START / 适龄提示（CADPA）画面自动点屏（12-24 加入）。
- **`_afk_popup_guard`**：挂机 / 违规弹窗自动点确认（词表含「多回合无操作，即将离开模拟」「违规/限制联合模拟」等）；实机触发记录：`[挂机弹窗] 检测到「多回合无操作，即将离开模拟」，已点确认 @(641,483) 留在局内`。
- **`_stuck_watchdog` + `_restart_game_app`**：连续 420 s 停在既非休整也非战斗、OCR 文字不变的未知画面 → `MuMuManager.exe control -v 0 app close/launch -pkg com.hypergryph.arknights.bilibili`；找不到 MuMuManager 退回 adb `am`；候选路径含 `%MUMU_MANAGER_PATH%`、`D:\Program Files\Netease\MuMu\nx_main\MuMuManager.exe` 等。
- **`_coop_leave_dead_spectate`**：联机阵亡后识别阵亡观战画面 → 退出观战 → 回大厅开下一局（12-25 实机：`[联机阵亡] 已退出阵亡观战…回大厅后交给 同盟模拟→创建同盟→开始搜寻 开下一局`）。

### 2.2 「强制继续」不白扔整回合（12-25 ~ 12-26 大改）
- 新增 `self._force_blocked_actions`（本回合失败动作类集合）、`self._force_continue_round` / `_force_continue_hits`；`_active_alpha_turn` 记当前 AlphaArk 回合对象。
- **`_force_blocked_ids_for_alpha_choice(alpha)`**：把 `alpha._last_choice` 映射成动作 id：
  - `equip` → `{ACT_EQUIP_DPS, ACT_EQUIP_TANK}`
  - `buy` / `offer` → `{ACT_BUY_START + slot}`
  - `level` → `{ACT_UPGRADE}`、`refresh` → `{ACT_REFRESH}`、`freeze` → `{ACT_FREEZE}`
  - `field`（落格） → `{ACT_PLACE_START + row * BOARD_COLS + col}`
- **`_handle_force_continue_turn_error(...)`**（新增 `alpha` 形参）：
  - 失败动作并入 `_force_blocked_actions`；`failed_ids & {ACT_REFRESH, ACT_FREEZE}` 时清 `_alpha_pending_shop = None`（避免重进回合立刻再抛「刷新后未确认扣款」）
  - 重试预算：`hit == 1` 或 `(fresh_ids and hit <= 5)` 或 `(not failed_ids and hit <= 2)` → 清遮罩、不暂停、重读继续；否则才 `_force_submit_ready_continue`
  - 进入新回合（round token 变化）或本回合正常收尾时清空 `_force_blocked_actions`
- `_execute_rest_turn_ocr_body`：`blocked_actions = {ACT_SELL_EQUIP} | set(self._force_blocked_actions)`。
- `_run_alpha_ark_rest_turn` 异常分支把 `alpha=self._active_alpha_turn` 传给强制继续处理。

### 2.3 续局重建 / 读名
- **`_resume_read_memo`**：同回合、同人口（`_state_round_token(st)`）下已确认读名的格子缓存；重建重试只补读未确认格；`resume_reading_ok()` 判定：装备须在 catalog 且 conf≥0.80 且 `panel_opened is not False`；干员须在 catalog 且 conf≥0.80 且 `panel_opened is not False`；召唤物 conf≥0.75。`inspect()` 结果命中缓存直接返回。
- 单格读名失败同格再补点最多 2 次（`actor._sleep(160)` 后重读）。
- **`inspect_point_via_detail`**：首帧 `reading.name` 为空（出场动画/过渡帧遮挡）→ 等 200 ms 补拍一帧 `read_detail_panel` 重读；失败日志打印 `panel_opened=… raw=…`。
- **换位 / 落格复核**：`rd_src is None or rd_src.name` 才算原格有干员（去掉了 `rd_src.panel_opened is not False or` 这个会被过渡帧噪声误触发的条件；两处）。

### 2.4 其它
- 朝向补滑节流 8 s → 2 s（`now_comp - last_comp < 2.0`）。
- `board_verify_mode` 默认值 `BOARD_VERIFY_MODE_FULL` → `BOARD_VERIFY_MODE_HIGH_RISK`（两处：默认状态 + 读取配置缺省），即默认只在高危格才点开详情复核，不再每回合全量点查 7~8 格。
- `from env import BOARD_COLS, BOARD_ROWS, NON_ELITE_EQUIPS`、`ACT_PLACE_START` 导入。
- 新增属性初始化：`_wait_stuck_sig/_since/_stage/_last_restart`、`_resume_read_memo`、`_force_continue_round/_hits`、`_force_blocked_actions/_round`。

---

## 3. `stronghold_maa/agent/vision.py`（修改 +39 / −2）

- **`read_detail_panel` 候选扫描**：过滤联机左侧玩家头像 / 生命值窄列（昵称 “Christine” 在 (20,308)-(92,330)，生命数值 x≈40、y≈279..470；曾被模糊匹配成干员「Miss.Christine」0.78）。
  - 按 1280×720 像素空间换算：`px = w / 1280.0`；`if b.cx <= 70.0 * px and 230.0 * px <= b.cy <= 520.0 * px: continue`
  - 反例备忘（代码注释里写明）：**不能**用 `base_scale`（1920×1080 基准，1280×720 时仅 0.667，阈值会缩成 cx≤46.7 / cy≥153，把「伊桑」cx≈40 整行滤掉）；**不能**按 `y < 250` 整片过滤（干员 / 装备详情标题美术字就在 x≈14–17、y≈180–183）。
- 调试打印（临时）：`[详情raw_matches]`（candidates 评估前打印 raw_matches 全量）、`[详情低置信调试]`（best_conf < 0.90）、`[详情无候选调试]`（无候选时打 panel_open / left_confirmed / diff_roi / text / boxes）。
- 文案脱敏（上游便携版同步）：L253 纠错表注释、L4282 文档串（「StrongholdAssistant/ 目录」→「外部目录」）。

---

## 4. `stronghold_maa/agent/alphaark_live.py`（修改 +14 / −0）

- `__init__` / `begin_rest_turn` / `step`：记录 `self._last_choice`（最近一次 `brain.decide` 选出的动作，异常中断时上层据此屏蔽失败动作类）。
- `_confirm`：读详情后若 `rd` 不是想要的类型 / 名字对不上 / 置信度 <0.80 / `panel_opened is False`，同目标补点重读最多 2 次（`actor._sleep(150)`），仍不符才走原判定（避免一次读名失败就抛「身份与原格不一致」→ 连挂两次把整回合跳过）。

---

## 5. 验证与实测记录（2026-12-24 ~ 12-26）

- 三个被改的 py 文件 + `ws_coop_loop.py` 均通过 `runtime\python\python.exe -X utf8 -m py_compile`。
- 实机（MuMu 多屏 + OCR 识图 + AlphaArk 模型）：
  - 12-24 晚：MuMu 触控增强上线；`ws_coop_loop` 注入节点跑通「同盟模拟 → 创建同盟 → 开始搜寻 → 选策 → 准备就绪 → 整局」；当日 20:19 有一局打到 R14（`最后休整回合 R14`）。
  - 12-25 夜 ~ 12-26 早连续运行（日志 `shmaa_live_1225i`，8954 行）：一局从 R1 一路打到 **R15 最终首领回合**（`[首领回合] R14 / R15 切换全员前压阵型 boss_push`），中间 18 次强制继续全部恢复、没有中止；同一进程自动开下一局，打到 R12（32 次强制继续）后自动回主页再开第 3 局。
  - 12-26：续局读名修复（`[续局重建] R5 … → [详情查名] 置信度=1.00`），挂机弹窗守卫实机再次命中。
- **尚未做到**：没有连续多局稳定通关的胜率统计，胜率仍在打磨。

## 6. 不在本仓库里的东西（上游便携包内容）

`runtime/`（约 989 MB Python 环境）、`stronghold_maa/` 的模型 / OCR 资源（约 265 MB）、`stronghold_rl_ai/`、`live_log_visualizer/`、`nana_placement/`、`docs/` 等原样文件，请从上游 Release `v8.3.1-2.8.01` 的 `StrongholdAI-V8.3.1-FullExperience-Portable-win64.zip` 获取。