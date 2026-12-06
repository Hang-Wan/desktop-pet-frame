# -*- coding: utf-8 -*-
"""配置与角色设定（人设）的加载/保存。"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
PETS_DIR = ASSETS_DIR / "pets"
DATA_DIR = BASE_DIR / "data"
CONFIG_FILE = BASE_DIR / "config.json"
PERSONA_FILE = BASE_DIR / "persona.json"
STATE_FILE = DATA_DIR / "state.json"
MEMORY_FILE = DATA_DIR / "memory.json"
BOND_FILE = DATA_DIR / "bond.json"

DEFAULT_CONFIG = {
    "pet": {"pack": "whale_girl", "size": 1.0},
    "llm": {
        "enabled": False,
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "api_key": "",
    },
    "behavior": {"sound": True, "wander": True, "greeting": True, "anim_speed": 1.0},
}

DEFAULT_PERSONA = {
    "name": "小蓝",
    "personality": "住在桌面上的蓝发鲸鱼女仆。活泼开朗、有点黏人，偶尔傲娇；爱吃小鱼干和犯困，但提醒和日程的事会非常认真地办好。",
    "style": "可爱、简洁，用短句说话，喜欢用～和🐋，称呼用户为“主人”（可在 persona.json 里改成你喜欢的称呼）。",
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def ensure_dirs() -> None:
    for d in (DATA_DIR, PETS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_config() -> dict:
    ensure_dirs()
    cfg = DEFAULT_CONFIG
    if CONFIG_FILE.exists():
        try:
            user = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg = _deep_merge(DEFAULT_CONFIG, user)
        except Exception:
            pass
    else:
        save_config(cfg)
    return cfg


def save_config(cfg: dict) -> None:
    ensure_dirs()
    CONFIG_FILE.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_persona() -> dict:
    ensure_dirs()
    if not PERSONA_FILE.exists():
        PERSONA_FILE.write_text(
            json.dumps(DEFAULT_PERSONA, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    try:
        data = json.loads(PERSONA_FILE.read_text(encoding="utf-8"))
        return _deep_merge(DEFAULT_PERSONA, data)
    except Exception:
        return dict(DEFAULT_PERSONA)


def load_state() -> dict:
    """运行时状态（窗口位置等），与用户配置分开。"""
    ensure_dirs()
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_state(state: dict) -> None:
    ensure_dirs()
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def list_packs() -> list:
    """列出 assets/pets 下所有可用形象包。"""
    ensure_dirs()
    packs = []
    for d in sorted(PETS_DIR.iterdir()):
        meta_file = d / "pet.json"
        if d.is_dir() and meta_file.exists():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                packs.append({"id": d.name, "name": meta.get("name", d.name)})
            except Exception:
                continue
    return packs