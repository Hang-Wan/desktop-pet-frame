# -*- coding: utf-8 -*-
"""把 dsh-pet 的 VP9-alpha webm 动画转成透明 PNG 帧序列（原始分辨率，不降采样）。

源素材：© PC2005-cloud/dsh-pet · github.com/PC2005-cloud/dsh-pet
形象原型「大肥鱼」：CC BY-NC-SA 4.0（署名·非商业·相同方式共享）
本转换仅供私人学习研究，不分发。

要点：
- webm 是 VP9-alpha（alpha 平面藏在第二层），原生 vp9 解码器会丢 alpha，
  必须用 libvpx-vp9 解码器（ffmpeg -c:v libvpx-vp9）才能拿到真实透明通道。
- 两遍法：第一遍（--report）解码统计每个动作的角色包围盒 → 定一个全局裁剪框；
  第二遍按全局框裁剪出帧。全局框 = 所有动作同一裁剪 → 角色缩放全程一致，
  动作切换不跳大小；极夸张的特效动作（放烟花等）边缘会被轻微裁掉，属预期取舍。
- 帧率跟随源（24fps），不重采样；不做任何缩放（原始精细度）。

用法:
    python tools/convert_dsh_animations.py --report        # 第一遍：只统计包围盒
    python tools/convert_dsh_animations.py                 # 全量转换 + 写 pet.json
    python tools/convert_dsh_animations.py --bbox 180,50,460,330   # 指定裁剪框
    python tools/convert_dsh_animations.py --only 吃西瓜,放烟花    # 只转指定动作（不重写 pet.json）
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "source-webm-dsh"
OUT = ROOT / "assets" / "pets" / "dsh_whale"

# ---------------- 动作契约映射：源文件名(不含扩展名) -> 形象包动作键 ----------------
# 契约动作（app.py/brain.py 按英文名触发）用英文键；其余动作直接用中文名做键。
CONTRACT = {
    "待机呼吸休闲": "idle",
    "点击回应-开心跃动": "happy",
    "点击回应-害羞惊讶": "shy",
    "点击回应-傲娇生气": "angry",
    "被鼠标拖拽悬空反馈": "drag",
    "工作状态-思考冒泡": "think",
    "睡觉-循环": "sleep",
    "睡觉-开始": "sleep_start",
    "睡觉-起来": "sleep_end",
    "原地小憩沉眠": "sleepy",
    "哈欠连天": "yawn",
    "超大伸懒腰": "stretch",
    "吃白饭": "eat",
    "吃午餐": "bento",
    "吃冰淇淋融化": "tea",
    "鲸鱼吐泡泡特效": "bubble",
    "螃蟹走路": "walk",
    "原地漂浮踏步": "float",
    "工作状态-原地踱步张望": "watch",
    "轻快记录": "sign",
    "被吓一跳": "startle",
    "原地专心玩魔方": "cube",
    "悠闲哼歌": "hum",
    "写代码": "work",
    "东张西望": "peek",
    "收红包": "wallet",
    "小幅度原地360度旋转展示": "spin",
    "晨间刷牙": "clean",
    "用鲸鱼尾巴拍打地面": "tail_slap",
    "打瞌睡被惊醒": "nap_startled",
}

# 循环播放的动作（其余播完自动回 idle）
LOOPING = {"idle", "sleep"}

# 随机链分类（镜像 dsh-pet config.jsonc 的 categories + 权重；键 = 动作键）
CATEGORIES = [
    ("小动作", [
        "悠闲哼歌", "超大伸懒腰", "原地敲击桌面互动", "原地重力下蹲压缩", "哈欠连天",
        "原地小憩沉眠", "女仆屈膝礼仪", "被吓一跳", "小幅度原地360度旋转展示",
        "偷吃零食被抓住", "用鲸鱼尾巴拍打地面", "打瞌睡被惊醒", "照镜子", "整体换装试色",
        "轻快记录", "写代码", "摇扇纳凉", "晨间刷牙",
    ]),
    ("玩耍", [
        "原地专心玩魔方", "原地蹲下玩玩具汽车", "鲸鱼吐泡泡特效", "原地跳跃抓碎头顶物品",
        "玩游戏气急败坏", "玩水枪", "小提琴演奏", "蓝鲸现世", "优雅女仆舞", "轻快摇摆舞",
        "可爱宅舞", "吹气球", "动物环绕", "放风筝", "拆礼物", "变鸽子", "扑克魔术",
        "抽陀螺", "吹笛子", "蝴蝶蜜蜂环绕头顶开花", "撸猫", "凭空生花", "骑木马",
        "三球抛接", "踢毽子", "下五子棋", "荡秋千",
    ]),
    ("吃什么", [
        "吃白饭", "大口吃零食", "吃Token", "吃早餐", "吃午餐", "吃晚餐", "吃冰淇淋融化",
        "吃大闸蟹", "吃糖葫芦", "吃长寿面", "吃西瓜", "涮火锅",
    ]),
    ("时节", [
        "被落叶淹没", "中秋赏月吃月饼", "堆雪人", "放烟花", "吃粽子", "吃年糕", "吃青团",
        "吃腊八粥", "吃重阳糕", "收红包", "写福字", "穿针乞巧", "舞狮头", "讨糖南瓜灯",
        "插茱萸赏菊", "放河灯", "萌化小幽灵", "装点圣诞树", "放孔明灯", "吃汤圆", "吃饺子",
    ]),
    ("文字", [
        "是啊，吃什么", "深度思考碎碎念",
    ]),
    # 以下是 dsh-pet 里按事件触发的动画，不进随机链，单独给右键菜单入口：
    ("工作状态", [
        "工作状态-忙碌点按", "工作状态-清点归档", "工作状态-雀跃庆祝",
        "工作状态-垂头叹气冒汗", "碰撞回应-眩晕扶额",
    ]),
    ("余额", [
        "余额-钱袋满溢", "余额-金袋叮当", "余额-钱袋如常", "余额-数金皱眉",
        "余额-袋空如洗", "余额-分文不剩",
    ]),
]
AMBIENT_WEIGHTS = {"小动作": 20, "玩耍": 20, "吃什么": 16, "时节": 14, "文字": 10}

# 事件池（镜像 dsh-pet 的点击/碎碎念/移动/吃白饭玩法）
POOLS = {
    "click": ["点击回应-开心跃动", "点击回应-害羞惊讶", "点击回应-傲娇生气",
              "点击回应-挠痒咯咯笑", "点击回应-元气挥手"],
    "move": [
        {"a": "螃蟹走路", "face": "left"},      # 预览确认：侧身朝左
        {"a": "原地漂浮踏步", "face": None},    # 正面踏步，不镜像
        {"a": "原地左转奔跑", "face": "left"},  # 预览确认：朝左奔跑
    ],
    "baifan": ["开心小跑", "侧身急躁跑", "期待开饭", "吃饭·碗饭", "吃饭团"],
    "whisper": ["碎碎念-擦桌碎碎念", "碎碎念-发呆碎碎念", "碎碎念-对屏碎碎念"],
}


def key_of(stem: str) -> str:
    return CONTRACT.get(stem, stem)


def all_stems() -> list:
    return sorted(p.stem for p in SRC.glob("*.webm"))


def validate_mapping() -> list:
    """校验映射表与磁盘文件一一对应，返回问题列表。"""
    problems = []
    stems = set(all_stems())
    mapped = set(CONTRACT) | {s for _, members in CATEGORIES for s in members} \
        | {s for pool in POOLS.values() for s in
           ([pool] if isinstance(pool, str) else
            [m["a"] if isinstance(m, dict) else m for m in pool])}
    for s in stems - mapped:
        problems.append(f"未映射的源文件: {s}")
    for s in mapped - stems:
        problems.append(f"映射表里多出的条目(磁盘上没有): {s}")
    return problems


def ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe(src: Path):
    """用 PyAV 读源参数（不解码）：宽、高、fps。"""
    import av
    with av.open(str(src)) as c:
        s = c.streams.video[0]
        fps = float(s.average_rate) if s.average_rate else 24.0
        return s.codec_context.width, s.codec_context.height, fps


def decode_rgba(src: Path, w: int, h: int):
    """libvpx-vp9 解码 → (H,W,4) uint8 帧生成器（真实 alpha）。"""
    import numpy as np
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
           "-c:v", "libvpx-vp9", "-i", str(src),
           "-f", "rawvideo", "-pix_fmt", "rgba", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    size = w * h * 4
    try:
        while True:
            buf = p.stdout.read(size)
            if not buf or len(buf) < size:
                break
            yield np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 4)
        err = p.stderr.read().decode("utf-8", "replace").strip()
        if p.wait() != 0 and err:
            print(f"  [warn] ffmpeg stderr: {err[:200]}", flush=True)
    finally:
        if p.poll() is None:
            p.kill()
        p.stdout.close()
        p.stderr.close()


def bbox_of(frame, thresh: int = 16):
    """alpha 通道的非透明包围盒 (x0,y0,x1,y1)；全透明返回 None。"""
    import numpy as np
    a = frame[:, :, 3] > thresh
    if not a.any():
        return None
    ys, xs = np.nonzero(a)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def run_report(stems: list):
    """第一遍：统计每个动作的包围盒与全局并集。"""
    import numpy as np  # noqa: F401
    union = None
    rows = []
    for stem in stems:
        src = SRC / f"{stem}.webm"
        w, h, fps = probe(src)
        n = 0
        box = None
        for i, frame in enumerate(decode_rgba(src, w, h)):
            n += 1
            bb = bbox_of(frame)
            if bb:
                box = bb if box is None else (
                    min(box[0], bb[0]), min(box[1], bb[1]),
                    max(box[2], bb[2]), max(box[3], bb[3]))
        if box:
            union = box if union is None else (
                min(union[0], box[0]), min(union[1], box[1]),
                max(union[2], box[2]), max(union[3], box[3]))
        rows.append((stem, n, fps, box))
        print(f"{stem:<24} {n:>4}帧 @{fps:>4.1f}fps  bbox={box}", flush=True)
    print("\n=== 全局并集 ===")
    print("union:", union)
    if union:
        print(f"尺寸: {union[2]-union[0]} x {union[3]-union[1]}")
    # 各动作 bbox 的分布，帮助判断 outliers
    widths = sorted((r[3][2]-r[3][0]) for r in rows if r[3])
    heights = sorted((r[3][3]-r[3][1]) for r in rows if r[3])
    if widths:
        print(f"单动作宽度分布: min={widths[0]} p50={widths[len(widths)//2]} max={widths[-1]}")
        print(f"单动作高度分布: min={heights[0]} p50={heights[len(heights)//2]} max={heights[-1]}")
    print("\n建议裁剪框(并集+6%边距, 方形):")
    if union:
        cx, cy = (union[0]+union[2])/2, (union[1]+union[3])/2
        side = int(max(union[2]-union[0], union[3]-union[1]) * 1.06)
        x0, y0 = int(cx-side/2), int(cy-side/2)
        print(f"--bbox {x0},{y0},{x0+side},{y0+side}  (side={side})")


def convert_one(stem: str, box, dst_dir: Path, write_preview: bool = False):
    """第二遍：解码 → 按全局框裁剪 → 原尺寸存 PNG。返回 (帧数, fps)。"""
    from PIL import Image
    src = SRC / f"{stem}.webm"
    w, h, fps = probe(src)
    x0, y0, x1, y1 = box
    # 裁剪框夹进源画面
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w, x1), min(h, y1)
    dst_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for frame in decode_rgba(src, w, h):
        img = Image.fromarray(frame, "RGBA").crop((x0, y0, x1, y1))
        # compress_level 只影响压缩速度/体积，像素无损——为速度用低档，精细度不变
        img.save(str(dst_dir / f"f{count:03d}.png"), "PNG", compress_level=3)
        count += 1
    return count, fps


def build_meta(actions_meta: dict) -> dict:
    labels = {}
    for stem, key in list(CONTRACT.items()) + [
        (s, s) for s in all_stems() if s not in CONTRACT
    ]:
        labels[key] = stem
    cats = {}
    for cname, members in CATEGORIES:
        cats[cname] = [key_of(s) for s in members]
    pools = {
        "click": [key_of(s) for s in POOLS["click"]],
        "move": [{"a": key_of(m["a"]), "face": m["face"]} for m in POOLS["move"]],
        "baifan": [key_of(s) for s in POOLS["baifan"]],
        "whisper": [key_of(s) for s in POOLS["whisper"]],
        "ambient_weights": dict(AMBIENT_WEIGHTS),
    }
    return {
        "id": "dsh_whale",
        "name": "鲸鱼娘·大肥鱼（dsh-pet 素材）",
        "credit": "动画素材 © PC2005-cloud/dsh-pet · 形象「大肥鱼」CC BY-NC-SA 4.0 · 仅供私人使用，请勿分发",
        "frame_width": FRAME_WIDTH,
        "fps": 24,
        "facing": "front",
        "actions": actions_meta,
        "labels": labels,
        "categories": cats,
        "pools": pools,
    }


# 默认裁剪框（--report 实测分布定标）：97/115 动作宽 ≤450、角色 x 中心稳定 ~320、
# 角色高 ~280；取 440×360 让绝大多数动作完整入框，仅吹气球/放烟花等极宽特效动作
# 边缘轻微裁切（取舍：角色缩放全程一致 > 特效完整性）。
DSH_BOX = (100, 0, 540, 360)
# 显示宽度：角色屏上高 ≈ 280 × 320 / 440 ≈ 203px，与旧包(约200px)观感一致；
# 帧本身是 440×360 原尺寸，绘制时超采样缩小 → 比旧包 220 原帧更清晰。
FRAME_WIDTH = 320


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true", help="只统计包围盒，不转换")
    parser.add_argument("--only", help="只转换指定动作（源文件名，逗号分隔）")
    parser.add_argument("--bbox", help="裁剪框 x0,y0,x1,y1（缺省=全局并集+6%方形）")
    parser.add_argument("--frame-width", type=int, help="pet.json 的 frame_width")
    args = parser.parse_args()

    problems = validate_mapping()
    if problems:
        print("映射校验问题:")
        for p in problems:
            print(" -", p)
        if not args.report:
            return 1

    stems = all_stems()
    if args.only:
        stems = [s.strip() for s in args.only.split(",") if s.strip()]

    if args.report:
        run_report(stems)
        return 0

    if args.frame_width:
        FRAME_WIDTH = args.frame_width
    box = tuple(int(v) for v in args.bbox.split(",")) if args.bbox else DSH_BOX

    actions_meta = {}
    total = 0
    for stem in stems:
        key = key_of(stem)
        n, fps = convert_one(stem, box, OUT / "frames" / key)
        total += n
        actions_meta[key] = {
            "dir": f"frames/{key}",
            "loop": key in LOOPING,
            "frames": n,
            "fps": round(fps, 3),
            "label": stem,
        }
        print(f"OK {key:<28} {n:>4}帧 @{fps:>4.1f}fps", flush=True)

    if not args.only:
        meta = build_meta(actions_meta)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "pet.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDONE: {len(actions_meta)} actions, {total} frames -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())