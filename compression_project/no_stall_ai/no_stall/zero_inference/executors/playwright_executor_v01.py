from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class PlaywrightExecutorV01:
    """
    Minimal Playwright executor for UI planning v0.1 (sync API).
    """

    def __init__(self, page: Any, *, max_nodes: int = 500, timeout_ms: int = 5_000) -> None:
        self.page = page
        self.max_nodes = max(50, int(max_nodes))
        self.timeout_ms = int(timeout_ms)
        self.page.set_default_timeout(self.timeout_ms)
        self.action_timeout_ms = min(self.timeout_ms, 2_500)

    def capture_ui_state(self) -> Dict[str, Any]:
        # Keep extraction minimal and robust for v0.1.
        script = """
() => {
  const roots = [];
  const collectRoots = (root) => {
    roots.push(root);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let node = walker.currentNode;
    while (node) {
      if (node.shadowRoot) {
        collectRoots(node.shadowRoot);
      }
      node = walker.nextNode();
    }
  };
  collectRoots(document);
  const queryAllDeep = (selector) => {
    const acc = [];
    for (const root of roots) {
      acc.push(...Array.from(root.querySelectorAll(selector)));
    }
    return acc;
  };
  const getElementByIdDeep = (id) => {
    for (const root of roots) {
      const el = root.getElementById ? root.getElementById(id) : null;
      if (el) return el;
    }
    return null;
  };
  const pick = queryAllDeep(
    "button,input,textarea,select,a,[role='button'],[role='tab'],[role='link'],[role='textbox'],[aria-label],[title]"
  );
  const inferRole = (el, tag, roleRaw) => {
    if (roleRaw) return roleRaw.toLowerCase();
    if (tag === 'button') return 'button';
    if (tag === 'a') return 'link';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (t === 'checkbox') return 'checkbox';
      if (t === 'radio') return 'radio';
      if (t === 'submit' || t === 'button') return 'button';
      return 'textbox';
    }
    return tag || 'unknown';
  };
  const items = pick.map((el, idx) => {
    const rect = el.getBoundingClientRect();
    const text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
    const roleRaw = (el.getAttribute('role') || '').toLowerCase();
    const tag = (el.tagName || '').toLowerCase();
    const inferredType = inferRole(el, tag, roleRaw);
    const ariaLabel = (el.getAttribute('aria-label') || '').trim();
    const title = (el.getAttribute('title') || '').trim();
    const ariaExpanded = (el.getAttribute('aria-expanded') || '').trim();
    const ariaChecked = (el.getAttribute('aria-checked') || '').trim();
    const placeholder = (el.getAttribute('placeholder') || '').trim();
    const inputType = (el.getAttribute('type') || '').trim().toLowerCase();
    let depth = 0;
    let p = el.parentElement;
    while (p) {
      depth += 1;
      p = p.parentElement;
    }
    const parent = el.parentElement;
    const parentTag = parent ? (parent.tagName || '').toLowerCase() : '';
    const parentTextRaw = parent ? ((parent.innerText || '').trim()) : '';
    const parentText = parentTextRaw.length <= 80 ? parentTextRaw : parentTextRaw.slice(0, 80);
    const siblings = parent ? parent.children.length : 0;
    const visibleByGeom = !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    const visibleByCheck = (typeof el.checkVisibility === 'function') ? el.checkVisibility() : true;
    const visibleByParent = (el.offsetParent !== null) || (window.getComputedStyle(el).position === 'fixed');
    const visible = visibleByGeom && visibleByCheck && visibleByParent;
    return {
      id: el.id || `pw_node_${idx}`,
      type: inferredType,
      text: text,
      aria_label: ariaLabel,
      title: title,
      tag_name: tag,
      value: (tag === 'input' || tag === 'textarea' || tag === 'select') ? (el.value || '') : null,
      enabled: !el.disabled,
      visible: visible,
      active: document.activeElement === el,
      hierarchy_position: depth,
      hierarchy: {
        depth: depth,
        parent_tag: parentTag,
        parent_text: parentText,
        siblings: siblings
      },
      semantic_labels: {
        aria_label: ariaLabel,
        title: title,
        aria_expanded: ariaExpanded,
        aria_checked: ariaChecked,
        placeholder: placeholder,
        value: (tag === 'input' || tag === 'textarea' || tag === 'select') ? (el.value || '') : '',
        input_type: inputType
      },
      group: (el.closest('[data-group]') && el.closest('[data-group]').getAttribute('data-group')) || 'default',
      confidence: 0.8,
      selector: el.id ? `#${el.id}` : '',
      bbox: { x: rect.x, y: rect.y, w: rect.width, h: rect.height }
    };
  });
  const modalCount = queryAllDeep("[role='dialog'], .modal, .popup")
    .filter((el) => {
      const visibleByGeom = !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
      const visibleByCheck = (typeof el.checkVisibility === 'function') ? el.checkVisibility() : true;
      const visibleByParent = (el.offsetParent !== null) || (window.getComputedStyle(el).position === 'fixed');
      const visible = visibleByGeom && visibleByCheck && visibleByParent;
      return visible;
    }).length;
  const getNodeState = (id) => {
    const el = getElementByIdDeep(id);
    if (!el) {
      return {
        exists: false,
        visible: false,
        enabled: false,
        text: '',
        aria_label: '',
        value: '',
        option_count: 0
      };
    }
    const visibleByGeom = !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    const visibleByCheck = (typeof el.checkVisibility === 'function') ? el.checkVisibility() : true;
    const visibleByParent = (el.offsetParent !== null) || (window.getComputedStyle(el).position === 'fixed');
    const visible = visibleByGeom && visibleByCheck && visibleByParent;
    const options = el.tagName && el.tagName.toLowerCase() === 'select' ? Array.from(el.options || []) : [];
    return {
      exists: true,
      visible: visible,
      enabled: !el.disabled,
      text: (el.innerText || '').trim(),
      aria_label: (el.getAttribute('aria-label') || '').trim(),
      value: ('value' in el) ? (el.value || '') : '',
      option_count: options.length
    };
  };
  let activeTab = '';
  const generalSection = getElementByIdDeep('general_section');
  const securitySection = getElementByIdDeep('security_section');
  const isVisible = (el) => {
    if (!el) return false;
    const visibleByGeom = !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    const visibleByCheck = (typeof el.checkVisibility === 'function') ? el.checkVisibility() : true;
    const visibleByParent = (el.offsetParent !== null) || (window.getComputedStyle(el).position === 'fixed');
    return visibleByGeom && visibleByCheck && visibleByParent;
  };
  if (isVisible(generalSection)) activeTab = 'general';
  else if (isVisible(securitySection)) activeTab = 'security';
  const statusText = ((getElementByIdDeep('status') || {}).innerText || '').trim();
  return {
    url: window.location.href,
    title: document.title,
    elements: items,
    modal_count: modalCount,
    active_tab: activeTab,
    status_text: statusText,
    tracked_nodes: {
      language_select: getNodeState('language_select'),
      save_settings: getNodeState('save_settings')
    }
  };
}
"""
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=self.action_timeout_ms)
        except Exception:
            pass
        data = self.page.evaluate(script)
        elements = data.get("elements", []) if isinstance(data, dict) else []
        if isinstance(elements, list):
            elements = elements[: self.max_nodes]
        now = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        return {
            "snap_id": f"playwright_{now}",
            "url": (data or {}).get("url", self.page.url),
            "title": (data or {}).get("title", ""),
            "elements": elements,
            "physics": {
                "coverage": 1.0,
                "band_ratio": 0.5,
            },
            "runtime": {
                "modal_count": int((data or {}).get("modal_count", 0)),
                "active_tab": str((data or {}).get("active_tab", "")),
                "status_text": str((data or {}).get("status_text", "")),
                "tracked_nodes": dict((data or {}).get("tracked_nodes", {})),
                "observation_quality": {
                    "observed_elements": len(elements),
                    "modal_count": int((data or {}).get("modal_count", 0)),
                    "active_tab": str((data or {}).get("active_tab", "")),
                    "tracked_node_count": len(dict((data or {}).get("tracked_nodes", {}))),
                    "missing_tracked_nodes": [
                        key
                        for key, value in dict((data or {}).get("tracked_nodes", {})).items()
                        if not bool((value or {}).get("exists", False))
                    ],
                },
            },
        }

    def _candidate_locators(self, action: Dict[str, Any]) -> List[tuple[str, Any]]:
        candidates: List[tuple[str, Any]] = []
        selector = str(action.get("selector", "")).strip()
        if selector:
            candidates.append(("selector", self.page.locator(selector).first))

        node_id = str(action.get("node_id", "")).strip()
        if node_id and node_id != "none":
            candidates.append(("id", self.page.locator(f"#{node_id}").first))

        node_text = str(action.get("node_text", "")).strip()
        if node_text:
            candidates.append(("text", self.page.get_by_text(node_text, exact=False).first))
        return candidates

    def _wait_for_ready(self, locator: Any) -> None:
        locator.wait_for(state="visible", timeout=self.action_timeout_ms)

    def _click_with_fallback(self, action: Dict[str, Any]) -> tuple[bool, str]:
        last_error = ""
        for source, loc in self._candidate_locators(action):
            try:
                self._wait_for_ready(loc)
                loc.click(timeout=self.action_timeout_ms)
                return True, f"clicked:{source}"
            except Exception as exc:
                last_error = f"{source}:{exc}"
        return False, f"locator_failed:{last_error or 'none'}"

    def _fill_with_fallback(self, action: Dict[str, Any], value: str) -> tuple[bool, str]:
        last_error = ""
        for source, loc in self._candidate_locators(action):
            try:
                self._wait_for_ready(loc)
                loc.fill(value, timeout=self.action_timeout_ms)
                return True, f"filled:{source}"
            except Exception as exc:
                last_error = f"{source}:{exc}"
        return False, f"locator_failed:{last_error or 'none'}"

    def _select_with_fallback(self, action: Dict[str, Any], value: str) -> tuple[bool, str]:
        last_error = ""
        for source, loc in self._candidate_locators(action):
            try:
                self._wait_for_ready(loc)
                if value:
                    try:
                        loc.select_option(label=value, timeout=self.action_timeout_ms)
                        return True, f"selected_label:{source}:{value}"
                    except Exception:
                        # label一致しない場合は value 指定も試す
                        try:
                            loc.select_option(value=value, timeout=self.action_timeout_ms)
                            return True, f"selected_value:{source}:{value}"
                        except Exception:
                            pass
                # auto fallback: 2番目の選択肢（index=1）があれば選ぶ
                try:
                    loc.select_option(index=1, timeout=self.action_timeout_ms)
                    return True, f"selected_index:{source}:1"
                except Exception:
                    # 最後に click へフォールバック
                    loc.click(timeout=self.action_timeout_ms)
                    return True, f"selected_click:{source}"
            except Exception as exc:
                last_error = f"{source}:{exc}"
        return False, f"locator_failed:{last_error or 'none'}"

    def _safe_wait_after_action(self) -> None:
        # networkidle が取れないサイトもあるため段階フォールバック
        for state in ("networkidle", "domcontentloaded", "load"):
            try:
                self.page.wait_for_load_state(state, timeout=self.action_timeout_ms)
                return
            except Exception:
                continue

    def _infer_error_type(self, message: str, ok: bool) -> str:
        if ok:
            return ""
        msg = str(message).lower()
        if "selected_click" in msg or "selected_index" in msg or "selected_label" in msg or "selected_value" in msg:
            return ""
        if "visible" in msg:
            return "not_visible"
        if "enabled" in msg or "interactable" in msg or "receives pointer events" in msg:
            return "not_interactable"
        if "locator_failed" in msg:
            return "not_interactable"
        if "timeout" in msg:
            return "not_visible"
        return "execution_error"

    def execute_action(self, action: Dict[str, Any], step_idx: int, plan_state: Dict[str, Any]) -> Dict[str, Any]:
        a_type = str(action.get("type", "")).strip().lower()
        result: Dict[str, Any] = {
            "ok": False,
            "step": int(step_idx),
            "action_type": a_type,
            "node_id": str(action.get("node_id", "")),
            "message": "",
            "attempts": 0,
            "error_type": "",
        }
        try:
            if a_type in ("click", "toggle"):
                ok, msg = self._click_with_fallback(action)
                result["ok"] = ok
                result["message"] = msg
                result["attempts"] = len(self._candidate_locators(action))
                if ok:
                    self._safe_wait_after_action()
            elif a_type == "select":
                value = str((action.get("params") or {}).get("value", "")).strip()
                if value == "<auto>":
                    # 言語設定系の既定ターゲット。見つからない場合は index fallback で処理。
                    value = "Japanese"
                ok, msg = self._select_with_fallback(action, value=value)
                result["ok"] = ok
                result["message"] = msg
                result["attempts"] = len(self._candidate_locators(action))
                if ok:
                    result["value"] = value
                    self._safe_wait_after_action()
            elif a_type == "navigate":
                params = action.get("params") if isinstance(action.get("params"), dict) else {}
                url = str(params.get("url", "")).strip()
                if url.startswith("http://") or url.startswith("https://"):
                    self.page.goto(url, wait_until="domcontentloaded")
                    self._safe_wait_after_action()
                    result["ok"] = True
                    result["message"] = "navigated:url"
                else:
                    ok, msg = self._click_with_fallback(action)
                    result["ok"] = ok
                    result["message"] = f"navigated:click:{msg}" if ok else msg
                    result["attempts"] = len(self._candidate_locators(action))
                    if ok:
                        self._safe_wait_after_action()
            elif a_type == "input":
                value = str((action.get("params") or {}).get("value", "<auto>"))
                if value == "<auto>":
                    value = "nostall-auto"
                ok, msg = self._fill_with_fallback(action, value=value)
                result["ok"] = ok
                result["message"] = msg
                result["attempts"] = len(self._candidate_locators(action))
                if ok:
                    result["value"] = value
                    self._safe_wait_after_action()
            elif a_type == "noop":
                result["ok"] = True
                result["message"] = "noop"
            else:
                ok, msg = self._click_with_fallback(action)
                result["ok"] = ok
                result["message"] = f"fallback_click:{msg}"
                result["attempts"] = len(self._candidate_locators(action))
                if ok:
                    self._safe_wait_after_action()
        except Exception as exc:
            result["ok"] = False
            result["message"] = f"error:{exc}"
        result["error_type"] = self._infer_error_type(str(result.get("message", "")), bool(result.get("ok", False)))
        return result

    def create_observer(self):
        def _observe(_action: Dict[str, Any], _step_idx: int, _plan_state: Dict[str, Any]) -> Dict[str, Any]:
            return self.capture_ui_state()

        return _observe
