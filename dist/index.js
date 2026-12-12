const manifest = { name: "Deck Guide AI" };
const API_VERSION = 2;

const internalAPIConnection =
  window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit;

if (!internalAPIConnection) {
  throw new Error(
    "[@decky/api]: Failed to connect to the loader as the loader API was not initialized."
  );
}

let api;
try {
  api = internalAPIConnection.connect(API_VERSION, manifest.name);
} catch {
  api = internalAPIConnection.connect(1, manifest.name);
}

const callable = api.callable;
const definePlugin = (fn) => (...args) => fn(...args);

const h = SP_REACT.createElement;
const Fragment = SP_REACT.Fragment;

// Backend RPCs
const getStateRpc = callable("get_state");
const saveSettingsRpc = callable("save_settings");
const syncGameContextRpc = callable("sync_game_context");
const clearConversationRpc = callable("clear_conversation");
const captureScreenshotRpc = callable("capture_screenshot");
const startRecordingRpc = callable("start_recording");
const stopRecordingRpc = callable("stop_recording");
const cancelRecordingRpc = callable("cancel_recording");
const startQueryRpc = callable("start_query");
const cancelQueryRpc = callable("cancel_query");
const stopSpeakingRpc = callable("stop_speaking");
const speakLastRpc = callable("speak_last");
const toggleSpeakMessageRpc = callable("toggle_speak_message");

function getAppNameById(appid) {
  try {
    const overview = window.appStore?.GetAppOverviewByAppID?.(Number(appid));
    if (overview?.display_name) {
      return String(overview.display_name);
    }
  } catch {
    // ignore
  }
  return appid ? `App ${appid}` : "";
}

function getCurrentRunningGame() {
  try {
    const mainApp = DFL?.Router?.MainRunningApp;
    if (mainApp && mainApp.appid) {
      const appId = String(mainApp.appid);
      return {
        isRunning: true,
        appId,
        gameName: String(mainApp.display_name || getAppNameById(appId) || ""),
      };
    }
  } catch {
    // ignore
  }
  try {
    const runningApps = DFL?.Router?.RunningApps;
    if (Array.isArray(runningApps) && runningApps.length > 0 && runningApps[0]?.appid) {
      const appId = String(runningApps[0].appid);
      return {
        isRunning: true,
        appId,
        gameName: String(runningApps[0].display_name || getAppNameById(appId) || ""),
      };
    }
  } catch {
    // ignore
  }
  return { isRunning: false, appId: "", gameName: "" };
}

function formatDuration(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${m}:${rem < 10 ? "0" : ""}${rem}`;
}

// --- Clean monochrome SVG icons (inherit native SteamOS button text color) ---
function SvgIcon({ size = 15, color, children }) {
  return h(
    "svg",
    {
      width: String(size),
      height: String(size),
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: color || "currentColor",
      strokeWidth: "2",
      strokeLinecap: "round",
      strokeLinejoin: "round",
      style: { display: "block", flexShrink: 0 },
    },
    children
  );
}

function GuideIcon() {
  return h(
    SvgIcon,
    { size: 18 },
    h("circle", { cx: "12", cy: "12", r: "9" }),
    h("polygon", { points: "16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" })
  );
}

function MicIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("rect", { x: "9", y: "2", width: "6", height: "12", rx: "3" }),
    h("path", { d: "M5 10a7 7 0 0 0 14 0" }),
    h("line", { x1: "12", y1: "17", x2: "12", y2: "22" }),
    h("line", { x1: "8", y1: "22", x2: "16", y2: "22" })
  );
}

function StopIcon({ size = 13, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("rect", { x: "5", y: "5", width: "14", height: "14", rx: "2", fill: color || "currentColor" })
  );
}

function SendIcon({ size = 13, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("line", { x1: "22", y1: "2", x2: "11", y2: "13" }),
    h("polygon", { points: "22 2 15 22 11 13 2 9 22 2" })
  );
}

function CameraIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("path", { d: "M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" }),
    h("circle", { cx: "12", cy: "13", r: "4" })
  );
}

function EyeIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("path", { d: "M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z" }),
    h("circle", { cx: "12", cy: "12", r: "3" })
  );
}

function GearIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("circle", { cx: "12", cy: "12", r: "3" }),
    h("path", {
      d: "M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z",
    })
  );
}

function PlusIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("line", { x1: "12", y1: "5", x2: "12", y2: "19" }),
    h("line", { x1: "5", y1: "12", x2: "19", y2: "12" })
  );
}

function CloseIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("line", { x1: "18", y1: "6", x2: "6", y2: "18" }),
    h("line", { x1: "6", y1: "6", x2: "18", y2: "18" })
  );
}

function BackIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("polyline", { points: "15 18 9 12 15 6" })
  );
}

function VolumeIcon({ size = 12, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("polygon", { points: "11 5 6 9 2 9 2 15 6 15 11 19 11 5" }),
    h("path", { d: "M15.54 8.46a5 5 0 0 1 0 7.07" })
  );
}

function VolumeOffIcon({ size = 14, color }) {
  return h(
    SvgIcon,
    { size, color },
    h("polygon", { points: "11 5 6 9 2 9 2 15 6 15 11 19 11 5" }),
    h("line", { x1: "23", y1: "9", x2: "17", y2: "15" }),
    h("line", { x1: "17", y1: "9", x2: "23", y2: "15" })
  );
}

function renderInline(text) {
  const parts = [];
  const regex = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let lastIndex = 0;
  let match;
  let idx = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      parts.push(
        h(
          "strong",
          { key: `b_${idx++}`, style: { color: "#ffffff", fontWeight: 600 } },
          token.slice(2, -2)
        )
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      parts.push(
        h(
          "code",
          {
            key: `c_${idx++}`,
            style: {
              background: "rgba(255,255,255,0.1)",
              padding: "0 3px",
              borderRadius: "2px",
              fontSize: "0.94em",
            },
          },
          token.slice(1, -1)
        )
      );
    }
    lastIndex = regex.lastIndex;
  }
  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }
  return parts.length > 0 ? parts : [text];
}

function renderMarkdownLines(text) {
  const rawLines = String(text || "").split("\n");
  const nodes = [];
  for (let i = 0; i < rawLines.length; i++) {
    const trimmed = rawLines[i].trim();
    if (!trimmed) {
      nodes.push(h("div", { key: `sp_${i}`, style: { height: "4px" } }));
      continue;
    }
    const heading = trimmed.match(/^#{1,3}\s+(.+)$/);
    if (heading) {
      nodes.push(
        h(
          "div",
          { key: `h_${i}`, style: { fontWeight: 600, color: "#ffffff", marginBottom: "2px" } },
          renderInline(heading[1])
        )
      );
      continue;
    }
    const bullet = trimmed.match(/^[-*•]\s+(.+)$/);
    if (bullet) {
      nodes.push(
        h(
          "div",
          { key: `li_${i}`, style: { display: "flex", gap: "5px", marginBottom: "2px" } },
          h("span", { style: { opacity: 0.65, flexShrink: 0 } }, "•"),
          h("span", { style: { flex: 1 } }, renderInline(bullet[1]))
        )
      );
      continue;
    }
    nodes.push(
      h(
        "div",
        { key: `p_${i}`, style: { marginBottom: "2px" } },
        renderInline(trimmed)
      )
    );
  }
  return nodes;
}

// Single cohesive clickable reply chunk:
// - Whole assistant reply is ONE focusable chunk
// - Press A (or tap) to play / stop its cached Gemini Cloud TTS audio
// - If taller than the viewport, D-pad Up/Down smoothly scrolls within the chunk before moving focus
function ReplyChunk({
  text,
  usedSearch,
  isSpeaking,
  isLoadingTts,
  isCached,
  onToggleSpeak,
  getScrollContainer,
}) {
  const [focused, setFocused] = SP_REACT.useState(false);
  const domRef = SP_REACT.useRef(null);

  const handleFocus = () => {
    setFocused(true);
    try {
      domRef.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
    } catch {
      // ignore
    }
  };

  // Allow D-pad UP/DOWN to smoothly scroll tall replies inside the chat pane before leaving focus
  const handleDirection = (evt) => {
    try {
      const btn = evt?.detail?.button;
      const scroller = getScrollContainer?.();
      const el = domRef.current;
      if (!scroller || !el) return false;
      const sRect = scroller.getBoundingClientRect();
      const eRect = el.getBoundingClientRect();
      // GamepadButton.DIR_UP = 9, DIR_DOWN = 10 in Steam Deck DFL
      if (btn === 9 && eRect.top < sRect.top - 4) {
        scroller.scrollTop = Math.max(0, scroller.scrollTop - 130);
        evt.stopPropagation?.();
        return true;
      }
      if (btn === 10 && eRect.bottom > sRect.bottom + 4) {
        scroller.scrollTop = Math.min(scroller.scrollHeight, scroller.scrollTop + 130);
        evt.stopPropagation?.();
        return true;
      }
    } catch {
      // let default gamepad nav proceed
    }
    return false;
  };

  let ttsStatusLabel = isCached ? "按 A 朗读（已缓存）" : "按 A 朗读";
  let ttsColor = "rgba(220, 222, 223, 0.5)";
  if (isLoadingTts) {
    ttsStatusLabel = "正在合成语音…";
    ttsColor = "#1a9fff";
  } else if (isSpeaking) {
    ttsStatusLabel = "朗读中 · 按 A 停止";
    ttsColor = "#1a9fff";
  }

  return h(
    DFL.Focusable,
    {
      onFocus: handleFocus,
      onBlur: () => setFocused(false),
      onActivate: onToggleSpeak,
      onClick: onToggleSpeak,
      onGamepadDirection: handleDirection,
      style: {
        padding: "6px 7px",
        marginBottom: "8px",
        borderRadius: "2px",
        background: focused ? "rgba(255, 255, 255, 0.14)" : "rgba(255, 255, 255, 0.04)",
        borderLeft: focused
          ? "2px solid #ffffff"
          : isSpeaking || isLoadingTts
          ? "2px solid #1a9fff"
          : "2px solid transparent",
        fontSize: "12.5px",
        lineHeight: 1.46,
        color: "#dcdedf",
        wordBreak: "break-word",
        cursor: "pointer",
      },
    },
    h(
      "div",
      { ref: domRef },
      renderMarkdownLines(text),
      h(
        "div",
        {
          style: {
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "8px",
            marginTop: "5px",
            paddingTop: "4px",
            borderTop: "1px solid rgba(255, 255, 255, 0.06)",
            fontSize: "10.5px",
            color: ttsColor,
          },
        },
        h(
          "span",
          { style: { display: "inline-flex", alignItems: "center", gap: "4px" } },
          h(VolumeIcon, { size: 11, color: ttsColor }),
          ttsStatusLabel
        ),
        usedSearch
          ? h("span", { style: { color: "rgba(220, 222, 223, 0.45)" } }, "已联网核实")
          : null
      )
    )
  );
}

// 100% Native unmodified SteamOS DFL.DialogButton
function NativeIconButton({ children, onClick, disabled, style }) {
  return h(
    DFL.DialogButton,
    {
      onClick: disabled ? undefined : onClick,
      disabled: Boolean(disabled),
      style: Object.assign(
        {
          minWidth: 0,
          width: "auto",
          minHeight: "32px",
          padding: "5px 6px",
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          gap: "4px",
          fontSize: "12px",
          lineHeight: 1,
          boxSizing: "border-box",
          flexShrink: 0,
        },
        style || {}
      ),
    },
    children
  );
}

// Compact dynamic Decky header titleView showing current game name (0 extra height!)
const titleListeners = new Set();
let currentTitleGame = "";
function setTitleGameName(name) {
  currentTitleGame = name || "";
  titleListeners.forEach((fn) => {
    try {
      fn(currentTitleGame);
    } catch {
      // ignore
    }
  });
}

function PluginTitleView() {
  const [game, setGame] = SP_REACT.useState(
    () => currentTitleGame || getCurrentRunningGame().gameName || ""
  );
  SP_REACT.useEffect(() => {
    const fn = (g) => setGame(g);
    titleListeners.add(fn);
    return () => titleListeners.delete(fn);
  }, []);

  return h(
    "div",
    {
      className: DFL.staticClasses.Title,
      style: {
        fontSize: "13px",
        fontWeight: 600,
        overflow: "hidden",
        textOverflow: "ellipsis",
        whiteSpace: "nowrap",
        maxWidth: "230px",
      },
    },
    game || "攻略助手"
  );
}

const stateListeners = new Set();
function notifyStateChanged(nextState) {
  stateListeners.forEach((fn) => {
    try {
      fn(nextState);
    } catch {
      // ignore
    }
  });
}

const startGoogleLogin = callable("start_google_login");
const googleLoginStatus = callable("google_login_status");
const submitGoogleCode = callable("submit_google_code");
const cancelGoogleLogin = callable("cancel_google_login");
const saveTtsKey = callable("save_tts_key");

function AccountSetup({ settings, refresh }) {
  const [login, setLogin] = SP_REACT.useState({ phase: "idle" });
  const [code, setCode] = SP_REACT.useState("");
  const [key, setKey] = SP_REACT.useState("");
  const [editKey, setEditKey] = SP_REACT.useState(false);
  const [notice, setNotice] = SP_REACT.useState("");
  const [busy, setBusy] = SP_REACT.useState(false);
  const pending = SP_REACT.useRef(false);
  const generation = SP_REACT.useRef(0);
  const active = ["starting", "waiting", "working"].includes(login.phase);

  SP_REACT.useEffect(() => {
    let mounted = true;
    let timer;
    async function poll() {
      const current = generation.current;
      try {
        const status = await googleLoginStatus();
        if (mounted && !pending.current && current === generation.current) setLogin(status);
      } catch {
        if (mounted && !pending.current) setNotice("无法读取登录状态，请重新打开设置。");
      }
      if (mounted && active) timer = window.setTimeout(poll, 900);
    }
    poll();
    return () => { mounted = false; window.clearTimeout(timer); };
  }, [active]);

  async function act(action) {
    if (pending.current) return;
    pending.current = true;
    generation.current += 1;
    setBusy(true);
    setNotice("");
    try { await action(); }
    catch { setNotice("操作未完成，请重试。"); }
    finally { pending.current = false; setBusy(false); }
  }

  function openPage(url) {
    try {
      if (typeof window.SteamClient?.System?.OpenInSystemBrowser === "function") {
        window.SteamClient.System.OpenInSystemBrowser(url);
      } else if (typeof DFL.Navigation?.NavigateToExternalWeb === "function") {
        DFL.Navigation.NavigateToExternalWeb(url);
      } else if (!window.open(url, "_blank")) {
        setNotice("浏览器未打开。请复制链接到浏览器。");
      }
    } catch { setNotice("浏览器未打开。请复制链接到浏览器。"); }
  }

  const row = (item) => h(DFL.PanelSectionRow, null, item);
  const button = (label, onClick, disabled = false) => row(h(DFL.ButtonItem,
    { layout: "below", onClick, disabled: disabled || busy }, label));
  const input = (label, value, change) => row(h(DFL.TextField || "input", {
    label, placeholder: label, "aria-label": label, type: "password", value,
    autoComplete: "off", spellCheck: false, onChange: (e) => change(e.target.value),
  }));
  const link = login.url;
  const progress = login.message || ({
    starting: "正在生成本次登录的授权链接…",
    waiting: "在浏览器中完成 Google 授权，再回到此处粘贴授权码。",
    working: "正在确认授权码…",
  })[login.phase];
  return h(DFL.PanelSection, { title: "账号与授权" },
    !settings.agy_available
      ? button("安装 Antigravity CLI（官方说明）", () => openPage("https://antigravity.google/docs/getting-started/"))
      : !active && button(login.phase === "done" ? "重新连接 Google 账号" : "连接 Google 账号", () => act(async () => {
          setCode("");
          setLogin(await startGoogleLogin());
        })),
    progress && row(h("div", { role: "status" }, progress)),
    active && link && button("打开 Google 授权页面", () => openPage(link)),
    active && link && button("复制授权链接", () => act(async () => {
      try { await navigator.clipboard.writeText(link); }
      catch { setNotice("请在下方文本框中手动复制链接。"); return; }
      setNotice("已复制，可在常用浏览器中完成授权。");
    })),
    active && link && notice === "请在下方文本框中手动复制链接。" && row(h("input", {
      value: link, readOnly: true, "aria-label": "授权链接", onFocus: (event) => event.target.select(),
    })),
    login.phase === "waiting" && input("粘贴一次性授权码", code, setCode),
    login.phase === "waiting" && button("完成登录", () => act(async () => {
      const reply = await submitGoogleCode(code.trim());
      setCode("");
      setLogin(reply);
    }), !code.trim()),
    active && button("取消登录", () => act(async () => {
      setCode("");
      setLogin(await cancelGoogleLogin());
    })),
    button(editKey ? "收起朗读密钥设置" : settings.tts_engine === "gemini-cloud-tts"
      ? "更换朗读 API Key" : "配置朗读 API Key（可选）", () => { setEditKey(!editKey); setKey(""); }),
    editKey && button("在 Google AI Studio 获取密钥", () => openPage("https://aistudio.google.com/apikey")),
    editKey && input("粘贴 Gemini API Key", key, setKey),
    editKey && button("保存朗读密钥", () => act(async () => {
      const result = await saveTtsKey(key.trim());
      if (!result?.ok) { setNotice("保存失败，请检查密钥格式和插件设置目录。"); return; }
      setKey(""); setEditKey(false); await refresh();
      setNotice("朗读密钥已保存。");
    }), !key.trim()),
    notice && row(h("div", { role: "status" }, notice))
  );
}

function Content() {
  const [state, setState] = SP_REACT.useState(null);
  const [showSettings, setShowSettings] = SP_REACT.useState(false);
  const [errorMsg, setErrorMsg] = SP_REACT.useState("");
  const [busyAction, setBusyAction] = SP_REACT.useState("");
  const [recSeconds, setRecSeconds] = SP_REACT.useState(0);
  // Calibrated exact full-height for 800p QAM (~525px keeps full 32px bottom icons + focus ring cleanly above legend)
  const [panelHeight, setPanelHeight] = SP_REACT.useState(525);

  const mountedRef = SP_REACT.useRef(true);
  const rootAnchorRef = SP_REACT.useRef(null);
  const chatAnchorRef = SP_REACT.useRef(null);

  const applyState = SP_REACT.useCallback((next) => {
    if (!mountedRef.current || !next) return;
    setState(next);
    setTitleGameName(next.game_name || getCurrentRunningGame().gameName || "");
    if (next.is_recording) {
      setRecSeconds(Math.floor(next.recording_elapsed || 0));
    } else {
      setRecSeconds(0);
    }
    if (next.stream_error) {
      setErrorMsg(next.stream_error);
    }
  }, []);

  // Lock outer QAM ScrollPanel completely static while this plugin is open (restore cleanly on unmount!)
  // Prevents Valve's GamepadUI focus engine from scrolling the whole panel up when focusing bottom icons!
  SP_REACT.useEffect(() => {
    let rafId = 0;
    const lockedScrollers = [];

    const findRealQamScrollers = (el) => {
      const minViewportH = Math.floor(window.innerHeight * 0.55);
      const found = [];
      let p = el?.parentElement;
      while (p && p !== document.body && p !== document.documentElement) {
        const cs = window.getComputedStyle(p);
        const scrollable =
          cs.overflowY === "auto" || cs.overflowY === "scroll" || cs.overflowY === "overlay";
        if ((scrollable || p.scrollHeight > p.clientHeight + 2) && p.clientHeight >= minViewportH) {
          found.push(p);
        }
        p = p.parentElement;
      }
      return found;
    };

    const lockScroller = (sc) => {
      if (lockedScrollers.some((item) => item.el === sc)) return;
      const prevOverflowY = sc.style.overflowY;
      const prevOverscroll = sc.style.overscrollBehavior;
      const onScroll = () => {
        if (sc.scrollTop !== 0) {
          sc.scrollTop = 0;
        }
      };
      sc.scrollTop = 0;
      sc.style.overflowY = "hidden";
      sc.style.overscrollBehavior = "none";
      sc.addEventListener("scroll", onScroll, { passive: true });
      lockedScrollers.push({ el: sc, prevOverflowY, prevOverscroll, onScroll });
    };

    const fitExactHeight = () => {
      const rootEl = rootAnchorRef.current?.parentElement;
      if (!rootEl) return;

      try {
        const scrollers = findRealQamScrollers(rootEl);
        for (const sc of scrollers) {
          lockScroller(sc);
        }
        const scroller = scrollers[0] || lockedScrollers[0]?.el || null;
        const rootRect = rootEl.getBoundingClientRect();

        // Reserve space for Steam's bottom controller-legend bar + QAM bottom margin + focus ring
        let bottomLimit = window.innerHeight - 120;
        if (scroller) {
          const cs = window.getComputedStyle(scroller);
          const padBottom = parseFloat(cs.paddingBottom) || 0;
          const sRect = scroller.getBoundingClientRect();
          bottomLimit = Math.min(bottomLimit, sRect.bottom - padBottom - 72);
        }

        let targetH = Math.floor(bottomLimit - rootRect.top - 4);
        targetH = Math.max(380, Math.min(1150, targetH));
        setPanelHeight(targetH);

        rafId = window.requestAnimationFrame(() => {
          for (const item of lockedScrollers) {
            try {
              item.el.scrollTop = 0;
            } catch {
              // ignore
            }
          }
        });
      } catch {
        // keep safe height
      }
    };

    fitExactHeight();
    const t1 = window.setTimeout(fitExactHeight, 160);
    window.addEventListener("resize", fitExactHeight);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.clearTimeout(t1);
      window.removeEventListener("resize", fitExactHeight);
      // Restore outer QAM scroll containers cleanly so other Decky plugins behave normally!
      for (const item of lockedScrollers) {
        try {
          item.el.removeEventListener("scroll", item.onScroll);
          item.el.style.overflowY = item.prevOverflowY;
          item.el.style.overscrollBehavior = item.prevOverscroll;
        } catch {
          // ignore
        }
      }
    };
  }, []);

  SP_REACT.useEffect(() => {
    mountedRef.current = true;
    const listener = (next) => {
      applyState(next);
      setErrorMsg("");
    };
    stateListeners.add(listener);
    return () => {
      mountedRef.current = false;
      stateListeners.delete(listener);
    };
  }, [applyState]);

  // Initial sync + auto-screenshot on QAM open
  SP_REACT.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const game = getCurrentRunningGame();
        setTitleGameName(game.gameName || "");
        const synced = await syncGameContextRpc(game.appId, game.gameName, game.isRunning);
        if (!active) return;
        applyState(synced);

        const wantShot = synced?.settings?.include_screenshot !== false;
        const shotAge = synced?.screenshot_ts ? Date.now() / 1000 - synced.screenshot_ts : 999;
        if (wantShot && !synced?.is_recording && !synced?.is_querying && shotAge > 2.5) {
          const shotRes = await captureScreenshotRpc();
          if (active && shotRes?.ok) {
            const refreshed = await getStateRpc();
            applyState(refreshed);
          }
        }
      } catch (err) {
        if (active) setErrorMsg(`初始化失败: ${err?.message || err}`);
      }
    })();
    return () => {
      active = false;
    };
  }, [applyState]);

  // Recording timer
  SP_REACT.useEffect(() => {
    if (!state?.is_recording) return undefined;
    const timer = window.setInterval(() => {
      setRecSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [state?.is_recording]);

  // Real-time streaming / TTS playback poll ONLY while active
  SP_REACT.useEffect(() => {
    if (!state?.is_querying && !state?.is_speaking && !state?.tts_loading_msg_id) return undefined;
    let cancelled = false;
    const timer = window.setInterval(async () => {
      if (cancelled) return;
      try {
        const next = await getStateRpc();
        if (!cancelled) applyState(next);
      } catch {
        // ignore
      }
    }, 250);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [state?.is_querying, state?.is_speaking, state?.tts_loading_msg_id, applyState]);

  // Auto-scroll chat pane to bottom on new messages or streaming chunks
  const msgCount = state?.messages?.length || 0;
  const streamLen = (state?.stream_text || "").length;
  const streamStatus = state?.stream_status || "";
  SP_REACT.useEffect(() => {
    const scrollEl = chatAnchorRef.current?.parentElement;
    if (scrollEl && !showSettings) {
      try {
        scrollEl.scrollTop = scrollEl.scrollHeight;
      } catch {
        // ignore
      }
    }
  }, [msgCount, streamLen, streamStatus, showSettings]);

  const settings = state?.settings || {
    model: "gemini-4-hydrogen-low",
    supported_models: [
      { id: "gemini-4-hydrogen-low", label: "Gemini 4 Hydrogen (Low · 推荐)" },
      { id: "gemini-4-neon-low", label: "Gemini 4 Neon (Low · 旗舰快速)" },
      { id: "gemini-4-neon-medium", label: "Gemini 4 Neon (Medium · 旗舰均衡)" },
      { id: "gemini-4-carbon-low", label: "Gemini 4 Carbon (Low)" },
      { id: "gemini-4-hydrogen-medium", label: "Gemini 4 Hydrogen (Medium)" },
    ],
    include_screenshot: true,
    spoiler_free: true,
    tts_enabled: false,
    agy_available: true,
  };

  const isRecording = Boolean(state?.is_recording);
  const hasPendingAudio = Boolean(state?.has_pending_audio);
  const isQuerying = Boolean(state?.is_querying);
  const isSpeaking = Boolean(state?.is_speaking);
  const speakingMsgId = state?.speaking_msg_id || "";
  const ttsLoadingMsgId = state?.tts_loading_msg_id || "";
  const cachedTtsSet = new Set(state?.cached_tts_ids || []);
  const messages = state?.messages || [];
  const hasConversation = messages.length > 0 || isQuerying || hasPendingAudio;

  const getChatScroller = () => chatAnchorRef.current?.parentElement || null;

  const handleToggleScreenshot = async () => {
    const nextVal = !settings.include_screenshot;
    setErrorMsg("");
    try {
      const updated = await saveSettingsRpc({ include_screenshot: nextVal });
      setState((prev) => (prev ? Object.assign({}, prev, { settings: updated }) : prev));
      if (nextVal) {
        setBusyAction("shot");
        const shotRes = await captureScreenshotRpc();
        setBusyAction("");
        if (!shotRes?.ok) {
          setErrorMsg(shotRes?.error || "截屏失败");
        } else {
          applyState(await getStateRpc());
        }
      }
    } catch (err) {
      setBusyAction("");
      setErrorMsg(`设置失败: ${err?.message || err}`);
    }
  };

  const handleRefreshScreenshot = async () => {
    setErrorMsg("");
    setBusyAction("shot");
    try {
      const res = await captureScreenshotRpc();
      if (!res?.ok) {
        setErrorMsg(res?.error || "截屏失败");
      } else {
        applyState(await getStateRpc());
      }
    } catch (err) {
      setErrorMsg(`截屏失败: ${err?.message || err}`);
    } finally {
      setBusyAction("");
    }
  };

  const handleStartRecording = async () => {
    setErrorMsg("");
    // Optimistically switch UI into recording immediately for zero perceived latency
    setRecSeconds(0);
    setState((prev) => (prev ? Object.assign({}, prev, { is_recording: true, has_pending_audio: false }) : prev));
    try {
      const res = await startRecordingRpc(Boolean(settings.include_screenshot));
      if (res?.state) applyState(res.state);
      if (!res?.ok) {
        setState((prev) => (prev ? Object.assign({}, prev, { is_recording: false }) : prev));
        setErrorMsg(res?.error || "无法开始录音");
      }
    } catch (err) {
      setState((prev) => (prev ? Object.assign({}, prev, { is_recording: false }) : prev));
      setErrorMsg(`录音启动失败: ${err?.message || err}`);
    }
  };

  const handleStopRecording = async () => {
    setErrorMsg("");
    setBusyAction("rec");
    try {
      const res = await stopRecordingRpc();
      if (res?.state) applyState(res.state);
      if (!res?.ok) setErrorMsg(res?.error || "停止录音失败");
    } catch (err) {
      setErrorMsg(`停止录音失败: ${err?.message || err}`);
    } finally {
      setBusyAction("");
    }
  };

  const handleCancelRecording = async () => {
    setErrorMsg("");
    try {
      const res = await cancelRecordingRpc();
      if (res?.state) applyState(res.state);
    } catch (err) {
      setErrorMsg(`取消失败: ${err?.message || err}`);
    }
  };

  const handleSendQuery = async (textPrompt = "") => {
    setErrorMsg("");
    try {
      const game = getCurrentRunningGame();
      const res = await startQueryRpc(
        game.gameName || state?.game_name || "",
        game.appId || state?.app_id || "",
        Boolean(settings.include_screenshot),
        textPrompt
      );
      if (res?.state) applyState(res.state);
      if (!res?.ok) setErrorMsg(res?.error || "发送失败");
    } catch (err) {
      setErrorMsg(`发送失败: ${err?.message || err}`);
    }
  };

  const handleCancelQuery = async () => {
    try {
      const res = await cancelQueryRpc();
      if (res?.state) applyState(res.state);
    } catch {
      // ignore
    }
  };

  const handleStopSpeaking = async () => {
    try {
      const res = await stopSpeakingRpc();
      if (res?.state) applyState(res.state);
    } catch {
      // ignore
    }
  };

  const handleToggleSpeakMessage = async (msgId) => {
    setErrorMsg("");
    try {
      const res = await toggleSpeakMessageRpc(msgId);
      if (res?.state) applyState(res.state);
      if (!res?.ok) setErrorMsg(res?.error || "朗读失败");
    } catch (err) {
      setErrorMsg(`朗读失败: ${err?.message || err}`);
    }
  };

  const handleNewChat = async () => {
    setErrorMsg("");
    try {
      applyState(await clearConversationRpc());
    } catch (err) {
      setErrorMsg(`清空失败: ${err?.message || err}`);
    }
  };

  const handleSaveSetting = async (patch) => {
    setErrorMsg("");
    try {
      const updated = await saveSettingsRpc(patch);
      setState((prev) => (prev ? Object.assign({}, prev, { settings: updated }) : prev));
      if (patch.tts_enabled === false && isSpeaking) {
        await handleStopSpeaking();
      }
    } catch (err) {
      setErrorMsg(`保存失败: ${err?.message || err}`);
    }
  };

  const dropdownOptions = (settings.supported_models || []).map((m) => ({
    data: m.id,
    label: m.label,
  }));

  return h(
    DFL.Focusable,
    {
      "flow-children": "column",
      style: {
        display: "flex",
        flexDirection: "column",
        height: `${panelHeight}px`,
        padding: "0 10px 6px 10px",
        boxSizing: "border-box",
        overflow: "hidden",
      },
    },

    // Real DOM anchor to locate root DFL.Focusable's actual DOM node
    h("span", { ref: rootAnchorRef, style: { display: "none" } }),

    // --- 1. Full-Height Walkthrough Display Area (~90% of QAM height!) ---
    showSettings
      ? h(
          DFL.Focusable,
          {
            "flow-children": "column",
            style: {
              flex: 1,
              minHeight: 0,
              overflowY: "auto",
            },
          },
          h(AccountSetup, { settings, refresh: async () => applyState(await getStateRpc()) }),
          h(
            DFL.PanelSection,
            { title: "设置" },
            h(
              DFL.PanelSectionRow,
              null,
              h(DFL.DropdownItem, {
                label: "模型",
                rgOptions: dropdownOptions,
                selectedOption: settings.model,
                onChange: (opt) => {
                  if (opt?.data) handleSaveSetting({ model: opt.data });
                },
              })
            ),
            h(
              DFL.PanelSectionRow,
              null,
              h(DFL.ToggleField, {
                label: "自动语音朗读回复",
                checked: Boolean(settings.tts_enabled),
                onChange: (checked) => handleSaveSetting({ tts_enabled: checked }),
              })
            ),
            h(
              DFL.PanelSectionRow,
              null,
              h(DFL.ToggleField, {
                label: "防剧透模式",
                checked: Boolean(settings.spoiler_free),
                onChange: (checked) => handleSaveSetting({ spoiler_free: checked }),
              })
            ),
            h(
              DFL.PanelSectionRow,
              null,
              h(
                DFL.ButtonItem,
                {
                  layout: "below",
                  disabled: isRecording || isQuerying || busyAction === "shot",
                  onClick: handleRefreshScreenshot,
                },
                busyAction === "shot"
                  ? "截屏中…"
                  : state?.has_screenshot
                  ? `重新截屏 (${state.screenshot_size_kb || 0}KB)`
                  : "重新截屏"
              )
            )
          )
        )
      : h(
          DFL.Focusable,
          {
            "flow-children": "column",
            style: {
              flex: 1,
              minHeight: 0,
              overflowY: "auto",
              WebkitOverflowScrolling: "touch",
              touchAction: "pan-y",
              overscrollBehavior: "contain",
              padding: "2px 0 4px 0",
            },
          },
          h("span", { ref: chatAnchorRef, style: { display: "none" } }),
          messages.length === 0 && !isQuerying && !errorMsg
            ? h(
                "div",
                {
                  style: {
                    height: "100%",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    textAlign: "center",
                    fontSize: "11.5px",
                    color: "rgba(220, 222, 223, 0.42)",
                    padding: "0 10px",
                    lineHeight: 1.5,
                  },
                },
                "使用底部麦克风语音提问，或点眼睛图标看图给提示"
              )
            : h(
                Fragment,
                null,
                messages.map((msg) => {
                  if (msg.role === "user") {
                    const prefix = msg.has_audio
                      ? msg.has_screenshot
                        ? "问(语音+图)："
                        : "问(语音)："
                      : msg.has_screenshot
                      ? "问(截屏)："
                      : "问：";
                    return h(
                      "div",
                      {
                        key: msg.id,
                        style: {
                          padding: "3px 6px 4px 6px",
                          fontSize: "11.5px",
                          lineHeight: 1.4,
                          color: "rgba(220, 222, 223, 0.62)",
                          wordBreak: "break-word",
                        },
                      },
                      `${prefix}${msg.text}`
                    );
                  }

                  return h(ReplyChunk, {
                    key: msg.id,
                    text: msg.text,
                    usedSearch: Boolean(msg.used_search),
                    isSpeaking: speakingMsgId === msg.id,
                    isLoadingTts: ttsLoadingMsgId === msg.id,
                    isCached: cachedTtsSet.has(msg.id),
                    onToggleSpeak: () => handleToggleSpeakMessage(msg.id),
                    getScrollContainer: getChatScroller,
                  });
                }),

                isQuerying
                  ? h(
                      "div",
                      {
                        style: {
                          padding: "6px 7px",
                          marginBottom: "6px",
                          background: "rgba(255, 255, 255, 0.04)",
                          borderLeft: "2px solid #1a9fff",
                          borderRadius: "2px",
                          fontSize: "12.5px",
                          lineHeight: 1.46,
                          color: "#dcdedf",
                          wordBreak: "break-word",
                        },
                      },
                      h(
                        "div",
                        {
                          style: {
                            fontSize: "11px",
                            color: "#1a9fff",
                            marginBottom: state?.stream_text ? "4px" : "0",
                          },
                        },
                        state?.stream_status || "正在生成…"
                      ),
                      state?.stream_text ? renderMarkdownLines(state.stream_text) : null
                    )
                  : null,

                errorMsg
                  ? h(
                      "div",
                      {
                        style: {
                          fontSize: "11.5px",
                          color: "#f87171",
                          padding: "4px 6px",
                          lineHeight: 1.4,
                          wordBreak: "break-word",
                        },
                      },
                      errorMsg
                    )
                  : null
              )
        ),

    // --- 2. Fixed Native Bottom Bar (Always visible, 100% gamepad navigable!) ---
    h(
      DFL.Focusable,
      {
        "flow-children": "row",
        style: {
          display: "flex",
          alignItems: "center",
          gap: "5px",
          paddingTop: "6px",
          borderTop: "1px solid rgba(255, 255, 255, 0.08)",
          flexShrink: 0,
        },
      },

      showSettings
        ? h(
            NativeIconButton,
            {
              onClick: () => setShowSettings(false),
              style: { flex: 1 },
            },
            h(BackIcon, { size: 14 }),
            h("span", null, "返回攻略")
          )
        : h(
            Fragment,
            null,
            // Screenshot toggle icon (blue icon = attached)
            h(
              NativeIconButton,
              {
                disabled: isRecording || isQuerying || busyAction === "shot",
                onClick: handleToggleScreenshot,
                style: { width: "32px", padding: "5px" },
              },
              h(CameraIcon, {
                size: 14,
                color: settings.include_screenshot ? "#1a9fff" : undefined,
              })
            ),

            // Primary voice / stop / send control
            isQuerying
              ? h(
                  NativeIconButton,
                  {
                    onClick: handleCancelQuery,
                    style: { flex: 1 },
                  },
                  h(StopIcon, { size: 13, color: "#f87171" }),
                  h("span", null, "停止")
                )
              : isRecording
              ? h(
                  Fragment,
                  null,
                  h(
                    NativeIconButton,
                    {
                      disabled: busyAction === "rec",
                      onClick: handleStopRecording,
                      style: { flex: 1 },
                    },
                    h(StopIcon, { size: 13, color: "#f87171" }),
                    h("span", null, formatDuration(recSeconds))
                  ),
                  h(
                    NativeIconButton,
                    {
                      disabled: busyAction === "rec",
                      onClick: handleCancelRecording,
                      style: { width: "32px", padding: "5px" },
                    },
                    h(CloseIcon, { size: 14 })
                  )
                )
              : hasPendingAudio
              ? h(
                  Fragment,
                  null,
                  h(
                    NativeIconButton,
                    {
                      onClick: () => handleSendQuery(""),
                      style: { flex: 1 },
                    },
                    h(SendIcon, { size: 13, color: "#1a9fff" }),
                    h("span", null, `发送 ${state?.pending_audio_duration || 0}s`)
                  ),
                  h(
                    NativeIconButton,
                    {
                      onClick: handleStartRecording,
                      style: { width: "32px", padding: "5px" },
                    },
                    h(MicIcon, { size: 14 })
                  ),
                  h(
                    NativeIconButton,
                    {
                      onClick: handleCancelRecording,
                      style: { width: "32px", padding: "5px" },
                    },
                    h(CloseIcon, { size: 14 })
                  )
                )
              : h(
                  Fragment,
                  null,
                  h(
                    NativeIconButton,
                    {
                      disabled: busyAction === "rec" || !settings.agy_available,
                      onClick: handleStartRecording,
                      style: { flex: 1 },
                    },
                    h(MicIcon, { size: 14 }),
                    h("span", null, "语音")
                  ),
                  isSpeaking || ttsLoadingMsgId
                    ? h(
                        NativeIconButton,
                        {
                          onClick: handleStopSpeaking,
                          style: { width: "32px", padding: "5px" },
                        },
                        h(VolumeOffIcon, { size: 14, color: "#1a9fff" })
                      )
                    : settings.include_screenshot
                    ? h(
                        NativeIconButton,
                        {
                          disabled: busyAction === "rec" || !settings.agy_available,
                          onClick: () => handleSendQuery(""),
                          style: { width: "32px", padding: "5px" },
                        },
                        h(EyeIcon, { size: 14 })
                      )
                    : null
                ),

            // New chat icon (+)
            !isRecording && !hasPendingAudio
              ? h(
                  NativeIconButton,
                  {
                    disabled: !hasConversation,
                    onClick: handleNewChat,
                    style: { width: "32px", padding: "5px" },
                  },
                  h(PlusIcon, { size: 14 })
                )
              : null,

            // Settings gear icon
            !isRecording && !hasPendingAudio
              ? h(
                  NativeIconButton,
                  {
                    onClick: () => setShowSettings(true),
                    style: { width: "32px", padding: "5px" },
                  },
                  h(GearIcon, { size: 14 })
                )
              : null
          )
    )
  );
}

const index = definePlugin(() => {
  let lifetimeSub = null;
  try {
    if (typeof window.SteamClient?.GameSessions?.RegisterForAppLifetimeNotifications === "function") {
      lifetimeSub = window.SteamClient.GameSessions.RegisterForAppLifetimeNotifications((n) => {
        try {
          if (!n.bRunning) {
            window.setTimeout(() => {
              const current = getCurrentRunningGame();
              if (!current.isRunning || String(current.appId) === String(n.unAppID)) {
                setTitleGameName("");
                void syncGameContextRpc("", "", false)
                  .then((next) => notifyStateChanged(next))
                  .catch(() => {});
              }
            }, 300);
          } else {
            const appId = String(n.unAppID || "");
            const name = getAppNameById(appId);
            setTitleGameName(name);
            void syncGameContextRpc(appId, name, true)
              .then((next) => notifyStateChanged(next))
              .catch(() => {});
          }
        } catch {
          // ignore
        }
      });
    }
  } catch {
    // ignore
  }

  return {
    name: manifest.name,
    titleView: h(PluginTitleView, null),
    content: h(Content, null),
    icon: h(GuideIcon, null),
    onDismount() {
      try {
        lifetimeSub?.unregister?.();
      } catch {
        // ignore
      }
    },
  };
});

export { index as default };
