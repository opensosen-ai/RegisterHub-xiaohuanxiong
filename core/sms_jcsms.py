"""疾驰短信 (jcsms.cc) API client for the RegisterHub SMS pool.

Only the documented user API is used:
  GET  /api/user/projects
  POST /api/user/getPhone              (official engine)
  POST /api/user/getCardEnginePhone    (card-engine project: project_id + code_id)
  GET  /api/index/getCodeStoreByProjectId
  POST /api/user/getVerifyCode
  POST /api/user/releasePhone
  GET  /api/user/balance

The caller supplies an `fcToken`; this module never invents credentials and
never logs the token or the returned phone number in full.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional


class JcsmsError(RuntimeError):
    """API returned code != 1 or an invalid response."""


class JcsmsPending(JcsmsError):
    """The SMS has not arrived yet; keep polling."""


class JcsmsClient:
    def __init__(self, token: str, *, base_url: str = "https://www.jcsms.cc", timeout: float = 20.0):
        self.token = str(token or "").strip()
        self.base_url = str(base_url or "https://www.jcsms.cc").rstrip("/")
        self.timeout = max(3.0, float(timeout))
        self.project_id: int = 0
        self.code_id: int = 0
        self.phone: str = ""

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Dict[str, Any]] = None,
        form: Optional[Dict[str, Any]] = None,
        ok_codes: tuple[int, ...] = (1,),
    ) -> Dict[str, Any]:
        if not self.token:
            raise JcsmsError("缺少 JCSMS_TOKEN / jcsms.token")
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v not in (None, "")})
        data = None
        headers = {"fcToken": self.token, "Accept": "application/json"}
        if form is not None:
            data = urllib.parse.urlencode({k: v for k, v in form.items() if v not in (None, "")}).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read(2_000_000).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            raw = exc.read(100_000).decode("utf-8", errors="replace")
            raise JcsmsError(f"JCSMS HTTP {exc.code}: {raw[:240]}") from exc
        except Exception as exc:
            raise JcsmsError(f"JCSMS 网络异常: {type(exc).__name__}: {exc}") from exc
        try:
            payload = json.loads(raw)
        except Exception as exc:
            raise JcsmsError(f"JCSMS 返回非 JSON: {raw[:240]}") from exc
        if not isinstance(payload, dict):
            raise JcsmsError("JCSMS 返回根节点不是对象")
        if int(payload.get("code") or 0) not in ok_codes:
            msg = str(payload.get("msg") or payload.get("message") or "未知错误")
            low = msg.lower()
            if any(k in msg for k in ("等待", "未收到", "暂无") ) or "wait" in low:
                raise JcsmsPending(msg)
            raise JcsmsError(msg)
        return payload

    def list_projects(self, keyword: str = "", *, page: int = 1, page_size: int = 200) -> List[Dict[str, Any]]:
        payload = self._request("GET", "/api/user/projects", query={"project_name": keyword, "page": page, "pagesize": page_size})
        data = payload.get("data")
        if isinstance(data, dict):
            data = data.get("list") or data.get("data") or []
        return [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    def resolve_project(self, *, project_id: int = 0, project_name: str = "小浣熊") -> int:
        if int(project_id or 0) > 0:
            return int(project_id)
        for kw in (project_name, "小浣熊", "商汤", "Raccoon"):
            try:
                rows = self.list_projects(kw)
            except JcsmsError as exc:
                if any(k in str(exc) for k in ("权限", "Token", "token", "认证", "登录")):
                    raise
                rows = []
            for row in rows:
                name = str(row.get("project_name") or row.get("name") or "")
                pid = int(row.get("id") or row.get("project_id") or 0)
                if pid > 0 and (not kw or kw in name or kw == "Raccoon"):
                    return pid
        raise JcsmsError(f"未找到项目: {project_name}；请在 config.json 的 jcsms.project_id 指定项目 ID")

    def get_code_stores(self, project_id: int, *, page: int = 1, limit: int = 100) -> List[Dict[str, Any]]:
        """Query card-engine merchants for a project (no number is taken)."""
        payload = self._request(
            "GET",
            "/api/index/getCodeStoreByProjectId",
            query={"project_id": int(project_id), "page": page, "limit": limit},
            ok_codes=(1, 200),
        )
        data = payload.get("data")
        if isinstance(data, dict):
            data = data.get("list") or data.get("data") or []
        return [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    def get_balance(self) -> Dict[str, Any]:
        payload = self._request("GET", "/api/user/balance")
        data = payload.get("data")
        return data if isinstance(data, dict) else {}

    def check_config(self, project_id: int, code_id: int = 0) -> Dict[str, Any]:
        """Read-only preflight: balance + card-engine merchant list (no number taken)."""
        out: Dict[str, Any] = {"ok": True, "project_id": int(project_id), "code_id": int(code_id or 0)}
        try:
            out["balance"] = self.get_balance()
        except JcsmsError as exc:
            out["balance_error"] = str(exc)
        try:
            stores = self.get_code_stores(project_id)
            out["code_store_count"] = len(stores)
            wanted = int(code_id or 0)

            def _sid(item: Dict[str, Any]) -> int:
                try:
                    return int(str(item.get("code_id") or item.get("id") or 0))
                except (TypeError, ValueError):
                    return 0

            out["code_id_found"] = bool(wanted) and any(_sid(s) == wanted for s in stores)
            out["stores"] = stores[:10]
        except JcsmsError as exc:
            out["code_store_error"] = str(exc)
        return out

    def get_card_engine_phone(self, project_id: int, code_id: int, **filters: Any) -> Dict[str, Any]:
        """Card-engine acquisition: POST /api/user/getCardEnginePhone."""
        form = {"project_id": int(project_id), "code_id": int(code_id)}
        form.update({k: v for k, v in filters.items() if v not in (None, "")})
        payload = self._request("POST", "/api/user/getCardEnginePhone", form=form)
        data = payload.get("data")
        if not isinstance(data, dict) or not str(data.get("phone") or "").strip():
            raise JcsmsError(f"卡商取号响应缺少 phone: {payload.get('msg') or payload}")
        self.project_id = int(project_id)
        self.code_id = int(code_id)
        self.phone = str(data["phone"]).strip()
        return data

    def get_phone(self, project_id: int, *, engine: str = "official", code_id: int = 0, **filters: Any) -> Dict[str, Any]:
        if str(engine or "").strip().lower() in ("card", "card_engine", "getcardenginephone"):
            if not int(code_id or 0):
                raise JcsmsError("卡商引擎取号必须填写 code_id")
            return self.get_card_engine_phone(project_id, code_id, **filters)
        form = {"project_id": int(project_id)}
        form.update({k: v for k, v in filters.items() if v not in (None, "")})
        payload = self._request("POST", "/api/user/getPhone", form=form)
        data = payload.get("data")
        if not isinstance(data, dict) or not str(data.get("phone") or "").strip():
            raise JcsmsError(f"取号响应缺少 phone: {payload.get('msg') or payload}")
        self.project_id = int(project_id)
        self.phone = str(data["phone"]).strip()
        return data

    def get_verify_code(self, project_id: int, phone: str) -> str:
        payload = self._request("POST", "/api/user/getVerifyCode", form={"project_id": int(project_id), "phone": str(phone)})
        msg = str(payload.get("msg") or "").strip()
        if msg.isdigit() and 4 <= len(msg) <= 8:
            return msg
        # Some gateways put the code in data.msg or data.code.
        data = payload.get("data")
        if isinstance(data, dict):
            for key in ("code", "verify_code", "verification_code", "msg"):
                val = str(data.get(key) or "").strip()
                if val.isdigit() and 4 <= len(val) <= 8:
                    return val
        # Fallback: extract a 4-8 digit code from a human-readable message.
        m = re.search(r"(?<!\d)(\d{4,8})(?!\d)", msg)
        if m and any(k in msg for k in ("验证码", "校验码", "动态码", "code", "Code")):
            return m.group(1)
        raise JcsmsPending(msg or "验证码尚未到达")

    def wait_for_code(self, project_id: int, phone: str, *, timeout: float = 120.0, interval: float = 5.0) -> str:
        deadline = time.time() + max(10.0, float(timeout))
        last = ""
        while time.time() < deadline:
            try:
                return self.get_verify_code(project_id, phone)
            except JcsmsPending as exc:
                last = str(exc)
            except JcsmsError as exc:
                last = str(exc)
                if any(k in last for k in ("超时请重新获取", "不属于您或已释放", "已释放", "号码已失效", "权限", "Token", "token", "认证")):
                    raise
            time.sleep(max(5.0, float(interval)))
        raise JcsmsError(f"等待短信验证码超时: {last or '无响应'}")

    def release(self, mark_status: Optional[str] = None) -> bool:
        """Release the currently held phone; safe to call in a finally block."""
        if not self.project_id or not self.phone:
            return False
        try:
            self._request("POST", "/api/user/releasePhone", form={"project_id": int(self.project_id), "phone": self.phone})
            return True
        except Exception:
            return False
        finally:
            self.phone = ""
