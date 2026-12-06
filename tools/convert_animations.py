# -*- coding: utf-8 -*-
"""把 MIT 授权的鲸鱼娘 webm 动画转成透明 PNG 帧序列。

源视频是 yuv420p（无 alpha）、纯黑背景、带 VP9 压缩噪声。流水线：

A. 时域降噪：相邻帧 [1,4,6,4,1]/16 二项式加权平均 —— 压缩噪声逐帧随机，
   平均后方差降至约 27%（角色动作慢，轻微运动模糊代价很小）。这是消除"闪烁噪点"的关键。
B. 抠图（在降噪后的帧上，逐帧确定性地处理）：
   1) 掩膜在空间平滑（σ=1.5）后的亮度上计算 + 连通域标记：
      只透明化"与边框相连"的暗色区域 —— 噪声不再让轮廓逐帧翻转
   2) 移除孤立的小纯黑空腔（发丝间透出的背景）
   3) 形态学闭运算+开运算：进一步平滑锯齿状轮廓
   4) 几何软边：距离变换 alpha 坡道（只依赖轮廓形状）
   5) 边缘环带按距离分层固定系数去污染（反混合黑色成分，提亮振铃暗晕）

输出帧率取源帧率（上限 24fps）。

用法:
    python tools/convert_animations.py                 # 全部动作
    python tools/convert_animations.py --only idle,happy --preview
版权: 动画 © yanzwzz · dsh-whale-girl-pet · MIT License
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "source-webm"
OUT = ROOT / "assets" / "pets" / "whale_girl"
PREVIEW_DIR = ROOT / "tools" / "preview"

OUT_FPS_CAP = 24    # 输出帧率上限（源更慢时跟随源）
WIDTH = 220         # 输出宽度（像素），高度按原比例
MASK_THRESH = 55    # 平滑亮度掩膜阈值（降噪后背景噪声≈0-15）
POCKET_MAX_SIZE = 50   # 孤立纯黑空腔：最大像素数（360px 下）
POCKET_MAX_LUM = 33    # 孤立纯黑空腔：平均亮度上限

# 应用动作名 -> 源 webm 文件
MAPPING = {
    "idle": "待机呼吸休闲.webm",
    "happy": "点击回应 - 开心跃动.webm",
    "shy": "点击回应 - 害羞惊讶.webm",
    "angry": "点击回应 - 傲娇生气（侧身展示）.webm",
    "drag": "被鼠标拖拽悬空反馈.webm",
    "think": "工作思考.webm",
    "sleep": "原地小憩沉眠.webm",
    "sleepy": "睡眼惺忪.webm",
    "yawn": "哈欠连天.webm",
    "stretch": "超大伸懒腰.webm",
    "eat": "吃小鱼干.webm",
    "bento": "吃盒饭.webm",
    "tea": "喝奶茶.webm",
    "bubble": "鲸鱼吐泡泡特效.webm",
    "walk": "螃蟹走路.webm",
    "float": "原地漂浮踏步.webm",
    "watch": "看表叹气.webm",
    "sign": "空白举牌.webm",
    "startle": "被吓一跳（炸毛）.webm",
    "sneeze": "打喷嚏.webm",
    "cube": "原地专心玩魔方.webm",
    "hum": "悠闲哼歌.webm",
    "work": "认真工作.webm",
    "peek": "东张西望.webm",
    "wallet": "翻钱包.webm",
    "spin": "小幅度原地 360 度旋转展示.webm",
    "clean": "女仆扫除.webm",
    "tail_slap": "用鲸鱼尾巴拍打地面.webm",
    "nap_startled": "打瞌睡被惊醒.webm",
}

# 这些动作循环播放，其余播完自动回到 idle
LOOPING = {"idle", "walk", "float", "work", "clean", "cube", "hum", "tea", "sleep"}


def temporal_denoise(stack):
    """对 (N,H,W,3) uint8 帧栈做 5-tap 二项式 [1,4,6,4,1]/16 时域加权平均。

    压缩噪声逐帧独立 → 加权平均后方差降至约 27%（std ×0.52）；
    序列边缘按可用帧归一化（不复制帧）。
    """
    import numpy as np

    n = stack.shape[0]
    if n <= 4:
        return stack
    out = np.empty_like(stack)
    W = (1, 4, 6, 4, 1)
    for i in range(n):
        acc = stack[i].astype(np.uint16) * W[2]
        wsum = W[2]
        for k, off in ((0, -2), (1, -1), (3, 1), (4, 2)):
            j = i + off
            if 0 <= j < n:
                acc += stack[j].astype(np.uint16) * W[k]
                wsum += W[k]
        out[i] = (acc // wsum).astype(np.uint8)
    return out


def key_out_black(arr_uint8, width: int = WIDTH):
    """在降噪后的单帧 (H,W,3) uint8 上抠出角色，返回 RGBA PIL 图像。"""
    import numpy as np
    from PIL import Image
    from scipy import ndimage

    arr = arr_uint8.astype(np.float32)
    lum_raw = arr.max(axis=2)
    # 掩膜在空间平滑后的亮度上计算：逐像素压缩噪声被邻域平均掉，
    # 轮廓边界不再随噪声逐帧翻转（这是"闪烁噪点"的主要来源）。
    # 平滑还让边界落在边缘带的视觉中点，轮廓更顺滑。
    lum_mask = ndimage.gaussian_filter(lum_raw, sigma=1.5)

    # 1) 与边框连通的暗区 = 背景
    cand = lum_mask < MASK_THRESH
    labels, _ = ndimage.label(cand)
    border = np.unique(
        np.concatenate([labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]])
    )
    border = border[border != 0]
    bg = np.isin(labels, border) if border.size else np.zeros(cand.shape, dtype=bool)
    fg = ~bg

    # 2) 移除孤立的小纯黑空腔（发丝间透出的背景；用原始亮度判定）
    lab2, n2 = ndimage.label(fg)
    if n2 > 1:
        sizes = np.bincount(lab2.ravel())
        sums = np.bincount(lab2.ravel(), weights=lum_raw.ravel().astype(np.float64))
        mean_lum = np.divide(sums, sizes, out=np.zeros_like(sums), where=sizes > 0)
        # 最大连通域一定是角色本体，永不删除（label 0 是背景，排除）
        sizes_fg = sizes.copy()
        sizes_fg[0] = 0
        largest = int(np.argmax(sizes_fg))
        remove_ids = np.nonzero(
            (sizes < POCKET_MAX_SIZE) & (mean_lum < POCKET_MAX_LUM)
        )[0]
        remove_ids = remove_ids[(remove_ids != 0) & (remove_ids != largest)]
        if remove_ids.size:
            fg &= ~np.isin(lab2, remove_ids)

    # 3) 形态学平滑：闭运算填小凹口，开运算去小突起（确定性、逐帧稳定）
    struct = np.ones((3, 3), dtype=bool)
    fg = ndimage.binary_closing(fg, structure=struct, iterations=1)
    fg = ndimage.binary_opening(fg, structure=struct, iterations=1)
    if not fg.any():
        fg = ~bg

    # 4) 几何软边：距离变换 alpha 坡道（不依赖逐像素亮度 → 不闪烁）
    dist = ndimage.distance_transform_edt(fg)
    alpha = (np.clip(dist / 1.6, 0.0, 1.0) * 255.0).astype(np.uint8)

    # 5) 边缘环带按距离分层、固定系数去污染（时间稳定）
    rgb = arr
    band1 = fg & (dist <= 1.0)
    band2 = fg & (dist > 1.0) & (dist <= 2.4)
    band3 = fg & (dist > 2.4) & (dist <= 4.0)
    if band1.any():
        rgb = np.where(band1[..., None], np.clip(arr / 0.66, 0.0, 255.0), rgb)
    if band2.any():
        rgb = np.where(band2[..., None], np.clip(arr / 0.80, 0.0, 255.0), rgb)
    if band3.any():
        rgb = np.where(band3[..., None], np.clip(arr / 0.90, 0.0, 255.0), rgb)

    rgba = np.dstack([rgb.astype(np.uint8), alpha])
    img = Image.fromarray(rgba, "RGBA")
    if img.width != width:
        ratio = width / img.width
        img = img.resize((width, max(1, round(img.height * ratio))), Image.LANCZOS)
    return img


def detect_fps(stream) -> float:
    """源视频帧率（异常时回退 24）。"""
    try:
        r = stream.average_rate
        if r:
            f = float(r)
            if 5.0 <= f <= 30.0:
                return f
    except Exception:
        pass
    return 24.0


def convert_one(action: str, src: Path, dst_dir: Path, preview: bool):
    import av
    import numpy as np
    from PIL import Image

    dst_dir.mkdir(parents=True, exist_ok=True)
    container = av.open(str(src))
    stream = container.streams.video[0]
    out_fps = min(OUT_FPS_CAP, detect_fps(stream))

    # 解码全部帧（时域降噪需要邻帧），同时记录真实帧时间
    raw_list = []
    times = []
    for i, f in enumerate(container.decode(stream)):
        raw_list.append(np.asarray(f.to_image().convert("RGB")))
        times.append(float(f.time) if f.time is not None else i / out_fps)
    container.close()
    raw = np.stack(raw_list)
    del raw_list
    denoised = temporal_denoise(raw)
    del raw

    interval = 1.0 / out_fps
    next_t = 0.0
    count = 0
    for i in range(len(denoised)):
        if times[i] + 1e-6 < next_t:
            continue
        img = key_out_black(denoised[i])
        img.save(str(dst_dir / f"f{count:03d}.png"), "PNG")
        if preview and count < 4:
            PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
            bg = Image.new("RGBA", img.size, (255, 0, 255, 255))
            bg.alpha_composite(img)
            bg.convert("RGB").save(str(PREVIEW_DIR / f"{action}_{count}.png"))
        count += 1
        next_t += interval

    return count, out_fps


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="只转换指定动作，逗号分隔，如 idle,happy")
    parser.add_argument("--preview", action="store_true", help="输出品红底预览图")
    args = parser.parse_args()

    from PIL import Image  # noqa: F401  (确保已安装)

    if not SRC.exists():
        print("source-webm dir not found:", SRC)
        return 1

    only = None
    if args.only:
        only = {x.strip() for x in args.only.split(",") if x.strip()}

    actions_meta = {}
    total = 0
    for action, filename in MAPPING.items():
        if only and action not in only:
            continue
        src = SRC / filename
        if not src.exists():
            print(f"SKIP {action}: missing {filename}")
            continue
        dst_dir = OUT / "frames" / action
        n, fps = convert_one(action, src, dst_dir, args.preview)
        total += n
        actions_meta[action] = {
            "dir": f"frames/{action}",
            "loop": action in LOOPING,
            "frames": n,
            "fps": round(fps, 3),
        }
        print(f"OK   {action:<14} {n:>3} frames @{fps:>5.2f}fps  <- {filename}", flush=True)

    if not only:  # 全量转换时才重写 pet.json
        meta = {
            "id": "whale_girl",
            "name": "鲸鱼娘·小蓝",
            "credit": "动画素材 © yanzwzz · github.com/yanzwzz/dsh-whale-girl-pet · MIT License",
            "frame_width": WIDTH,
            "fps": OUT_FPS_CAP,
            "facing": "right",
            "actions": actions_meta,
        }
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "pet.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDONE: {len(actions_meta)} actions, {total} frames -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())