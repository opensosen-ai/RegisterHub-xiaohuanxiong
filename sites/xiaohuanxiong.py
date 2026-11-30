"""
Xiaohuanxiong (商汤小浣熊) Phone Login / Auto-Registration Adapter.

The target site uses phone + SMS OTP:
  - `https://xiaohuanxiong.com/login`
  - Entering an unregistered phone creates the account after SMS login.
  - A phone number and its SMS code must be supplied at runtime; this adapter
    never fabricates or sends SMS to a number that the operator did not provide.

Required config (or environment variables):
  config.json:
    {
      "defaults": {
        "phone": "+86 139xxxxxxxx",
        "sms_code": "123456"
      }
    }
  Environment overrides:
    XHX_PHONE, XHX_SMS_CODE
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
import uuid
from typing import Any, Dict
from urllib.parse import urlsplit

from core.adapter import BaseSiteAdapter
from core.identity import generate_identity
from core.pilot import human_type, smart_click


class XiaohuanxiongAdapter(BaseSiteAdapter):
    """Phone/SMS login + automatic registration for xiaohuanxiong.com."""

    def __init__(self, page, context, config=None):
        super().__init__(page, context, config)
        self._sms_client = None
        self._jcsms_project_id = 0
        self._login_payload: Dict[str, Any] = {}
        self._last_export: Dict[str, str] = {}

    def target_url(self) -> str:
        return "https://xiaohuanxiong.com/login"

    def _cfg_value(self, key: str) -> str:
        defaults = self.config.get("defaults") or {}
        value = defaults.get(key)
        if value is None:
            value = self.config.get(key)
        if value is None:
            return os.environ.get(f"XHX_{key.upper()}", "").strip()
        return str(value).strip()

    @staticmethod
    def _split_phone(raw_phone: str) -> tuple[str, str]:
        raw = re.sub(r"[\s-]", "", str(raw_phone or ""))
        if raw.isdigit() and len(raw) == 13 and raw.startswith("86"):
            return "+86", raw[2:]
        for nation in ("+86", "+852", "+853", "+81"):
            if raw.startswith(nation):
                return nation, raw[len(nation):]
        return "+86", raw

    def _normalize_phone(self) -> tuple[str, str]:
        """Return (nation_code, local_digits) for the site's phone input."""
        return self._split_phone(self._cfg_value("phone"))

    def _acquire_jcsms_phone(self) -> tuple[str, str]:
        """Use jcsms.cc API when no explicit phone is configured."""
        from core.sms_jcsms import JcsmsClient

        jc = self.config.get("jcsms") or {}
        token = str(jc.get("token") or os.environ.get("JCSMS_TOKEN", "")).strip()
        if token.startswith(("dpapi:", "localv1:")):
            from core.secrets import unprotect_secret

            token = unprotect_secret(token)
        if not token:
            raise RuntimeError(
                "缺少手机号：请在 config.json 的 defaults.phone 或环境变量 XHX_PHONE 中提供手机号；"
                "或在 jcsms.token / 环境变量 JCSMS_TOKEN 配置疾驰短信 API Token"
            )
        client = JcsmsClient(token, base_url=str(jc.get("base_url") or "https://www.jcsms.cc"))
        engine = str(jc.get("engine") or "card").strip().lower()
        code_id = int(jc.get("code_id") or 1031197)
        project_id = client.resolve_project(
            project_id=int(jc.get("project_id") or 70973),
            project_name=str(jc.get("project_name") or "小浣熊"),
        )
        try:
            data = client.get_phone(project_id, engine=engine, code_id=code_id)
        except Exception as exc:
            # Card-engine merchant IDs go offline frequently. Use the live
            # project list to pick another available card instead of failing
            # the whole registration on a stale code_id.
            if engine != "card" or not any(k in str(exc) for k in ("下线", "不存在", "取号失败")):
                raise
            stores = client.get_code_stores(project_id)
            candidates = []
            for store in stores:
                try:
                    cid = int(store.get("code_id") or store.get("id") or 0)
                    available = int(store.get("available_number") or 0)
                    price = float(store.get("price") or 999999)
                except (TypeError, ValueError):
                    continue
                if cid and cid != code_id and available > 0:
                    candidates.append((price, cid, available))
            candidates.sort()
            last_exc = exc
            for _price, cid, _available in candidates[:5]:
                try:
                    data = client.get_phone(project_id, engine="card", code_id=cid)
                    print(f"[!] [xiaohuanxiong] code_id={code_id} 不可用（{exc}），已切换可用卡商 {cid}")
                    code_id = cid
                    break
                except Exception as next_exc:
                    last_exc = next_exc
            else:
                raise last_exc
        self._sms_client = client
        self._jcsms_project_id = project_id
        self.mail_client = self  # runner calls release() in finally
        phone = str(data.get("phone") or "").strip()
        try:
            from core.sms_leases import add_lease

            add_lease(self.config.get("output_dir", "./results"), project_id, phone)
        except Exception as exc:
            print(f"[!] [xiaohuanxiong] 写入号码释放台账失败: {exc}")
        print(
            f"[*] [xiaohuanxiong] 疾驰短信取号成功: engine={engine}, project_id={project_id}, "
            f"code_id={code_id or '-'}, phone={phone[:3]}****{phone[-4:]}"
        )
        return self._split_phone(phone)

    def release(self, mark_status: Any = None) -> bool:
        """Always release the JCSMS number, including on successful registration."""
        if self._sms_client is None:
            return False
        phone = str(getattr(self._sms_client, "phone", "") or "").strip()
        ok = False
        try:
            ok = self._sms_client.release(mark_status)
        finally:
            if ok and phone:
                try:
                    from core.sms_leases import remove_lease

                    remove_lease(self.config.get("output_dir", "./results"), phone)
                except Exception:
                    pass
        return ok

    def prepare_identity(self) -> Dict[str, Any]:
        nation, local_phone = self._normalize_phone()
        if not local_phone:
            nation, local_phone = self._acquire_jcsms_phone()
        if not local_phone:
            raise RuntimeError("未能从疾驰短信取到有效手机号")
        # Keep a normal identity record for the generic ledger; the actual
        # account identity on this site is the phone number.
        ident = generate_identity(locale="US")
        ident["phone"] = f"{nation}{local_phone}"
        ident["username"] = ident["phone"]
        ident["email"] = f"{local_phone}@phone.local"
        self.account_data = ident
        return ident

    def _on_login_response(self, response) -> None:
        """Capture the SMS login response so the access token is not lost."""
        try:
            if "/auth/login/sms" in response.url and response.status == 200:
                payload = response.json()
                if isinstance(payload, dict):
                    self._login_payload = payload
        except Exception:
            pass

    def _cookie_map(self) -> Dict[str, str]:
        try:
            return {str(c.get("name")): str(c.get("value")) for c in self.context.cookies("https://xiaohuanxiong.com")}
        except Exception:
            return {}

    @staticmethod
    def _jwt_payload(token: str) -> Dict[str, Any]:
        try:
            part = str(token or "").split(".")[1]
            part += "=" * (-len(part) % 4)
            payload = json.loads(base64.urlsafe_b64decode(part).decode("utf-8", errors="replace"))
            return payload if isinstance(payload, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _find_key(obj: Any, keys: tuple[str, ...], depth: int = 0) -> str:
        if depth > 5:
            return ""
        if isinstance(obj, dict):
            for key in keys:
                val = obj.get(key)
                if isinstance(val, (str, int)) and str(val).strip():
                    return str(val).strip()
            for val in obj.values():
                found = XiaohuanxiongAdapter._find_key(val, keys, depth + 1)
                if found:
                    return found
        elif isinstance(obj, list):
            for item in obj[:20]:
                found = XiaohuanxiongAdapter._find_key(item, keys, depth + 1)
                if found:
                    return found
        return ""

    def _account_info(self) -> Dict[str, Any]:
        try:
            data = self.page.evaluate(
                """async () => {
                    try {
                        const r = await fetch('/api/iam/v1/account', {
                            credentials: 'include',
                            headers: {'Accept': 'application/json'}
                        });
                        return await r.json();
                    } catch (e) { return null; }
                }"""
            )
        except Exception:
            data = None
        if isinstance(data, dict) and isinstance(data.get("data"), dict):
            data = data["data"]
        if isinstance(data, dict) and isinstance(data.get("user"), dict):
            return data["user"]
        return data if isinstance(data, dict) else {}

    def _build_export_record(self) -> Dict[str, Any]:
        cookies = self._cookie_map()
        login = self._login_payload or {}
        access = str(login.get("access_token") or "").strip()
        access = access or cookies.get("raccoon_token", "") or cookies.get("xhx_token", "")
        refresh = str(login.get("refresh_token") or "").strip() or cookies.get("raccoon_refresh_token", "")
        jwt = self._jwt_payload(access) or self._jwt_payload(cookies.get("raccoon_token", ""))
        user = self._account_info()
        uid = (
            str(user.get("platform_user_id") or user.get("uid") or user.get("id") or "").strip()
            or str(jwt.get("sub") or jwt.get("uid") or "")
        )
        nickname = (
            str(user.get("name") or user.get("nickname") or "").strip()
            or str(jwt.get("name") or jwt.get("nickname") or "")
            or str(self.account_data.get("username") or "")
        )
        enterprise_id = (
            self._find_key(user, ("enterprise_id", "enterpriseId", "org_id", "organization_id"))
            or self._find_key(jwt, ("enterprise_id", "enterpriseId", "org_id", "organization_id"))
        )
        expires_at = 0
        for raw in (jwt.get("exp"), login.get("expires_at"), login.get("expiresAt")):
            try:
                if raw is not None and int(raw) > 0:
                    expires_at = int(raw)
                    break
            except Exception:
                pass
        if not expires_at:
            try:
                expires_at = int(time.time()) + int(login.get("expires_in") or 0)
            except Exception:
                expires_at = 0
        if not expires_at:
            expires_at = int(time.time()) + 30 * 24 * 3600
        device_token = (
            str(login.get("device_token") or login.get("deviceToken") or "").strip()
            or cookies.get("raccoon_device_token", "")
            or cookies.get("device_token", "")
            or uuid.uuid4().hex
        )
        return {
            "account": {
                "uid": uid,
                "enterpriseId": enterprise_id,
                "nickname": nickname,
            },
            "auth": {
                "accessToken": access,
                "refreshToken": refresh,
                "expiresAt": expires_at,
                "domain": urlsplit(self.page.url).hostname or "xiaohuanxiong.com",
                "deviceToken": device_token,
            },
        }

    def _export_account(self) -> bool:
        try:
            from core.exporter import export_xiaohuanxiong_account

            record = self._build_export_record()
            paths = export_xiaohuanxiong_account(record, out_dir=str(self.config.get("output_dir", "./results")))
            self._last_export = paths
            ok = bool(record["auth"]["accessToken"])
            print(f"[+] [xiaohuanxiong] 账号 JSON 已导出: {paths['account_file']}")
            if not ok:
                print("[!] [xiaohuanxiong] 未捕获到 accessToken，请检查登录响应/Cookie")
            return ok
        except Exception as exc:
            print(f"[-] [xiaohuanxiong] 账号 JSON 导出失败: {exc}")
            return False

    def _agree_if_present(self, timeout_ms: int = 2500, *, strict: bool = False) -> bool:
        """Accept the site's service/privacy modal when it appears.

        `strict=True` is used immediately after the send-code click: only the
        actual service/privacy dialog may be clicked, otherwise a hidden
        generic "同意" button can cause a false positive and a duplicate send.
        """
        selectors = [
            "[role='dialog']:has-text('服务协议及隐私保护') button:has-text('同意')",
            "[role='dialog']:has-text('服务协议') button:has-text('同意')",
        ]
        if not strict:
            selectors.extend([
                "[role='dialog'] button:has-text('同意')",
                "[role='dialog'] button:has-text('同意并继续')",
                "button:has-text('同意并继续')",
            ])
        for sel in selectors:
            try:
                loc = self.page.locator(sel).last
                if loc.count() > 0 and loc.is_visible():
                    loc.click(timeout=timeout_ms)
                    time.sleep(0.5)
                    return True
            except Exception:
                continue
        return False

    def _send_already_requested(self) -> bool:
        """Detect the post-send countdown/disabled state of the SMS button."""
        try:
            body_text = self.page.locator("body").inner_text()
            if "秒后重发" in body_text or "验证码已发送" in body_text or "重新发送" in body_text:
                return True
            button_text = " ".join(self.page.locator("button").all_inner_texts())
            if "秒后重发" in button_text or "验证码已发送" in button_text:
                return True
            send_btn = self.page.locator("button:has-text('发送验证码')")
            if send_btn.count() == 0:
                # The send button is replaced by the countdown element.
                return True
            btn = send_btn.first
            return btn.is_visible() and not btn.is_enabled()
        except Exception:
            return False

    def fill_form(self, identity: Dict[str, Any]) -> bool:
        nation, local_phone = self._split_phone(identity.get("phone") or self._cfg_value("phone"))
        if not local_phone:
            print("[-] [xiaohuanxiong] 未提供手机号，无法继续短信登录")
            return False

        print(f"[*] [xiaohuanxiong] 打开登录页，手机号: {nation} {local_phone}")
        self.page.goto(self.target_url(), wait_until="domcontentloaded", timeout=30000)
        self.page.wait_for_selector("#login-identifier", timeout=15000)

        try:
            if nation != "+86":
                # Switch the country selector from the default +86.
                labels = {
                    "+852": "中国香港",
                    "+853": "中国澳门",
                    "+81": "日本",
                }
                try:
                    self.page.locator("button", has_text="+86").first.click(timeout=3000)
                    self.page.locator(f"text={nation}（{labels.get(nation, '')}）").first.click(timeout=3000)
                except Exception:
                    print(f"[!] [xiaohuanxiong] 无法切换国家区号到 {nation}，继续使用页面默认区号")
            human_type(self.page, "#login-identifier", local_phone)
            code = self._cfg_value("sms_code")
            if code:
                # Manual mode: the operator has already requested the code
                # (e.g. on the login page); do not invalidate it by sending again.
                print("[*] [xiaohuanxiong] 使用已提供的短信验证码（不再重复发送）")
            else:
                # First click may either send directly, or open the privacy/terms
                # modal and require a second click after consent. Do not blindly
                # click twice: the second click would wait for a now-disabled
                # button and miss the code that was already delivered.
                if not smart_click(self.page, "button:has-text('发送验证码')"):
                    print("[-] [xiaohuanxiong] 找不到发送验证码按钮")
                    return False
                time.sleep(1.0)
                # Close the consent modal if it is present, but never click
                # "发送验证码" a second time: the first click already sends the
                # SMS on this site, and a second click can only burn another
                # code or fail on the disabled countdown button.
                self._agree_if_present(strict=True)
                for _ in range(10):
                    if self._send_already_requested():
                        break
                    time.sleep(0.5)
                if self._send_already_requested():
                    print("[*] [xiaohuanxiong] 已发送验证码（页面已进入倒计时），继续等待短信")
                else:
                    print("[*] [xiaohuanxiong] 已点击发送，进入验证码等待（不重复点击发送按钮）")
                time.sleep(2)
        except Exception as exc:
            print(f"[-] [xiaohuanxiong] 发送验证码失败: {exc}")
            return False

        if not code and self._sms_client is not None:
            print("[*] [xiaohuanxiong] 等待疾驰短信返回验证码（每 5 秒轮询，最长 120 秒）...")
            try:
                code = self._sms_client.wait_for_code(
                    self._jcsms_project_id,
                    self._sms_client.phone,
                    timeout=120.0,
                )
                print("[+] [xiaohuanxiong] 已收到短信验证码")
            except Exception as exc:
                print(f"[-] [xiaohuanxiong] 疾驰短信取码失败: {exc}")
                return False
        if not code:
            print("[!] [xiaohuanxiong] 短信已请求；缺少验证码。请在 config.json defaults.sms_code 或 XHX_SMS_CODE 提供验证码后重试。")
            return False

        try:
            human_type(self.page, "#login-code", code)
            print("[*] [xiaohuanxiong] 已填写短信验证码")
            return True
        except Exception as exc:
            print(f"[-] [xiaohuanxiong] 填写验证码失败: {exc}")
            return False

    def submit_and_confirm(self) -> bool:
        try:
            self.page.on("response", self._on_login_response)
            if not smart_click(self.page, "button[type='submit']:has-text('登录')"):
                if not smart_click(self.page, "button:has-text('登录')"):
                    print("[-] [xiaohuanxiong] 找不到登录按钮")
                    return False

            deadline = time.time() + 30
            while time.time() < deadline:
                self._agree_if_present()
                current = self.page.url.lower()
                if "/login" not in current and "xiaohuanxiong.com" in current:
                    time.sleep(1.0)
                    self._export_account()
                    print(f"[+] [xiaohuanxiong] 登录成功，当前 URL: {self.page.url}")
                    return True
                if self.page.locator("text=登录成功").count() > 0:
                    time.sleep(1.0)
                    self._export_account()
                    print("[+] [xiaohuanxiong] 页面出现登录成功提示")
                    return True
                time.sleep(1)

            print(f"[-] [xiaohuanxiong] 登录后未确认进入工作区，当前 URL: {self.page.url}")
            return False
        except Exception as exc:
            print(f"[-] [xiaohuanxiong] 登录确认失败: {exc}")
            return False
