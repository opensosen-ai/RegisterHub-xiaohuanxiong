(() => {
  "use strict";
  if (window.__XHX_CONSOLE_INTEGRATION__) return;
  window.__XHX_CONSOLE_INTEGRATION__ = true;

  const NAV_LABEL = "小浣熊注册";
  const NAV_ID = "xhx-console-nav";
  const JCSMS_ID = "xhx-jcsms-nav";
  const ASSETS_DOWNLOAD_ID = "xhx-assets-download";
  const JCSMS_URL = "https://www.jcsms.cc/index/index/reg?invite_code=NK6EG7YK";
  const OVERLAY_ID = "xhx-console-overlay";

  function findNavButton(label) {
    return Array.from(document.querySelectorAll("button")).find((btn) => {
      const text = (btn.innerText || "").trim();
      return text === label || text.includes(label);
    });
  }

  function findStudioButton() {
    return findNavButton("站点工坊");
  }

  function addStyles() {
    if (document.getElementById("xhx-console-integration-style")) return;
    const style = document.createElement("style");
    style.id = "xhx-console-integration-style";
    style.textContent = `
      #xhx-console-overlay {
        position: fixed; inset: 0; z-index: 2147483000;
        display: flex; align-items: center; justify-content: center;
        padding: 22px; background: rgba(5, 9, 15, .72);
        backdrop-filter: blur(8px);
      }
      #xhx-console-overlay .xhx-console-panel {
        width: min(1320px, 100%); height: min(920px, 100%);
        background: #0d1117; border: 1px solid #30363d; border-radius: 16px;
        box-shadow: 0 30px 100px #000a; overflow: hidden; position: relative;
      }
      #xhx-console-overlay iframe { width: 100%; height: 100%; border: 0; background: #0d1117; }
      #xhx-console-overlay .xhx-console-close {
        position: absolute; right: 12px; top: 10px; z-index: 2;
        border: 1px solid #30363d; background: #161b22; color: #e6edf3;
        border-radius: 9px; padding: 7px 11px; cursor: pointer; font-size: 12px;
      }
      #xhx-console-overlay .xhx-console-close:hover { border-color: #58a6ff; }
      #xhx-console-nav .xhx-nav-badge,
      #xhx-jcsms-nav .xhx-nav-badge {
        margin-left: auto; font-size: 9px; line-height: 1; font-weight: 700;
        color: #061321; background: #58a6ff; border-radius: 999px; padding: 3px 6px;
        letter-spacing: .02em;
      }
      #xhx-console-nav.xhx-nav-highlight {
        margin: 4px 0; height: 36px; color: #fff !important;
        background: linear-gradient(90deg, #1f6feb 0%, #7c3aed 100%) !important;
        border: 1px solid #58a6ff; box-shadow: 0 6px 18px #1f6feb55;
        font-weight: 700;
      }
      #xhx-jcsms-nav { color: #bc8cff !important; }
      #xhx-jcsms-nav .xhx-nav-badge { background: #bc8cff; }
      #xhx-assets-download {
        margin-left: 8px; border-color: #3fb950 !important; color: #3fb950 !important;
        font-weight: 700;
      }
      #xhx-assets-download:hover { background: #17351f !important; }
    `;
    document.head.appendChild(style);
  }

  function openConsole() {
    addStyles();
    if (document.getElementById(OVERLAY_ID)) return;
    const overlay = document.createElement("div");
    overlay.id = OVERLAY_ID;
    overlay.innerHTML = `
      <div class="xhx-console-panel">
        <button class="xhx-console-close" type="button">关闭</button>
        <iframe title="小浣熊注册控制台" src="/xiaohuanxiong?embedded=1"></iframe>
      </div>`;
    document.body.appendChild(overlay);
    const close = () => {
      const el = document.getElementById(OVERLAY_ID);
      if (el) el.remove();
      document.body.style.overflow = "";
    };
    overlay.querySelector(".xhx-console-close").addEventListener("click", close);
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) close();
    });
    const onKey = (event) => {
      if (event.key === "Escape") {
        close();
        document.removeEventListener("keydown", onKey);
      }
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
  }

  function findButtonByText(label) {
    return Array.from(document.querySelectorAll("button")).find((btn) => {
      const text = (btn.innerText || "").trim().replace(/\s+/g, " ");
      return text === label;
    });
  }

  function downloadXhxJson() {
    fetch("/api/xiaohuanxiong/accounts", { headers: { "Accept": "application/json" } })
      .then((res) => res.json())
      .then((data) => {
        const accounts = Array.isArray(data.accounts) ? data.accounts : [];
        if (!accounts.length) {
          window.alert("暂无可导出的小浣熊账号 JSON");
          return;
        }
        const blob = new Blob(
          [JSON.stringify({ accounts }, null, 2)],
          { type: "application/json;charset=utf-8" }
        );
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "xiaohuanxiong_accounts.json";
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      })
      .catch((err) => window.alert("下载账号 JSON 失败: " + err.message));
  }

  function addAssetsButton() {
    if (location.pathname !== "/assets" || document.getElementById(ASSETS_DOWNLOAD_ID)) return;
    const exportBtn = findButtonByText("导出");
    if (!exportBtn || !exportBtn.parentElement) return;
    const btn = exportBtn.cloneNode(true);
    btn.id = ASSETS_DOWNLOAD_ID;
    btn.removeAttribute("data-tour");
    btn.removeAttribute("disabled");
    btn.removeAttribute("aria-haspopup");
    btn.removeAttribute("aria-expanded");
    btn.disabled = false;
    btn.setAttribute("type", "button");
    btn.textContent = "下载小浣熊 JSON";
    btn.addEventListener("click", downloadXhxJson);
    exportBtn.insertAdjacentElement("afterend", btn);
  }

  function cloneNavButton(source, id, label, badgeText) {
    const btn = source.cloneNode(true);
    btn.id = id;
    btn.removeAttribute("data-tour");
    btn.removeAttribute("aria-current");
    btn.setAttribute("type", "button");
    const labelNode = btn.querySelector("span:last-child span");
    if (labelNode) labelNode.textContent = label;
    else btn.textContent = label;
    if (!btn.querySelector(".xhx-nav-badge")) {
      const badge = document.createElement("span");
      badge.className = "xhx-nav-badge";
      badge.textContent = badgeText;
      const lastSpan = btn.querySelector("span:last-child");
      if (lastSpan) lastSpan.appendChild(badge);
    }
    return btn;
  }

  function addNavButton() {
    const studio = findStudioButton();
    if (!studio || !studio.parentElement || !studio.parentElement.parentElement) return false;
    // Each nav item is wrapped in <span class="inline-flex w-full">; the
    // parent group holds the "工作台" heading plus one wrapper per item.
    const studioWrap = studio.parentElement;
    const group = studioWrap.parentElement;

    function wrap(button) {
      const span = document.createElement("span");
      span.className = "inline-flex w-full";
      span.appendChild(button);
      return span;
    }

    if (!document.getElementById(NAV_ID)) {
      const btn = cloneNavButton(studio, NAV_ID, NAV_LABEL, "主推");
      btn.classList.add("xhx-nav-highlight");
      btn.addEventListener("click", openConsole);
      // Insert immediately after the "工作台" group heading, i.e. at the
      // most visible position of the main workbench sidebar.
      group.insertBefore(wrap(btn), group.children[1] || null);
    }

    if (!document.getElementById(JCSMS_ID)) {
      const link = cloneNavButton(studio, JCSMS_ID, "疾驰短信 · 注册邀请", "邀请");
      link.classList.add("xhx-jcsms-nav");
      link.addEventListener("click", () => window.open(JCSMS_URL, "_blank", "noopener,noreferrer"));
      const consoleWrap = document.getElementById(NAV_ID)?.parentElement;
      if (consoleWrap && consoleWrap.parentElement === group) {
        group.insertBefore(wrap(link), consoleWrap.nextSibling);
      } else {
        group.insertBefore(wrap(link), group.children[1] || null);
      }
    }
    return true;
  }

  function boot() {
    addStyles();
    addNavButton();
    addAssetsButton();
    // Keep entries present across React route renders.
    const observer = new MutationObserver(() => {
      addNavButton();
      addAssetsButton();
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
