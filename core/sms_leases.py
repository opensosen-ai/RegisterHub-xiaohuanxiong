"""Persistent JCSMS phone-lease registry.

A SIGKILL / taskkill cannot run Python `finally` blocks, so the adapter writes
every acquired phone to `results/jcsms_leases.json` immediately. Normal
completion removes it; the web job manager (and the next startup) releases any
stale entries left by a cancelled or crashed task.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from core.locks import atomic_write_text_safe, interprocess_file_lock


LEASE_FILE_NAME = "jcsms_leases.json"


def _lease_path(results_dir: str | Path) -> Path:
    return Path(results_dir) / LEASE_FILE_NAME


def _load_unlocked(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    return [x for x in raw if isinstance(x, dict) and x.get("phone")] if isinstance(raw, list) else []


def add_lease(results_dir: str | Path, project_id: int, phone: str, *, owner: str = "xiaohuanxiong") -> None:
    path = _lease_path(results_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with interprocess_file_lock(path):
        items = _load_unlocked(path)
        phone_s = str(phone or "").strip()
        if not phone_s:
            return
        if not any(str(x.get("phone")) == phone_s for x in items):
            items.append({
                "phone": phone_s,
                "project_id": int(project_id or 0),
                "owner": owner,
                "created_at": time.time(),
            })
        atomic_write_text_safe(path, json.dumps(items, ensure_ascii=False, indent=2) + "\n")


def remove_lease(results_dir: str | Path, phone: str) -> None:
    path = _lease_path(results_dir)
    with interprocess_file_lock(path):
        items = _load_unlocked(path)
        phone_s = str(phone or "").strip()
        kept = [x for x in items if str(x.get("phone")) != phone_s]
        if len(kept) != len(items):
            atomic_write_text_safe(path, json.dumps(kept, ensure_ascii=False, indent=2) + "\n")


def list_leases(results_dir: str | Path) -> List[Dict[str, Any]]:
    path = _lease_path(results_dir)
    with interprocess_file_lock(path):
        return _load_unlocked(path)


def release_all_leases(
    results_dir: str | Path,
    token: str,
    *,
    base_url: str = "https://www.jcsms.cc",
) -> Dict[str, Any]:
    """Release every pending lease, keeping failed entries for the next retry."""
    from core.sms_jcsms import JcsmsClient

    path = _lease_path(results_dir)
    items = list_leases(results_dir)
    if not token:
        return {"ok": False, "released": 0, "failed": len(items), "error": "缺少 fcToken"}
    client = JcsmsClient(token, base_url=base_url)
    released = 0
    failed = 0
    for item in items:
        phone = str(item.get("phone") or "").strip()
        project_id = int(item.get("project_id") or 0)
        if not phone:
            continue
        try:
            client._request(
                "POST",
                "/api/user/releasePhone",
                form={"project_id": project_id, "phone": phone},
            )
            remove_lease(results_dir, phone)
            released += 1
        except Exception:
            failed += 1
    return {"ok": failed == 0, "released": released, "failed": failed}
