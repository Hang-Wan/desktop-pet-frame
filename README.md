# 桌宠小助手 🐋

一只住在桌面上的鲸鱼娘小助手：透明置顶窗口、动画互动、提醒、日程记录，
可选接入大模型聊天。全部本地运行，数据只存在你自己的电脑上。

## 创作与 AI 协作

本项目是**人与 AI 的协作作品**：
用于测试本地部署模型的ai小型模型的任务能力。

- **创作人 / Owner**：Hang-Wan
- **AI 共同创作者**：Qwen4（qwen4-35b-a3b-ultra）· Strata 桌面代理环境

## 快速开始

1. 双击 **`启动桌宠.bat`**（或命令行运行 `.venv\Scripts\pythonw.exe main.py`）
2. 宠物会出现在屏幕右下角，并跟你打招呼
3. 系统托盘会有一个小鲸鱼图标（右键它也有菜单）

> 首次使用请确认已安装依赖：项目自带 `.venv` 虚拟环境（PySide6 等已装好）。
> 如果换电脑使用，运行：`python -m venv .venv` 然后 `.venv\Scripts\pip install -r requirements.txt`

## 互动方式

| 操作 | 效果 |
| --- | --- |
| 单击 | 摸摸她（开心/害羞反应，偶尔说话） |
| 快速连点 3 下 | 傲娇生气 😤 |
| 双击 | 打开输入条，聊天 / 下指令 |
| 按住拖动 | 拎起来到处放（她会随拖动方向倾斜、晕头转向；位置自动记住） |
| 右键 | 菜单：说话、添加提醒、查看日程、喂小鱼干、表演动作（分类点播）、形象、设置、退出 |
| 放置不动 | 带位移动作（float/walk）的形象会自己散步；书桌场景这类"坐定"形象安静待着；空闲久了会自发碎碎念；10 分钟后犯困入睡（入睡/睡醒带专属动画），睡着时偶尔说梦话 |

## 指令列表（双击宠物后输入）

**提醒**
- `提醒我 5分钟后 喝水`
- `提醒我 明天早上9点 开会`
- `晚上8点提醒我 看电影`（时间放前面也行）
- `查看提醒` ／ `取消提醒 喝水`（按关键词取消）

**日程**
- `记录日程：明天下午3点 产品评审`（也支持 `记一下 周五 团建`）
- `今天日程` ／ `明天日程` ／ `未来日程`
- `删除日程 露营`

**其他**
- `现在几点` ／ `今天几号`
- `吃小鱼干` ／ `喝奶茶` ／ `唱歌` ／ `跳舞` ／ `去睡觉`
- `帮助`（看全部功能）
- 接入大模型后，任何聊天内容都会由她来回应

支持的时间写法：`N分钟/小时/天/周后`、`半小时后`、`今天/明天/后天/大后天`、
`周X/星期X`（含“下周五”）、`早上/上午/中午/下午/晚上/凌晨 + N点(M分/半)`。

提醒触发时：气泡提示 + Windows 托盘通知 + 提示音（可在 config.json 关闭）。
应用关闭期间错过的提醒，下次启动时会告诉你。

## 自定义形象

所有形象放在 `assets/pets/` 下，每个形象一个文件夹（“形象包”），右键菜单可随时切换。

内置形象（右键 → 形象 可随时切换）：
- **鲸鱼娘·Live2D**（当前默认）：Live2D 模型 © [氵六青](https://space.bilibili.com/11272072)（无偿分享），
  角色形象：上善无形「溟月」原作 + ZipZipPipe 女仆鲸鱼娘二次设计，素材按 **CC BY-NC-SA 4.0 非商业**许可
  （完整许可链与署名见 `assets/pets/whale_girl_live2d/PROVENANCE.md` / `AUTHORS.md`）。
  16 个动作由 `tools/live2d-capture/` 无头渲染管道从 Cubism 模型逐帧确定性捕获
  （动作/表情/呼吸/物理原生顺滑，真 alpha 无抠图伪影）
- **鲸鱼娘·小蓝**（webm 抠图动画版）：素材 © [yanzwzz / dsh-whale-girl-pet](https://github.com/yanzwzz/dsh-whale-girl-pet)，MIT 许可（见 `assets/LICENSE-whale-girl-MIT.txt`）；帧序列由 `tools/convert_animations.py` 从 webm 抠黑底生成（**仓库不含其帧文件**，304MB，运行该脚本即可再生）
- **像素小鲸鱼**（像素画版，无压缩噪声、alpha 完美）：像素画 © [lhh010 / dsh-ui-whale](https://github.com/lhh010/dsh-ui-whale)，BSD 3-Clause（见 `assets/pets/pixel_whale/LICENSE.txt`）；由 `tools/make_pixel_pack.py` 从 `assets/pixel-src/whale-frames.json` 像素数据直接渲染，重新生成即可
- **鲸鱼娘·大肥鱼**（dsh-pet 素材版，115 个动作）：动画 © [PC2005-cloud / dsh-pet](https://github.com/PC2005-cloud/dsh-pet)，角色形象「大肥鱼」**CC BY-NC-SA 4.0**（完整许可链见 `assets/PROVENANCE-dsh-pet.md`）；
  帧序列由 `tools/convert_dsh_animations.py` 从 VP9-alpha webm 原尺寸转出（libvpx-vp9 解真实 alpha、
  全局框裁剪保角色缩放一致、不降采样；**仓库不含源 webm 与帧文件**，私人用途不推送）。
  该包带完整事件编排：点击回应池、碎碎念/梦话动画、三段式睡觉、移动池、"吃白饭"五段玩法、分类表演菜单

### 制作自己的形象包

1. 在 `assets/pets/` 下新建文件夹，如 `my_cat`
2. 建子目录 `frames/<动作名>/`，每个动作放一组 PNG 序列帧，命名 `f000.png、f001.png…`
   （建议透明背景、各动作尺寸一致，宽度 200~400px）
3. 写 `assets/pets/my_cat/pet.json`：

```json
{
  "id": "my_cat",
  "name": "我的小猫",
  "credit": "素材作者/来源说明",
  "frame_width": 220,
  "fps": 12,
  "facing": "front",
  "actions": {
    "idle":  { "dir": "frames/idle",  "loop": true },
    "happy": { "dir": "frames/happy", "loop": false }
  }
}
```

- **`idle` 是必须的**（待机循环）；其他动作缺失时会自动跳过对应功能。
- **`facing`**（可选）：未镜像时角色朝向，`"left"` / `"right"` / `"front"`（默认）。
  散步移动时程序按它自动镜像，保证角色"脸朝移动方向"。侧视角素材务必填对。
- 内置形象用到的动作名：`idle happy shy angry drag think sleep sleepy yawn stretch eat
  bento tea bubble walk float watch sign startle sneeze cube hum work peek wallet spin
  clean tail_slap nap_startled`。你的包提供哪些，程序就用哪些。
- 改完重启桌宠（或右键→形象 直接切换）。

### 修改人设

编辑根目录 **`persona.json`**（名字、性格、说话风格），大模型聊天和自我介绍都会用它。

## 接入大模型（可选）

右键宠物 → **设置…**，填写：

| 项 | 示例 |
| --- | --- |
| API 地址 | DeepSeek：`https://api.deepseek.com/v1`；OpenAI：`https://api.openai.com/v1`；本地 Ollama：`http://localhost:11434/v1` |
| 模型名 | `deepseek-chat` ／ `gpt-4o-mini` ／ `qwen2.5:7b` 等 |
| API Key | 你的 key（只保存在本机 config.json） |

勾选“启用大模型对话”后保存即可。提醒/日程等任务指令始终本地解析，不消耗 API。

## 配置文件一览

| 文件 | 作用 |
| --- | --- |
| `config.json` | 形象选择、大小、大模型设置、行为开关（声音/散步/问候/动画速度 anim_speed） |
| `persona.json` | 角色人设（名字、性格、说话风格） |
| `data/reminders.json` | 提醒记录 |
| `data/schedule.json` | 日程记录 |
| `data/state.json` | 窗口位置等运行时状态 |

## 开机自启（可选）

按 `Win + R` 输入 `shell:startup` 回车，把 `启动桌宠.bat` 的**快捷方式**放进去。

## 技术说明

- Python 3.12 + PySide6（Qt），透明无边框置顶窗口（`Qt.Tool`，不占任务栏）
- 动画为 PNG 帧序列，按需加载 + LRU 缓存，内存占用可控；动作切换带交叉淡化过渡
- Live2D 素材管道：`tools/live2d-capture/`（puppeteer-core + 系统 Chrome 无头渲染，
  确定性逐帧步进 Cubism 模型；支持动作与表情两类任务，`node capture.mjs [任务名...]` 运行）
- 命令解析为本地正则规则（`pet/brain.py`），大模型仅作闲聊兜底（OpenAI 兼容接口，
  推理模型请把设置里 max_tokens 调大）
- 素材转换工具：`tools/convert_animations.py`（需要 av/numpy/scipy/pillow，venv 里已装好；
  把 `assets/source-webm/` 下的 webm 转成透明帧序列，黑背景自动抠除）；
  `tools/convert_dsh_animations.py`（dsh-pet 的 VP9-alpha webm → 原尺寸透明帧，
  需 imageio-ffmpeg 提供带 libvpx-vp9 的 ffmpeg；`--report` 可重新统计包围盒定裁剪框）
- 指令解析测试：`tools/test_brain.py`；交互回归测试：`tools/test_interactions.py`

## 许可

**代码**（`pet/`、`main.py`、`tools/` 等）：[MIT](LICENSE) © 2026 Hang-Wan & Qwen4（AI 共同创作者）

**美术素材**按各自来源许可分发，**均不可商用**：

| 素材 | 许可 | 版权 / 来源 |
| --- | --- | --- |
| 鲸鱼娘·Live2D 模型及派生帧 | CC BY-NC-SA 4.0（非商业） | Live2D 绑定：氵六青；角色形象：上善无形「溟月」原作 + ZipZipPipe 女仆鲸鱼娘二创 —— 完整许可链见 `assets/pets/whale_girl_live2d/PROVENANCE.md` / `AUTHORS.md` |
| 鲸鱼娘·小蓝 webm 源素材 | MIT | [yanzwzz / dsh-whale-girl-pet](https://github.com/yanzwzz/dsh-whale-girl-pet) |
| 鲸鱼娘·大肥鱼 webm 源素材（dsh-pet） | CC BY-NC-SA 4.0（形象「大肥鱼」；私人使用不传播） | [PC2005-cloud / dsh-pet](https://github.com/PC2005-cloud/dsh-pet) —— 许可链与署名见 `assets/PROVENANCE-dsh-pet.md` |
| 像素小鲸鱼 | BSD 3-Clause | [lhh010 / dsh-ui-whale](https://github.com/lhh010/dsh-ui-whale) |
| Live2D 运行时（pixi / cubism4 / core） | MIT / Live2D Redistributable Code | 见 `assets/live2d-src/PROVENANCE.md` |

## 常见问题

- **输入条打不了字？** 先双击宠物激活窗口，再点输入框。
- **提醒没有声音？** config.json → `behavior.sound` 改为 `false`。
- **动画觉得慢/太快？** config.json → `behavior.anim_speed`（1.0=原速实时，1.5=更活泼，0.5=舒缓），改完重启桌宠。
- **宠物跑到屏幕外？** 删除 `data/state.json` 后重启，她会回到右下角。
- **想退出？** 右键宠物或托盘图标 → 退出。
- **两个实例？** 已做单实例锁，重复启动会提示“已经在运行”。
