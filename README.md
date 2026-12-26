# 明日方舟 · 卫戍协议 联机「终极模拟」全自动连刷（Stronghold Coop Autopilot）

> **上游原项目**：[bluenight258 / arknights-stronghold-ai](https://github.com/bluenight258/arknights-stronghold-ai)
> **Arknights Stronghold AI — 《明日方舟》卫戍协议 V8.3.1 (2.8.01) · AlphaArk 高胜率实机工作台与 RL 训练框架**
> 原作者：bluenight258 及 Arknights Stronghold AI contributors（Copyright © 2026 Arknights Stronghold AI contributors，原创代码 **AGPL-3.0-only**）
>
> **本仓库**：只放我们（GitHub [@LaCampanella1811](https://github.com/LaCampanella1811)）在 **2026-12-24 ~ 12-26** 做的**联机全自动连刷改造**——新增 + 修改后的源码（`overlay/`，可直接覆盖上游便携包）+ 改动说明 + 参考 diff。
> 上游 1.25 GB 便携包（runtime / 模型权重 / OCR 资源）不在本仓库里，请到上游 Release 下载：**v8.3.1-2.8.01**（链接见下方「怎么用」）。许可与署名见 [NOTICE.md](NOTICE.md)、[LICENSE](LICENSE)。

---

## 一、这个项目实现了什么效果

**一句话：把上游只做「局内托管」的联机模式，改成了无人值守、一轮接一轮的联机全自动连刷器。**

在《明日方舟》卫戍协议的 **联机模式 · 终极模拟（最高难度）** 下，从进大厅 → 开局选策 → R1–R15 整局操作（买人 / 刷新 / 升营 / 落格 / 摆位 / 穿装 / 卖人）→ 结算 → 自动回大厅 → 开下一局，全程不用人碰，一个进程自己连跑多局。实机已经自动打到 **R15 最终首领回合**。

### 实机效果（2026-12-24 ~ 12-26 实测记录）

| 能力 | 实机表现 |
| --- | --- |
| **全自动连刷闭环** | 对局结束 → 返回主页 → 同盟模拟 → 创建同盟 → 开始搜寻 → 随机匹配路人 → `1/3 确认本局信息` → `2/3 选择策略` → `3/3 确定自选编队` → 准备就绪 → 整局托管 → 下一局。**单进程自动连跑多局**（12-25 夜 ~ 12-26 早连续运行日志：一局打完自动进下一局选策页；第 2 局结束自动回主页；接着第 3 局） |
| **联机 · 终极模拟实战** | AlphaArk（经济 v0.3.0 + 摆位与评分 v0.1.0）打「统御号令 band_ioleta」：**从 R1 一路打到 R15 最终首领回合**（`[首领回合] R14 / R15 切换全员前压阵型 boss_push`）。这一局路上遇到 **18 次**异常触发「强制继续」，全都自动恢复、没有中途放弃；同进程的下一局打到 R12（32 次强制继续），1224 还有一局打到 R14 |
| **阵亡不干看** | 联机阵亡后自动退出阵亡观战（修之前会一直停在观战画面看别人打）→ 回大厅 → 自动开下一局 |
| **挂机弹窗自动点掉** | 「多回合无操作，即将离开模拟」等挂机 / 违规提示自动点确认，留在局内继续打 |
| **开机点屏** | START / 适龄提示（CADPA）画面自动点屏进游戏 |
| **卡死自愈** | 未知画面卡住 420 秒 → 用 MuMuManager 关闭并重开明日方舟 → 自动接着打 |
| **MuMu 多屏触控增强** | 部署拖拽走 MAA 原生 EmulatorExtras（MuMu IPC，`display_id=2`），`move` = 重复 `finger_touch_down`（对齐 MAA 源码 `MumuExtras::touch_move`）；不再用 `adb shell input motionevent`（每条命令起一个 `app_process` 进程、百毫秒级，一次部署拖拽要好几秒，25 秒的联机休整期根本不够用） |
| **遇障「强制继续」不白扔整回合** | 不再一遇错就把整回合资金作废、直接点准备就绪：把刚失败的那一个动作（买某格 / 刷新 / 升营 / 落格某格 / 穿装…）在本回合内屏蔽，重读后模型改做别的动作，继续把钱花完、继续部署 |
| **中途重启可续局** | 进程重启后能从当前回合的 OCR 画面恢复棋盘（例：R10、m10、8 人口续局重建）接着打；读名加了防串扰 + 缓存，不会重建一次点七八格、读错一格就整轮重来 |

---

## 二、上游是谁、我们改了什么

### 上游（原作者）
- 项目：**Arknights Stronghold AI — 《明日方舟》卫戍协议 V8.3.1 (2.8.01)**
- 仓库：<https://github.com/bluenight258/arknights-stronghold-ai>
- 发布页 / 便携包：<https://github.com/bluenight258/arknights-stronghold-ai/releases/tag/v8.3.1-2.8.01>
- 许可：原创代码 **AGPL-3.0-only**；衍生组件含 **GPL-3.0-or-later**（Archettto/AlphaArk、sganggs/Stronghold-Protocol、c-x-b/arknights-live 等），AlphaArk 原模型权重 CC BY-NC 4.0。详见 [NOTICE.md](NOTICE.md) / [LICENSE](LICENSE)。
- 底座：MaaFramework（MaaAdbController / EmulatorExtras 触控 / OCR）、PP-OCRv4、ONNX Runtime、PySide6 等。
- 原版联机模式**只做局内托管**：不会自己重开房间、不会重排、阵亡后停在观战、遇障会暂停等人工。

### 我们的改动文件（都在 `overlay/`）

| 文件 | 类型 | 作用 |
| --- | --- | --- |
| `overlay/ws_coop_loop.py` | **新增** | 联机全自动连刷启动器：运行时给触控打 MuMu 增强补丁、给 AutoPlay 链注入 5 个联机大厅 OCR 点击节点、清无人值守状态。**不改原版任何源码文件** |
| `overlay/启动-卫戍协议联机全自动.bat` | **新增** | 双击启动（`runtime\python\python.exe -X utf8 -s -E ws_coop_loop.py`） |
| `overlay/config/maa_option.json` | **新增** | MAA 运行选项（打开 `logging` / `save_on_error`，方便排错） |
| `overlay/stronghold_maa/agent/main.py` | 修改（+472 / −16 行） | 挂机弹窗守卫、开机点屏、卡死看门狗、阵亡退观战、强制继续屏蔽失败动作、续局读名缓存… |
| `overlay/stronghold_maa/agent/vision.py` | 修改（+39 / −2 行） | 详情栏读名防「玩家昵称串成干员名」+ 调试打印 |
| `overlay/stronghold_maa/agent/alphaark_live.py` | 修改（+14 行） | 详情读失败补点重读 + 记录最近一次决策动作 |
| `patches/coop-autopilot.patch` | 参考 diff | 相对上游源码快照的 unified diff（45 KB），用来 review 我们改了什么 |

### 1) `ws_coop_loop.py` —— 不改原版源码，运行时打两个补丁

**A. MuMu 多屏触控增强（2026-12-24 实机验证）**

- 现场情况：MuMu 15 / Android 15 多屏，游戏在 display 2、桌面在 display 0。MaaTouch / Minitouch / AdbShell 的触控默认落 display 0 → 一点就切回桌面；只能走 MAA 的 EmulatorExtras（MuMu IPC，自带 display_id=2，毫秒级）。但 MaaFramework 的 MuMu 实现只有 `touch_down` / `touch_up`，`post_touch_move` 是空操作、`post_swipe` 等于起点 down→up。
- 我们的做法（**对齐 MAA 源码 `MumuExtras::touch_move` 的原话：「mumu 没有单独的 move，重复 touch_down 即可」**）：
  - `post_touch_down` / `post_touch_up` → MaaFramework 原生 EmulatorExtras
  - `post_touch_move` → 再发一次原生 `post_touch_down`（同 contact）
  - `post_swipe` → `down → 插值 down… → up` 合成（按 duration 插值步进）
  - 坐标直接传 1280×720 截图空间，MaaFramework 内部换算 ×1.25 到 1600×900
- `WS_TOUCH_MODE=adbshell` 可切回旧路径（全走 `adb shell input -d 2 motionevent …`，保底）。
- 多台 ADB 设备时固定选 `127.0.0.1:16384` 这一台（别的实例是用户自己的，不碰）。

**B. 联机大厅全自动闭环节点**（OCR 识别 + 点击，ROI 都用真机截图离线验证过；注入到 `Stronghold_AutoPlay` 的 `next` 链里）

| 节点 | 画面 | 动作 |
| --- | --- | --- |
| `Stronghold_CoopLoopSwitchToCoopTab` | 大厅停在个人模拟页（底部有「独立模拟」） | 点右下「联合模拟」页签 |
| `Stronghold_CoopLoopEnterAlliance` | 活动首页 | 点「同盟模拟」 |
| `Stronghold_CoopLoopCreateAlliance` | 选择同盟方式 | 点「创建同盟」 |
| `Stronghold_CoopLoopStartSearch` | 同盟房间 | 点「开始搜寻」 |
| `Stronghold_CoopLoopBackToAlliance` | 联机结算页 | 点「回到同盟」（原版 FlowReturnHome 的模板是单人结算页的，联机页对不上） |

> 说明：自建同盟（创建同盟 → 开始搜寻）与搜寻同盟本质上一样，都是随机匹配路人玩家，这里固定走「创建同盟」这条路。

**C. 无人值守前置**：启动时把 `debug/manual_control.json` 里 `paused→false`、`force_continue→true`（原版遇不确定状态会写 paused 停下等人工）。

### 2) `main.py` 改动（+472 / −16 行）

- **`_boot_screen_tap`**：START / 适龄提示（CADPA）画面自动点屏。
- **`_afk_popup_guard`**：挂机 / 违规提示（「多回合无操作，即将离开模拟」「违规/限制联合模拟」…）自动点确认，留在局内。
- **`_stuck_watchdog` + `_restart_game_app`**：连续 420 s 停在既非休整也非战斗、OCR 文字不变的未知画面 → `MuMuManager control app close/launch com.hypergryph.arknights.bilibili` 关掉重开；找不到 MuMuManager 退回 `adb shell am`；可用环境变量 `MUMU_MANAGER_PATH` 指定路径。
- **`_coop_leave_dead_spectate`**：联机阵亡后自动退出阵亡观战 → 回大厅，交给「同盟模拟 → 创建同盟 → 开始搜寻」开下一局。
- **「强制继续」不再白扔整回合**（`_force_blocked_ids_for_alpha_choice` / `_force_blocked_actions`）：
  - `alphaark_live.py` 记录最近一次决策 `_last_choice`；异常时把它映射成动作 id：`buy/offer → ACT_BUY_START+slot`、`refresh`、`freeze`、`level`（升营）、`equip`、`field`（落格 → `ACT_PLACE_START + row*COLS + col`）
  - 本回合内屏蔽这些动作，重进本回合后模型改做别的动作，**继续花完钱、继续部署**
  - 重试预算：`hit == 1`，或这轮新屏蔽了动作且 `hit <= 5`，或归不到具体动作的异常 `hit <= 2`，才会强点「准备就绪」
  - 刷新 / 冻结失败时顺手清掉 `_alpha_pending_shop` 挂起收据（否则重进回合立刻又抛「刷新后未确认扣款」，一路撞到 hit 3 把整回合点了就绪，实机白扔过 11 金）
  - 进入新一轮休整 / 本回合正常收尾时自动解除屏蔽，不会泄漏到后面的回合
- **续局重建**：`_resume_read_memo` —— 同一回合、同人口下已确认的格子不重复点查，重试只补读没确认的格子；单格读名失败同格再补点最多 2 次。
- **过渡帧噪声**：换位 / 落格复核时，只有 `rd_src.name` 非空才算原格有干员（`panel_opened` 无法确证 `False` 的过渡帧不会再被误判成「原格有人」）。
- **朝向补滑节流 8 s → 2 s**：提速后同格两次操作可能不足 8 秒，旧节流会把新一次落格的补滑误跳。
- **默认 `board_verify_mode = high_risk`**（默认改成高危才点查，不再每回合把 7~8 格全量点一遍，节省 25 秒联机休整期）。
- **详情查名补拍**：首帧没读出名字（出场动画 / 过渡帧遮挡）时等 200 ms 补拍一帧重读；失败日志带上 `panel_opened` / `raw`。

### 3) `vision.py` 改动（+39 / −2 行）

- 详情栏读名时过滤**联机左侧玩家列表的头像昵称 / 生命数值窄列**：玩家昵称 “Christine” 在 (20,308)-(92,330)，曾被模糊匹配成干员「Miss.Christine」(0.78)，把没读出名字的详情栏误判成有干员。
- 条件按 1280×720 像素空间换算（`px = w / 1280.0`）：`cx <= 70*px and 230*px <= cy <= 520*px` → 只滤左侧那条窄列。
  **不能按 `y < 250` 整片过滤**：干员 / 装备详情面板的标题美术字（伊桑 / 卡达 / 拉普兰德 / 镜匠 / 烈夏）就在 x≈14–17、y≈180–183，会被整片滤掉（12-26 踩过的回归）。
- 加了调试打印：`[详情低置信调试]` / `[详情无候选调试]` / `[详情raw_matches]`（临时，稳定后可删）。

### 4) `alphaark_live.py` 改动（+14 行）

- `_confirm`：详情栏读失败（`name=None` / 低置信）时补点重读最多 2 次——不再一次读失败就抛「身份与原格不一致」→ 连挂两次把整回合跳过。
- `_last_choice`：记录最近一次 `brain.decide` 选出的动作，异常中断时上层据此屏蔽失败动作类。

---

## 三、怎么用（overlay 覆盖上游便携包）

1. 到上游 Release 下载 **StrongholdAI-V8.3.1-FullExperience-Portable-win64.zip**（约 1.25 GB）：
   <https://github.com/bluenight258/arknights-stronghold-ai/releases/download/v8.3.1-2.8.01/StrongholdAI-V8.3.1-FullExperience-Portable-win64.zip>
   完整解压到一个可写目录（下面叫 `$APP`），先别急着开控制台。
2. 把本仓库 `overlay/` 里的文件**按相同相对路径**覆盖进 `$APP`：

   | overlay 里的文件 | 覆盖到 |
   | --- | --- |
   | `ws_coop_loop.py` | `$APP\ws_coop_loop.py` |
   | `启动-卫戍协议联机全自动.bat` | `$APP\启动-卫戍协议联机全自动.bat` |
   | `config/maa_option.json` | `$APP\config\maa_option.json` |
   | `stronghold_maa/agent/main.py` | `$APP\stronghold_maa\agent\main.py` |
   | `stronghold_maa/agent/vision.py` | `$APP\stronghold_maa\agent\vision.py` |
   | `stronghold_maa/agent/alphaark_live.py` | `$APP\stronghold_maa\agent\alphaark_live.py` |

3. 环境要求：
   - MuMu 模拟器（Android 15 多屏），游戏包名 `com.hypergryph.arknights.bilibili`，游戏在 display 2
   - ADB 端口 `127.0.0.1:16384`（多台 ADB 设备时固定选这台）
   - 游戏画面 1280×720 截图空间，设备 1600×900（脚本内 `×1.25` 换算）
4. 双击 `启动-卫戍协议联机全自动.bat`（可以右键发送快捷方式到桌面）。
   - 等价命令：`$APP\runtime\python\python.exe -X utf8 -s -E ws_coop_loop.py`
   - 默认参数：`--mode auto --play-mode coop --brain onnx --model alphaark --no-hotkeys`
   - 环境变量：`WS_TOUCH_MODE=adbshell` 切回旧触控路径（保底）；`MUMU_MANAGER_PATH=…\MuMuManager.exe` 指定 MuMuManager
5. 要停止：直接结束那个 python 进程即可。

---

## 四、目前已知的问题（还没修 / 下一步）

- **胜率还没到「稳定通关」**：实机最高打到 R15 最终首领回合，但还没有连续多局稳定通关的统计；下一步继续收口偶发异常、提一致性。
- 选策环节被抢选 / 被占用时会报「未找到可用开局策略，请手动选择」并中断，之后自动开局流程重点『准备就绪』仍能进局（多耗一步）。
- 联机「定悬赏目标」界面不主动选，等倒计时结束自动分配。
- 偶发「棋盘镜头或遮罩异常，未继续拖动」「部署复核时已离开休整期」（联机休整期 60 s / 限时收口，多次强制继续 + 重读容易耗尽）。
- 调试打印（`[详情低置信调试]` / `[详情无候选调试]` / `[详情raw_matches]`、main 的失败 `raw`/`panel_opened` 日志）还留在代码里，稳定后清理。
- `ws_coop_loop.py` 里的 ADB 地址 `127.0.0.1:16384`、MuMu 实例 0、MuMuManager 默认路径是按本机环境写死的（可用环境变量覆盖 MuMuManager 路径）。

---

## 五、目录结构

```
README.md              本文件（重点：实现了什么效果）
CHANGES.md             改动清单（文件级 + 逐条顺序说明）
NOTICE.md              上游许可与署名（原文保留）+ 本仓库修改声明
LICENSE                AGPL-3.0-only（上游原创代码）
LICENSES/GPL-3.0.txt   GPLv3 全文（上游衍生组件用）
overlay/               覆盖进上游 v8.3.1 便携包的文件（新增 + 修改后的完整文件）
  ws_coop_loop.py
  启动-卫戍协议联机全自动.bat
  config/maa_option.json
  stronghold_maa/agent/main.py
  stronghold_maa/agent/vision.py
  stronghold_maa/agent/alphaark_live.py
patches/coop-autopilot.patch   相对上游源码快照的参考 unified diff
```

---

## 六、许可与致谢

- 本仓库的修改部分沿用上游许可：**AGPL-3.0-only**（原创代码）/ **GPL-3.0-or-later**（Archettto/AlphaArk、sganggs/Stronghold-Protocol、c-x-b/arknights-live、YifanHere PR #16 等衍生组件）。原版权声明与第三方组件许可见 [NOTICE.md](NOTICE.md)、[LICENSE](LICENSE)、[LICENSES/GPL-3.0.txt](LICENSES/GPL-3.0.txt)。
- 感谢上游 [bluenight258 / arknights-stronghold-ai](https://github.com/bluenight258/arknights-stronghold-ai)，以及 [Archettto/AlphaArk](https://github.com/Archettto/alpha-ark)、[sganggs/Stronghold-Protocol](https://github.com/sganggs/Stronghold-Protocol)、[c-x-b/arknights-live](https://github.com/c-x-b/arknights-live) 等社区项目；自动化底座为 MaaFramework。
- 本项目为玩家自用非官方工具，仅用于学习 / 研究 / 个人娱乐；游戏数据、角色、图片、文字等素材归各自权利人（上海鹰角网络科技有限公司等）所有，不在软件授权范围内；请遵守游戏和相关平台的服务条款，勿用于商业用途。