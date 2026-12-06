# -*- coding: utf-8 -*-
"""从 lhh010/dsh-ui-whale（BSD 3-Clause）的像素数据渲染「像素小鲸鱼」形象包。

素材：sprites/whale-frames.json（40×25 字符网格，0=透明，1-6=调色板）
分层合成与动画状态机忠实移植自 src/client/sprite.ts + animation.ts。
播放帧间隔 60ms（源设计 120ms，提速一倍更活泼），整数倍最近邻放大保持像素锐利。

像素画是确定性数据：无视频压缩噪声、alpha 全透明/全不透明 —— 从根源上杜绝闪烁。

用法: python tools/make_pixel_pack.py
版权: Pixel art © 2026 lhh010 · BSD 3-Clause（LICENSE 随包分发）
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_JSON = ROOT / "assets" / "pixel-src" / "whale-frames.json"
SRC_LICENSE = ROOT / "assets" / "pixel-src" / "LICENSE-BSD3.txt"
OUT = ROOT / "assets" / "pets" / "pixel_whale"

SCALE = 6                 # 40×25 → 240×150
TICK_MS = 60              # 播放帧间隔
FPS = round(1000 / TICK_MS, 3)
SPRITE_W = 40

# 调色板（WhalePet.module.css 的 --whale-cN）
PALETTE = {
    1: (0x20, 0x38, 0x64, 255),  # 深蓝（描边/眼睛）
    2: (0x00, 0x66, 0xFF, 255),  # 身体蓝
    3: (0xB4, 0xC7, 0xE7, 255),  # 浅蓝
    4: (0xF2, 0xF2, 0xF2, 255),  # 白
    5: (0xCC, 0x33, 0x99, 255),  # 粉（爱心）
    6: (0x80, 0x80, 0x80, 255),  # 灰（睡眠 Z）
}

# ---- 动画常量（移植自 animation.ts）----
SLEEP_DELAY_TICKS = 84          # 源设计 10s / 120ms
WAG_HOLD = {"idle": 6, "sleeping": 6, "thinking": 8, "working": 3, "running": 5, "spouting": 3}
FIN_HOLD = {"idle": 5, "sleeping": 5, "thinking": 6, "working": 2, "running": 4, "spouting": 2}
BLINK_GAP = {"idle": 42, "sleeping": 42, "thinking": 26, "working": 14, "running": 20, "spouting": 8}
SPOUT_GAP = {"idle": 0, "sleeping": 0, "thinking": 0, "working": 0, "running": 0, "spouting": 2}
IDLE_THUMP_GAP = 90
IDLE_FLUTTER_GAP = 60
WAG_SEQUENCE = [1, 2, 3, 4, 3, 2, 1]
FIN_SEQUENCE = [1, 2, 1]
SPOUT_SEQUENCE = [1, 2, 3, 4, 5, 6]
HEART_SEQUENCE = [1, 2, 3]
HEART_HOLD = 3
SLEEP_HOLD = 3


# ---------- 素材与分层 ----------
def load_frames():
    data = json.loads(SRC_JSON.read_text(encoding="utf-8"))
    return {f["name"]: f["rows"] for f in data}


def frame_pixels(rows):
    out = []
    for y, row in enumerate(rows):
        for x in range(SPRITE_W):
            c = int(row[x]) if x < len(row) else 0
            if c != 0:
                out.append((x, y, c))
    return out


def motion_region(frames, names):
    region = set()
    standard = frames["STANDARD"]
    for name in names:
        rows = frames[name]
        for y in range(len(standard)):
            a = rows[y] if y < len(rows) else ""
            b = standard[y]
            for x in range(SPRITE_W):
                ca = a[x] if x < len(a) else "0"
                cb = b[x] if x < len(b) else "0"
                if ca != cb:
                    region.add((x, y))
    return region


def region_frame(frames, name, region):
    return [p for p in frame_pixels(frames[name]) if (p[0], p[1]) in region]


def build_layers(frames):
    tail_r = motion_region(frames, ["TAIL_1", "TAIL_2", "TAIL_3", "TAIL_4"])
    fin_r = motion_region(frames, ["FIN_1", "FIN_2"])
    spout_r = motion_region(frames, ["SPOUT_1", "SPOUT_2", "SPOUT_3", "SPOUT_4", "SPOUT_5", "SPOUT_6"])
    heart_r = motion_region(frames, ["HEART_1", "HEART_2", "HEART_3"])
    sleep_r = motion_region(frames, ["SLEEP_1", "SLEEP_2", "SLEEP_3", "SLEEP_4", "SLEEP_5"])
    eye_cells = {(7, 14), (14, 14)}

    body = [
        p for p in frame_pixels(frames["STANDARD"])
        if (p[0], p[1]) not in eye_cells
        and (p[0], p[1]) not in tail_r
        and (p[0], p[1]) not in fin_r
        and (p[0], p[1]) not in spout_r
        and (p[0], p[1]) not in heart_r
        and (p[0], p[1]) not in sleep_r
    ]
    layers = {
        "body": body,
        "eye_open": [(7, 14, 1), (14, 14, 1)],
        "eye_closed": [(7, 14, 2), (14, 14, 2)],
        "tail": [region_frame(frames, n, tail_r) for n in ["STANDARD", "TAIL_1", "TAIL_2", "TAIL_3", "TAIL_4"]],
        "fin": [region_frame(frames, n, fin_r) for n in ["STANDARD", "FIN_1", "FIN_2"]],
        "spout": [[]] + [region_frame(frames, f"SPOUT_{i}", spout_r) for i in range(1, 7)],
        "heart": [[]] + [region_frame(frames, f"HEART_{i}", heart_r) for i in range(1, 4)],
        "sleep": [[]] + [region_frame(frames, f"SLEEP_{i}", sleep_r) for i in range(1, 6)],
    }
    return layers


# ---------- 状态机（移植自 animation.ts）----------
def initial_state(sleep_delay_ticks=SLEEP_DELAY_TICKS):
    return {
        "wagStep": -1, "wagHold": 0, "thumpCountdown": IDLE_THUMP_GAP,
        "finStep": -1, "finHold": 0, "flutterCountdown": IDLE_FLUTTER_GAP,
        "blinkCountdown": BLINK_GAP["idle"], "blink": False,
        "spoutStep": -1, "spoutHold": 0,
        "heartStep": -1, "heartHold": 0,
        "idleStreak": 0, "sleepStep": -1, "sleepHold": 0,
        "sleepDelay": sleep_delay_ticks,
    }


def advance_limb(step, hold, countdown, sequence, hold_for, idle_gap, continuous):
    if continuous:
        if step < 0:
            return 0, hold_for - 1, idle_gap
        if hold <= 0:
            return (step + 1) % len(sequence), hold_for - 1, idle_gap
        return step, hold - 1, idle_gap
    if step >= 0:
        if hold <= 0:
            if step >= len(sequence) - 1:
                return -1, 0, idle_gap
            return step + 1, hold_for - 1, idle_gap
        return step, hold - 1, idle_gap
    if countdown <= 0:
        return 0, hold_for - 1, idle_gap
    return -1, 0, countdown - 1


def advance(st, mood, heart_requested=False, wag_hold=None, fin_hold=None):
    base = "idle" if mood == "sleeping" else mood
    idle = base == "idle"
    idle_streak = min(st["idleStreak"] + 1, st["sleepDelay"]) if idle else 0
    asleep = st["sleepStep"] >= 0
    effective = "sleeping" if (idle and (asleep or idle_streak >= st["sleepDelay"])) else base
    continuous = effective not in ("idle", "sleeping")

    wag_hold_for = (wag_hold if wag_hold is not None else WAG_HOLD[effective])
    fin_hold_for = (fin_hold if fin_hold is not None else FIN_HOLD[effective])
    wag_step, wag_hold_n, thump = advance_limb(
        st["wagStep"], st["wagHold"], st["thumpCountdown"], WAG_SEQUENCE, wag_hold_for, IDLE_THUMP_GAP, continuous)
    fin_step, fin_hold_n, flutter = advance_limb(
        st["finStep"], st["finHold"], st["flutterCountdown"], FIN_SEQUENCE, fin_hold_for, IDLE_FLUTTER_GAP, continuous)

    sleep_step, sleep_hold = st["sleepStep"], st["sleepHold"]
    if effective == "sleeping":
        if sleep_step < 0:
            sleep_step, sleep_hold = 0, SLEEP_HOLD - 1
        elif sleep_hold <= 0:
            sleep_step = 1 if sleep_step >= 5 else sleep_step + 1
            sleep_hold = SLEEP_HOLD - 1
        else:
            sleep_hold -= 1
    else:
        sleep_step, sleep_hold = -1, 0

    spout_gap = SPOUT_GAP[effective]
    spout_step, spout_hold = -1, 0
    if spout_gap > 0:
        if st["spoutStep"] < 0:
            spout_step, spout_hold = 0, spout_gap - 1
        elif st["spoutHold"] <= 0:
            spout_step = min(st["spoutStep"] + 1, len(SPOUT_SEQUENCE) - 1)
            spout_hold = spout_gap - 1
        else:
            spout_step, spout_hold = st["spoutStep"], st["spoutHold"] - 1

    blink = False
    if st["blinkCountdown"] <= 0:
        blink = True
        blink_countdown = BLINK_GAP[effective] - 1
    else:
        blink_countdown = st["blinkCountdown"] - 1

    heart_step, heart_hold = st["heartStep"], st["heartHold"]
    if heart_requested:
        heart_step, heart_hold = 0, HEART_HOLD - 1
    elif heart_step >= 0:
        if heart_hold <= 0:
            if heart_step >= len(HEART_SEQUENCE) - 1:
                heart_step = -1
            else:
                heart_step += 1
                heart_hold = HEART_HOLD - 1
        else:
            heart_hold -= 1

    return {
        "wagStep": wag_step, "wagHold": wag_hold_n, "thumpCountdown": thump,
        "finStep": fin_step, "finHold": fin_hold_n, "flutterCountdown": flutter,
        "blinkCountdown": blink_countdown, "blink": blink,
        "spoutStep": spout_step, "spoutHold": spout_hold,
        "heartStep": heart_step, "heartHold": heart_hold,
        "idleStreak": idle_streak, "sleepStep": sleep_step, "sleepHold": sleep_hold,
        "sleepDelay": st["sleepDelay"],
    }


def frame_of(st):
    tail_index = 0 if st["wagStep"] < 0 else WAG_SEQUENCE[st["wagStep"]]
    fin_index = 0 if st["finStep"] < 0 else FIN_SEQUENCE[st["finStep"]]
    spout_index = 0 if st["spoutStep"] < 0 else SPOUT_SEQUENCE[st["spoutStep"]]
    heart_index = 0 if st["heartStep"] < 0 else HEART_SEQUENCE[st["heartStep"]]
    return {
        "tail": tail_index, "fin": fin_index, "spout": spout_index,
        "heart": heart_index, "sleep": 0 if st["sleepStep"] < 0 else st["sleepStep"],
        "blink": st["blink"],
    }


# ---------- 渲染 ----------
def render_pixels(layers, wf):
    from PIL import Image

    img = Image.new("RGBA", (SPRITE_W, 25), (0, 0, 0, 0))
    parts = [layers["body"]]
    parts.append(layers["eye_closed"] if wf["blink"] else layers["eye_open"])
    parts.append(layers["tail"][wf["tail"]])
    parts.append(layers["fin"][wf["fin"]])
    parts.append(layers["spout"][wf["spout"]])
    parts.append(layers["heart"][wf["heart"]])
    parts.append(layers["sleep"][wf["sleep"]])
    for part in parts:
        for (x, y, c) in part:
            img.putpixel((x, y), PALETTE[c])
    return img.resize((SPRITE_W * SCALE, 25 * SCALE), Image.NEAREST)


def save_action(name, whale_frames, loop):
    d = OUT / "frames" / name
    d.mkdir(parents=True, exist_ok=True)
    for i, wf in enumerate(whale_frames):
        render_pixels(LAYERS, wf).save(str(d / f"f{i:03d}.png"), "PNG")
    return len(whale_frames)


# ---------- 动作编排 ----------
def sim(mood, n_ticks, heart_at=None, sleep_delay=SLEEP_DELAY_TICKS, wag_hold=None, fin_hold=None, start=0):
    st = initial_state(sleep_delay)
    frames = []
    for t in range(start, n_ticks):
        st = advance(st, mood, heart_requested=(heart_at == t), wag_hold=wag_hold, fin_hold=fin_hold)
        frames.append(frame_of(st))
    return frames


def main():
    global LAYERS
    from PIL import Image  # noqa: F401

    if not SRC_JSON.exists():
        print("missing", SRC_JSON)
        return 1
    frames_data = load_frames()
    LAYERS = build_layers(frames_data)

    actions = {}

    # idle：静息 + 眨眼/胸鳍/尾巴的偶尔动作（100 tick ≈ 6s 循环）
    actions["idle"] = (sim("idle", 100), True)
    # happy：点击爱心（0-1-2-3-0 单向）
    actions["happy"] = (sim("idle", 18, heart_at=0), False)
    # bubble：喷水庆祝（单向 0→6）
    actions["bubble"] = (sim("spouting", 20), False)
    # sleepy：入睡前奏（Z 开始浮现）
    actions["sleepy"] = (sim("idle", 26, sleep_delay=4), False)
    # sleep：无缝 Z 循环（前奏 22 tick 后进入 15 tick 周期，取 8 个完整周期）
    sleep_full = sim("idle", 22 + 120, sleep_delay=4)
    actions["sleep"] = (sleep_full[22:], True)
    # float：游动（持续摆尾+鳍，收紧保持时间使循环对齐：LCM(21,9)=63）
    actions["float"] = (sim("running", 63, wag_hold=3, fin_hold=3), True)
    # angry：着急地快速摆尾
    actions["angry"] = (sim("working", 25), False)
    # drag：被拎起来扑腾鳍
    actions["drag"] = (sim("working", 20), False)
    # think：慢慢划鳍思考
    actions["think"] = (sim("thinking", 33), False)

    OUT.mkdir(parents=True, exist_ok=True)
    meta_actions = {}
    total = 0
    for name, (seq, loop) in actions.items():
        n = save_action(name, seq, loop)
        total += n
        meta_actions[name] = {"dir": f"frames/{name}", "loop": loop, "frames": n, "fps": FPS}
        print(f"OK   {name:<8} {n:>3} frames  loop={loop}")

    meta = {
        "id": "pixel_whale",
        "name": "像素小鲸鱼",
        "credit": "Pixel art © 2026 lhh010 · github.com/lhh010/dsh-ui-whale · BSD 3-Clause（见本目录 LICENSE.txt）",
        "frame_width": SPRITE_W * SCALE,
        "fps": FPS,
        "facing": "left",
        "actions": meta_actions,
    }
    (OUT / "pet.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if SRC_LICENSE.exists():
        (OUT / "LICENSE.txt").write_text(SRC_LICENSE.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"\nDONE: {len(meta_actions)} actions, {total} frames -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())