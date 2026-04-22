"""
跨 run 状态持久化：last_run、seen_news、round_robin。

所有文件写入 STATE_DIR（默认 data/state/），格式 JSON。
非线程安全；当前调度为 cron 串行触发，无需加锁。
"""
import json
import os
from datetime import datetime, timedelta, timezone

from config import STATE_DIR, SEEN_NEWS_RETENTION_DAYS

LAST_RUN_FILE = os.path.join(STATE_DIR, "last_run.json")
SEEN_NEWS_FILE = os.path.join(STATE_DIR, "seen_news.json")
ROUND_ROBIN_FILE = os.path.join(STATE_DIR, "round_robin.json")


def _ensure_dir() -> None:
    os.makedirs(STATE_DIR, exist_ok=True)


def _load_json(path: str, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as fp:
            return json.load(fp)
    except (json.JSONDecodeError, OSError):
        return default


def _save_json(path: str, data) -> None:
    _ensure_dir()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, path)


# ---------- last_run ----------

def load_last_run() -> dict[str, datetime]:
    """返回 { ticker: datetime(UTC, naive) }；缺失视作首次抓取。"""
    raw = _load_json(LAST_RUN_FILE, {})
    out: dict[str, datetime] = {}
    for k, v in raw.items():
        try:
            out[k] = datetime.fromisoformat(v.replace("Z", "+00:00")).replace(tzinfo=None)
        except (ValueError, AttributeError):
            continue
    return out


def save_last_run(last_run: dict[str, datetime]) -> None:
    serial = {k: v.isoformat() + "Z" for k, v in last_run.items()}
    _save_json(LAST_RUN_FILE, serial)


# ---------- seen_news ----------

def load_seen_news() -> dict[str, str]:
    """返回 { news_id: ISO8601 }，启动时自动裁剪过期条目。"""
    raw = _load_json(SEEN_NEWS_FILE, {})
    if not isinstance(raw, dict):
        return {}
    cutoff = datetime.utcnow() - timedelta(days=SEEN_NEWS_RETENTION_DAYS)
    pruned: dict[str, str] = {}
    for nid, ts in raw.items():
        try:
            t = datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=None)
        except (ValueError, AttributeError):
            continue
        if t >= cutoff:
            pruned[nid] = ts
    return pruned


def save_seen_news(seen: dict[str, str]) -> None:
    _save_json(SEEN_NEWS_FILE, seen)


def mark_seen(seen: dict[str, str], news_ids) -> None:
    now = datetime.utcnow().isoformat() + "Z"
    for nid in news_ids:
        if nid:
            seen[str(nid)] = now


# ---------- round_robin ----------

def load_round_robin() -> dict:
    """返回 { 'cursor': int, 'groups': int }；不存在则返回默认。"""
    raw = _load_json(ROUND_ROBIN_FILE, {})
    if not isinstance(raw, dict):
        raw = {}
    return {
        "cursor": int(raw.get("cursor", 0)),
        "groups": int(raw.get("groups", 0)) or None,
    }


def save_round_robin(cursor: int, groups: int) -> None:
    _save_json(ROUND_ROBIN_FILE, {"cursor": int(cursor), "groups": int(groups)})


def split_groups(items: list, groups: int) -> list[list]:
    """把 items 等长切成 groups 组（最后一组可能更短）。"""
    if groups <= 1 or not items:
        return [items]
    size = (len(items) + groups - 1) // groups
    return [items[i:i + size] for i in range(0, len(items), size)]
