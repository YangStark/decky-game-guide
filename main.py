import asyncio
import base64
import json
import logging
import os
import pwd
import re
import shutil
import signal
import socket
import ssl
import time
from urllib.parse import urlsplit
import uuid
import wave
from typing import Any, Dict, List, Optional, Tuple

try:
    import aiohttp
except ImportError:  # pragma: no cover
    aiohttp = None  # type: ignore

try:
    import decky  # type: ignore
except ImportError:
    decky = None  # type: ignore


LOGGER = getattr(decky, "logger", None) or logging.getLogger("decky-game-guide")

MAX_RECORD_SECONDS = 60
AGY_QUERY_TIMEOUT = 120
GOOGLE_LOGIN_TIMEOUT = 600
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_TTS_MODELS = [
    "gemini-3.8-flash-lite-tts",
    "gemini-3.8-flash-tts",
    "gemini-2.5-flash-preview-tts",
]

SUPPORTED_MODELS: List[Dict[str, str]] = [
    {"id": "gemini-4-hydrogen-low", "label": "Gemini 4 Hydrogen (Low · 推荐)"},
    {"id": "gemini-4-neon-low", "label": "Gemini 4 Neon (Low · 旗舰快速)"},
    {"id": "gemini-4-neon-medium", "label": "Gemini 4 Neon (Medium · 旗舰均衡)"},
    {"id": "gemini-4-carbon-low", "label": "Gemini 4 Carbon (Low)"},
    {"id": "gemini-4-hydrogen-medium", "label": "Gemini 4 Hydrogen (Medium)"},
]

DEFAULT_SETTINGS: Dict[str, Any] = {
    "model": "gemini-4-hydrogen-low",
    "include_screenshot": True,
    "spoiler_free": True,
    "tts_enabled": False,
}


def _sanitize_settings(raw: Any) -> Dict[str, Any]:
    out = dict(DEFAULT_SETTINGS)
    if not isinstance(raw, dict):
        return out

    model = raw.get("model")
    if isinstance(model, str) and model.strip():
        clean_model = model.strip()
        if re.fullmatch(r"[A-Za-z0-9._-]+", clean_model):
            out["model"] = clean_model

    for bool_key in ("include_screenshot", "spoiler_free", "tts_enabled"):
        if bool_key in raw:
            out[bool_key] = bool(raw[bool_key])

    return out


class SettingsStore:
    def __init__(self, settings_dir: str) -> None:
        self.settings_dir = settings_dir
        self.path = os.path.join(settings_dir, "settings.json")

    def load(self) -> Dict[str, Any]:
        if not os.path.exists(self.path):
            return dict(DEFAULT_SETTINGS)
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return _sanitize_settings(json.load(f))
        except (OSError, json.JSONDecodeError):
            return dict(DEFAULT_SETTINGS)

    def save(self, raw: Any) -> Dict[str, Any]:
        current = self.load()
        merged = dict(current)
        if isinstance(raw, dict):
            merged.update(raw)
        clean = _sanitize_settings(merged)
        os.makedirs(self.settings_dir, exist_ok=True)
        tmp_path = f"{self.path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=2, sort_keys=True)
        os.replace(tmp_path, self.path)
        return clean

    def save_tts_key(self, key: str) -> bool:
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,256}", key):
            return False
        tmp_path = os.path.join(self.settings_dir, f".api_key.{uuid.uuid4().hex}.tmp")
        try:
            os.makedirs(self.settings_dir, exist_ok=True)
            fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as f:
                f.write(key)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, os.path.join(self.settings_dir, "api_key.txt"))
            return True
        except OSError:
            return False
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _google_authorization_url(text: str) -> str:
    """Accept only the browser authorization endpoint, never a redirect or arbitrary URL."""
    for candidate in re.findall(r"https://[^\s<>\"']+", text):
        candidate = candidate.rstrip(".,);]")
        try:
            parts = urlsplit(candidate)
            if (parts.scheme == "https" and parts.hostname == "accounts.google.com"
                    and parts.port in (None, 443) and not parts.username
                    and not parts.password and parts.path.startswith("/o/oauth2/")
                    and parts.query and not parts.fragment):
                return candidate
        except ValueError:
            pass
    return ""


def _get_deck_user_info() -> Tuple[str, int, int, str]:
    target_user = getattr(decky, "DECKY_USER", None) or os.environ.get("DECKY_USER") or "deck"
    try:
        pw = pwd.getpwnam(target_user)
        return pw.pw_name, pw.pw_uid, pw.pw_gid, pw.pw_dir
    except KeyError:
        uid = os.getuid()
        gid = os.getgid()
        return os.environ.get("USER", "deck"), uid, gid, os.path.expanduser("~")


def _find_agy_binary() -> str:
    _, _, _, home_dir = _get_deck_user_info()
    candidates = [
        os.path.join(home_dir, ".local", "bin", "agy"),
        "/home/deck/.local/bin/agy",
        "/usr/local/bin/agy",
        "/usr/bin/agy",
    ]
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    found = shutil.which("agy")
    return found or ""


def _deck_subprocess_kwargs(extra_env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    username, uid, gid, home_dir = _get_deck_user_info()
    runtime_dir = f"/run/user/{uid}"
    env = {
        "PATH": f"{home_dir}/.local/bin:/usr/local/bin:/usr/bin:/bin",
        "HOME": home_dir,
        "USER": username,
        "LOGNAME": username,
        "XDG_RUNTIME_DIR": runtime_dir,
        "PIPEWIRE_RUNTIME_DIR": runtime_dir,
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={runtime_dir}/bus",
        "DISPLAY": ":0",
        "LANG": "en_US.UTF-8",
    }
    if extra_env:
        env.update(extra_env)

    kwargs: Dict[str, Any] = {"env": env}
    if os.geteuid() == 0 and uid != 0:
        kwargs["user"] = uid
        kwargs["group"] = gid
    return kwargs


def _ensure_temp_dir() -> str:
    tmp_dir = "/tmp/decky-game-guide-ephemeral"
    os.makedirs(tmp_dir, exist_ok=True)
    if os.geteuid() == 0:
        _, uid, gid, _ = _get_deck_user_info()
        try:
            os.chown(tmp_dir, uid, gid)
            os.chmod(tmp_dir, 0o700)
        except OSError:
            pass
    return tmp_dir


def _build_ssl_context() -> ssl.SSLContext:
    for ca_path in (
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/ca-certificates/extracted/tls-ca-bundle.pem",
        "/etc/ssl/cert.pem",
    ):
        if os.path.isfile(ca_path):
            return ssl.create_default_context(cafile=ca_path)
    return ssl.create_default_context()


def _resolve_tts_api_key(settings_dir: str) -> str:
    for path in (
        os.path.join(settings_dir, "api_key.txt"),
        "/home/deck/homebrew/settings/decky-game-guide/api_key.txt",
    ):
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    k = f.read().strip()
                if k:
                    return k
            except OSError:
                pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


def _write_audio_to_wav(raw_bytes: bytes, mime_type: str, out_wav: str) -> bool:
    mt = (mime_type or "").lower()
    if "wav" in mt or raw_bytes[:4] == b"RIFF":
        with open(out_wav, "wb") as f:
            f.write(raw_bytes)
        return True
    # Wrap raw L16 PCM (e.g. audio/L16;codec=pcm;rate=24000) into standard WAV
    rate = 24000
    m = re.search(r"rate=(\d+)", mt)
    if m:
        rate = int(m.group(1))
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(raw_bytes)
    return True


def _clean_for_tts(text: str) -> str:
    """Convert markdown walkthrough text into clean spoken prose."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    s = re.sub(r"[*_`#>]+", "", s)
    s = re.sub(r"https?://\S+", "", s)
    s = re.sub(r"\s*\n+\s*", "。", s)
    s = re.sub(r"。{2,}", "。", s)
    return s.strip()[:1200]


def _clean_guide_text(raw: str) -> str:
    """Remove accidental markdown file:// links to temporary wav/jpg files."""
    cleaned = re.sub(r"\[[^\]]+\]\(file:///tmp/decky-game-guide-ephemeral/[^)]+\)", "", raw)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_heard_question(reply_text: str) -> Tuple[str, str]:
    """Extract optional first line '提问：...' from assistant reply."""
    lines = reply_text.strip().splitlines()
    if not lines:
        return "", ""
    first = lines[0].strip()
    match = re.match(r"^(?:>\s*)?(?:🎤\s*)?(?:提问|问题|听到的提问)\s*[:：]\s*(.+)$", first)
    if match:
        heard = match.group(1).strip()
        body = "\n".join(lines[1:]).lstrip("\n").strip()
        return heard, body or reply_text.strip()
    return "", reply_text.strip()


def _build_agy_prompt(
    game_name: str,
    spoiler_free: bool,
    audio_path: Optional[str],
    screenshot_path: Optional[str],
    text_prompt: str,
    is_followup: bool,
) -> str:
    lines: List[str] = []
    if not is_followup:
        game_ctx = f"玩家当前正在玩的游戏是《{game_name}》。" if game_name else "玩家正在 Steam Deck 上游玩游戏。"
        spoiler_rule = (
            "严格防剧透：只给推进当前一步所需的具体操作，不要剧透后续剧情或结局。"
            if spoiler_free
            else "直接给出完整清晰的过关步骤。"
        )
        lines.append(
            f"你是 Steam Deck 侧边栏里的即时游戏攻略助手。{game_ctx}"
            f"请用简洁清晰的简体中文回答，专为掌机窄屏/电视手柄阅读优化，直接给可执行的编号步骤（1. 2. 3.），不要寒暄，不要输出临时文件路径链接。{spoiler_rule}"
        )
    else:
        if game_name:
            lines.append(f"（继续当前游戏《{game_name}》的攻略对话，保持简洁中文步骤，不要输出临时文件路径链接。）")

    read_targets: List[str] = []
    if audio_path:
        read_targets.append(f"语音录音文件 `{audio_path}`（里面是玩家的口头提问）")
    if screenshot_path:
        read_targets.append(f"当前游戏截屏 `{screenshot_path}`（里面是玩家当前的游戏画面）")

    if read_targets:
        lines.append("请先调用 read_file 读取：" + "、".join(read_targets) + "。")

    if audio_path:
        lines.append(
            "听完录音后，请在最终回复的第一行按固定格式写出：`提问：<一句话简洁还原玩家的问题>`，空一行后再写攻略正文。"
        )
    elif text_prompt:
        lines.append(f"玩家提问：{text_prompt}")
    else:
        lines.append("请结合当前游戏画面截屏，判断所处进度并直接告诉我下一步应该做什么。")

    lines.append(
        "若涉及具体任务流程、解谜答案、隐藏道具位置、Boss 弱点或近期更新内容，请主动调用 search_web 联网核实后再作答，切勿编造。"
    )
    return "\n".join(lines)


class Plugin:
    store: SettingsStore
    _tmp_dir: str

    # Pure in-memory session state (never saved to disk)
    _session_app_id: str
    _session_game_name: str
    _agy_conversation_id: str
    _ui_messages: List[Dict[str, Any]]

    # Recording state
    _rec_proc: Optional[asyncio.subprocess.Process]
    _rec_path: Optional[str]
    _rec_started_at: float
    _rec_watchdog: Optional[asyncio.Task]
    _pending_audio_path: Optional[str]
    _pending_audio_duration: float
    _pending_audio_size_kb: float

    # Screenshot state
    _screenshot_path: Optional[str]
    _screenshot_ts: float
    _screenshot_size_kb: float
    _screenshot_source: str

    # Streaming query state
    _is_querying: bool
    _query_proc: Optional[asyncio.subprocess.Process]
    _query_task: Optional[asyncio.Task]
    _stream_status: str
    _stream_text: str
    _stream_error: str
    _stream_used_search: bool

    # TTS playback & in-memory audio cache state
    _is_speaking: bool
    _speaking_msg_id: str
    _tts_loading_msg_id: str
    _tts_cache: Dict[str, bytes]
    _tts_proc: Optional[asyncio.subprocess.Process]
    _tts_task: Optional[asyncio.Task]
    _tts_wav_path: Optional[str]

    # OAuth code and CLI output stay in one short-lived process, never on disk.
    _login_proc: Optional[asyncio.subprocess.Process]
    _login_task: Optional[asyncio.Task]
    _login_lock: asyncio.Lock
    _login_phase: str
    _login_url: str
    _login_message: str

    def _init_runtime_state(self) -> None:
        settings_dir = getattr(decky, "DECKY_PLUGIN_SETTINGS_DIR", "/tmp/decky-game-guide-settings")
        self.store = SettingsStore(settings_dir)
        self._tmp_dir = _ensure_temp_dir()

        self._session_app_id = ""
        self._session_game_name = ""
        self._agy_conversation_id = ""
        self._ui_messages = []

        self._rec_proc = None
        self._rec_path = None
        self._rec_started_at = 0.0
        self._rec_watchdog = None
        self._pending_audio_path = None
        self._pending_audio_duration = 0.0
        self._pending_audio_size_kb = 0.0

        self._screenshot_path = None
        self._screenshot_ts = 0.0
        self._screenshot_size_kb = 0.0
        self._screenshot_source = ""

        self._is_querying = False
        self._query_proc = None
        self._query_task = None
        self._stream_status = ""
        self._stream_text = ""
        self._stream_error = ""
        self._stream_used_search = False

        self._is_speaking = False
        self._speaking_msg_id = ""
        self._tts_loading_msg_id = ""
        self._tts_cache = {}
        self._tts_proc = None
        self._tts_task = None
        self._tts_wav_path = None

        self._login_proc = None
        self._login_task = None
        self._login_lock = asyncio.Lock()
        self._login_phase = "idle"
        self._login_url = ""
        self._login_message = ""

    async def _main(self) -> None:
        self._init_runtime_state()
        LOGGER.info("Deck Guide AI v2 (Antigravity CLI) initialized; agy=%s", _find_agy_binary() or "MISSING")

    async def _unload(self) -> None:
        await self.cancel_google_login()
        await self._abort_tts()
        await self._abort_query_process()
        await self._abort_recording_process()
        self._clear_all_memory()
        try:
            if hasattr(self, "_tmp_dir") and os.path.isdir(self._tmp_dir):
                shutil.rmtree(self._tmp_dir, ignore_errors=True)
        except OSError:
            pass
        LOGGER.info("Deck Guide AI v2 unloaded")

    def _login_snapshot(self) -> Dict[str, str]:
        result = {"phase": self._login_phase}
        if self._login_phase == "waiting" and self._login_url:
            result["url"] = self._login_url
        if self._login_message:
            result["message"] = self._login_message
        return result

    async def _terminate_login_proc(self, proc: asyncio.subprocess.Process) -> None:
        if proc.returncode is not None:
            return
        try:
            proc.terminate()
        except ProcessLookupError:
            pass
        try:
            await asyncio.wait_for(proc.wait(), timeout=2)
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()

    async def _stop_login_process(self) -> None:
        proc = self._login_proc
        self._login_proc = None
        task = self._login_task
        self._login_task = None
        if task is not None and task is not asyncio.current_task() and not task.done():
            task.cancel()
        if proc is not None:
            await self._terminate_login_proc(proc)
        if task is not None and task is not asyncio.current_task():
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def _watch_google_login(self, proc: asyncio.subprocess.Process) -> None:
        deadline = asyncio.get_running_loop().time() + GOOGLE_LOGIN_TIMEOUT
        try:
            assert proc.stdout is not None
            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    raise asyncio.TimeoutError
                line = await asyncio.wait_for(proc.stdout.readline(), timeout=remaining)
                if not line:
                    break
                if self._login_phase == "starting":
                    url = _google_authorization_url(line.decode("utf-8", errors="replace"))
                    if url:
                        self._login_url = url
                        self._login_phase = "waiting"
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise asyncio.TimeoutError
            await asyncio.wait_for(proc.wait(), timeout=remaining)
            self._login_url = ""
            if proc.returncode == 0:
                self._login_phase = "done"
                self._login_message = "Google 登录已完成"
            else:
                self._login_phase = "error"
                self._login_message = "Google 登录失败，请重试"
        except asyncio.TimeoutError:
            self._login_phase = "error"
            self._login_url = ""
            self._login_message = "登录已过期，请重试"
        except asyncio.CancelledError:
            raise
        except Exception:
            self._login_phase = "error"
            self._login_url = ""
            self._login_message = "Google 登录失败，请重试"
            LOGGER.exception("agy login process failed")
        finally:
            if self._login_proc is proc:
                self._login_proc = None
                await self._terminate_login_proc(proc)

    async def start_google_login(self) -> Dict[str, str]:
        async with self._login_lock:
            if self._login_phase in ("starting", "waiting", "working"):
                return self._login_snapshot()
            await self._stop_login_process()
            self._login_url = ""
            self._login_message = ""
            agy_bin = _find_agy_binary()
            if not agy_bin:
                self._login_phase = "error"
                self._login_message = "未找到 Antigravity CLI"
                return self._login_snapshot()
            try:
                proc = await asyncio.create_subprocess_exec(
                    agy_bin, "acp", "--login",
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                    limit=64 * 1024,
                    **_deck_subprocess_kwargs(),
                )
            except (OSError, ValueError):
                self._login_phase = "error"
                self._login_message = "无法启动 Google 登录"
                return self._login_snapshot()
            self._login_proc = proc
            self._login_phase = "starting"
            self._login_task = asyncio.create_task(self._watch_google_login(proc))
            return self._login_snapshot()

    async def google_login_status(self) -> Dict[str, str]:
        return self._login_snapshot()

    async def submit_google_code(self, code: str) -> Dict[str, str]:
        async with self._login_lock:
            if self._login_phase != "waiting" or self._login_proc is None:
                return self._login_snapshot()
            if not isinstance(code, str) or not re.fullmatch(r"[!-~]{1,2048}", code):
                result = self._login_snapshot()
                result["message"] = "授权码格式无效"
                return result
            proc = self._login_proc
            if proc.stdin is None:
                self._login_phase = "error"
                self._login_url = ""
                self._login_message = "登录进程不可用，请重试"
                await self._stop_login_process()
                return self._login_snapshot()
            self._login_phase = "working"
            self._login_url = ""
            try:
                proc.stdin.write((code + "\n").encode("ascii"))
                await asyncio.wait_for(proc.stdin.drain(), timeout=3)
                proc.stdin.close()
            except (OSError, BrokenPipeError, asyncio.TimeoutError):
                self._login_phase = "error"
                self._login_message = "授权码提交失败，请重试"
                await self._stop_login_process()
            return self._login_snapshot()

    async def cancel_google_login(self) -> Dict[str, str]:
        async with self._login_lock:
            await self._stop_login_process()
            self._login_phase = "idle"
            self._login_url = ""
            self._login_message = ""
            return self._login_snapshot()

    async def save_tts_key(self, key: str) -> Dict[str, bool]:
        return {"ok": self.store.save_tts_key(key)}

    def _safe_remove(self, path: Optional[str]) -> None:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass

    def _clear_all_memory(self) -> None:
        self._agy_conversation_id = ""
        self._ui_messages = []
        self._safe_remove(self._pending_audio_path)
        self._pending_audio_path = None
        self._pending_audio_duration = 0.0
        self._pending_audio_size_kb = 0.0
        self._safe_remove(self._screenshot_path)
        self._screenshot_path = None
        self._screenshot_ts = 0.0
        self._screenshot_size_kb = 0.0
        self._screenshot_source = ""
        self._stream_status = ""
        self._stream_text = ""
        self._stream_error = ""
        self._stream_used_search = False
        self._tts_cache.clear()
        self._speaking_msg_id = ""
        self._tts_loading_msg_id = ""

    async def _abort_recording_process(self) -> None:
        if self._rec_watchdog is not None:
            self._rec_watchdog.cancel()
            self._rec_watchdog = None

        proc = self._rec_proc
        self._rec_proc = None
        if proc is not None and proc.returncode is None:
            try:
                proc.send_signal(signal.SIGINT)
                await asyncio.wait_for(proc.wait(), timeout=2.0)
            except Exception:
                try:
                    proc.kill()
                    await proc.wait()
                except Exception:
                    pass

        self._safe_remove(self._rec_path)
        self._rec_path = None
        self._rec_started_at = 0.0

    async def _abort_query_process(self) -> None:
        proc = self._query_proc
        self._query_proc = None
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), timeout=2.0)
            except Exception:
                try:
                    proc.kill()
                    await proc.wait()
                except Exception:
                    pass

        task = self._query_task
        self._query_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

        self._is_querying = False
        self._stream_status = ""
        self._stream_text = ""

    async def _abort_tts(self) -> None:
        proc = self._tts_proc
        self._tts_proc = None
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), timeout=1.5)
            except Exception:
                try:
                    proc.kill()
                    await proc.wait()
                except Exception:
                    pass

        task = self._tts_task
        self._tts_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

        self._safe_remove(self._tts_wav_path)
        self._tts_wav_path = None
        self._is_speaking = False
        self._speaking_msg_id = ""
        self._tts_loading_msg_id = ""

    async def _synthesize_gemini_tts_bytes(self, api_key: str, spoken: str) -> Optional[bytes]:
        # Pass ONLY the pure walkthrough text so Gemini TTS reads nothing but the guide itself!
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": spoken}],
                }
            ],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": "Kore"}
                    }
                },
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }
        ssl_ctx = _build_ssl_context()

        for model in GEMINI_TTS_MODELS:
            url = f"{GEMINI_API_BASE}/{model}:generateContent"
            try:
                if aiohttp is not None:
                    timeout = aiohttp.ClientTimeout(total=20)
                    connector = aiohttp.TCPConnector(ssl=ssl_ctx, family=socket.AF_INET)
                    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                        async with session.post(url, headers=headers, json=payload) as resp:
                            if resp.status != 200:
                                LOGGER.info("Gemini TTS %s returned HTTP %s", model, resp.status)
                                continue
                            data = await resp.json()
                else:
                    import urllib.request

                    def _sync_req() -> Tuple[int, Dict[str, Any]]:
                        req = urllib.request.Request(
                            url,
                            data=json.dumps(payload).encode("utf-8"),
                            headers=headers,
                            method="POST",
                        )
                        with urllib.request.urlopen(req, timeout=20, context=ssl_ctx) as r:
                            return r.status, json.loads(r.read().decode("utf-8", errors="replace"))

                    st, data = await asyncio.to_thread(_sync_req)
                    if st != 200:
                        continue

                candidates = data.get("candidates") or []
                if not candidates:
                    continue
                parts = (candidates[0].get("content") or {}).get("parts") or []
                inline = next(
                    (p["inlineData"] for p in parts if isinstance(p, dict) and "inlineData" in p),
                    None,
                )
                if not inline or not inline.get("data"):
                    continue
                raw_bytes = base64.b64decode(inline["data"])
                tmp_wav = os.path.join(self._tmp_dir, f"synth_{uuid.uuid4().hex}.wav")
                try:
                    _write_audio_to_wav(raw_bytes, str(inline.get("mimeType") or ""), tmp_wav)
                    with open(tmp_wav, "rb") as f:
                        return f.read()
                finally:
                    self._safe_remove(tmp_wav)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                LOGGER.info("Gemini TTS %s failed: %s", model, exc)
                continue
        return None

    async def _run_tts(self, msg_id: str, text: str) -> None:
        spoken = _clean_for_tts(text)
        if not spoken:
            self._is_speaking = False
            self._speaking_msg_id = ""
            self._tts_loading_msg_id = ""
            return

        sub_kwargs = _deck_subprocess_kwargs()
        wav_path = os.path.join(self._tmp_dir, f"tts_{uuid.uuid4().hex}.wav")
        self._tts_wav_path = wav_path

        try:
            wav_bytes = self._tts_cache.get(msg_id)
            if wav_bytes is None:
                api_key = _resolve_tts_api_key(self.store.settings_dir)
                if not api_key:
                    LOGGER.info("Gemini TTS skipped: no api_key.txt found")
                    return
                self._tts_loading_msg_id = msg_id
                wav_bytes = await self._synthesize_gemini_tts_bytes(api_key, spoken)
                self._tts_loading_msg_id = ""
                if not wav_bytes:
                    return
                self._tts_cache[msg_id] = wav_bytes

            with open(wav_path, "wb") as f:
                f.write(wav_bytes)
            if os.geteuid() == 0:
                _, uid, gid, _ = _get_deck_user_info()
                try:
                    os.chown(wav_path, uid, gid)
                except OSError:
                    pass

            player = shutil.which("pw-play") or shutil.which("paplay")
            if not player:
                return
            self._speaking_msg_id = msg_id
            play = await asyncio.create_subprocess_exec(
                player,
                wav_path,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
                **sub_kwargs,
            )
            self._tts_proc = play
            await play.wait()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOGGER.info("Cloud TTS playback skipped: %s", exc)
        finally:
            self._tts_proc = None
            self._safe_remove(wav_path)
            if self._tts_wav_path == wav_path:
                self._tts_wav_path = None
            self._is_speaking = False
            self._speaking_msg_id = ""
            self._tts_loading_msg_id = ""

    def _start_tts_background(self, msg_id: str, text: str) -> None:
        if self._tts_task is not None and not self._tts_task.done():
            self._tts_task.cancel()
        self._is_speaking = True
        self._speaking_msg_id = msg_id if msg_id in self._tts_cache else ""
        self._tts_loading_msg_id = "" if msg_id in self._tts_cache else msg_id
        self._tts_task = asyncio.create_task(self._run_tts(msg_id, text))

    async def _record_watchdog(self, expected_proc: asyncio.subprocess.Process) -> None:
        try:
            await asyncio.sleep(MAX_RECORD_SECONDS)
            if self._rec_proc is expected_proc and expected_proc.returncode is None:
                LOGGER.info("Recording hit max duration (%ss), auto-stopping", MAX_RECORD_SECONDS)
                await self.stop_recording()
        except asyncio.CancelledError:
            return

    def _build_public_settings(self) -> Dict[str, Any]:
        cfg = self.store.load()
        agy_bin = _find_agy_binary()
        has_tts_key = bool(_resolve_tts_api_key(self.store.settings_dir))
        return {
            "model": cfg["model"],
            "supported_models": list(SUPPORTED_MODELS),
            "include_screenshot": cfg["include_screenshot"],
            "spoiler_free": cfg["spoiler_free"],
            "tts_enabled": cfg["tts_enabled"],
            "tts_engine": "gemini-cloud-tts" if has_tts_key else "none",
            "agy_available": bool(agy_bin),
            "agy_path": agy_bin,
        }

    def _build_state_snapshot(self) -> Dict[str, Any]:
        is_recording = self._rec_proc is not None and self._rec_proc.returncode is None
        rec_elapsed = round(max(0.0, time.time() - self._rec_started_at), 1) if is_recording else 0.0
        has_shot = bool(self._screenshot_path and os.path.exists(self._screenshot_path))
        has_audio = bool(self._pending_audio_path and os.path.exists(self._pending_audio_path))
        return {
            "game_name": self._session_game_name,
            "app_id": self._session_app_id,
            "messages": list(self._ui_messages),
            "is_recording": is_recording,
            "recording_elapsed": rec_elapsed,
            "has_pending_audio": has_audio,
            "pending_audio_duration": self._pending_audio_duration if has_audio else 0.0,
            "pending_audio_size_kb": self._pending_audio_size_kb if has_audio else 0.0,
            "has_screenshot": has_shot,
            "screenshot_ts": self._screenshot_ts if has_shot else 0.0,
            "screenshot_size_kb": self._screenshot_size_kb if has_shot else 0.0,
            "screenshot_source": self._screenshot_source if has_shot else "",
            "is_querying": self._is_querying,
            "is_speaking": self._is_speaking,
            "speaking_msg_id": self._speaking_msg_id,
            "tts_loading_msg_id": self._tts_loading_msg_id,
            "cached_tts_ids": list(self._tts_cache.keys()),
            "stream_status": self._stream_status,
            "stream_text": self._stream_text,
            "stream_error": self._stream_error,
            "stream_used_search": self._stream_used_search,
            "settings": self._build_public_settings(),
        }

    # --- Public Decky RPCs ---

    async def get_state(self) -> Dict[str, Any]:
        return self._build_state_snapshot()

    async def save_settings(self, settings: Dict[str, Any]) -> Dict[str, Any]:
        self.store.save(settings)
        return self._build_public_settings()

    async def sync_game_context(
        self,
        app_id: str = "",
        game_name: str = "",
        is_running: bool = False,
    ) -> Dict[str, Any]:
        norm_app_id = str(app_id or "").strip()
        norm_name = str(game_name or "").strip()
        cleared = False

        if not is_running:
            if self._session_app_id or self._ui_messages or self._agy_conversation_id or self._is_querying:
                await self._abort_tts()
                await self._abort_query_process()
                await self._abort_recording_process()
                self._clear_all_memory()
                self._session_app_id = ""
                self._session_game_name = ""
                cleared = True
                LOGGER.info("Game exited; cleared in-memory guide session")
        else:
            if self._session_app_id and norm_app_id and self._session_app_id != norm_app_id:
                await self._abort_tts()
                await self._abort_query_process()
                await self._abort_recording_process()
                self._clear_all_memory()
                cleared = True
                LOGGER.info("Switched game (%s -> %s); cleared in-memory guide session", self._session_app_id, norm_app_id)
            if norm_app_id:
                self._session_app_id = norm_app_id
            if norm_name:
                self._session_game_name = norm_name

        state = self._build_state_snapshot()
        state["cleared"] = cleared
        return state

    async def clear_conversation(self) -> Dict[str, Any]:
        await self._abort_tts()
        await self._abort_query_process()
        await self._abort_recording_process()
        self._agy_conversation_id = ""
        self._ui_messages = []
        self._safe_remove(self._pending_audio_path)
        self._pending_audio_path = None
        self._pending_audio_duration = 0.0
        self._pending_audio_size_kb = 0.0
        self._stream_status = ""
        self._stream_text = ""
        self._stream_error = ""
        self._stream_used_search = False
        self._tts_cache.clear()
        return self._build_state_snapshot()

    async def capture_screenshot(self) -> Dict[str, Any]:
        png_path = os.path.join(self._tmp_dir, f"shot_{uuid.uuid4().hex}.png")
        jpg_path = os.path.join(self._tmp_dir, f"shot_{uuid.uuid4().hex}.jpg")
        sub_kwargs = _deck_subprocess_kwargs()

        # 1. Primary (Gaming Mode): Gamescope native BASE_PLANE_ONLY (type=1)
        # Captures ONLY the underlying game layer — zero left Steam menu & zero right '...' QAM sidebar!
        if shutil.which("gamescopectl") and os.path.exists("/run/user/1000/gamescope-0"):
            gctl_kwargs = dict(sub_kwargs)
            gctl_env = dict(sub_kwargs["env"])
            gctl_env["WAYLAND_DISPLAY"] = "gamescope-0"
            gctl_kwargs["env"] = gctl_env
            try:
                proc = await asyncio.create_subprocess_exec(
                    "gamescopectl",
                    "screenshot",
                    png_path,
                    "1",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                    **gctl_kwargs,
                )
                await asyncio.wait_for(proc.communicate(), timeout=3.0)
                if proc.returncode == 0:
                    # gamescopectl writes asynchronously on the next compositor frame; wait until PNG IEND is flushed
                    png_iend = b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
                    deadline = time.time() + 1.8
                    while time.time() < deadline:
                        if os.path.exists(png_path) and os.path.getsize(png_path) > 2048:
                            try:
                                with open(png_path, "rb") as f:
                                    f.seek(-12, os.SEEK_END)
                                    tail = f.read(12)
                                if tail == png_iend:
                                    old_shot = self._screenshot_path
                                    self._screenshot_path = png_path
                                    self._screenshot_ts = time.time()
                                    self._screenshot_size_kb = round(os.path.getsize(png_path) / 1024.0, 1)
                                    self._screenshot_source = "gamescope-base"
                                    if old_shot and old_shot != png_path:
                                        self._safe_remove(old_shot)
                                    return {
                                        "ok": True,
                                        "source": "gamescope-base",
                                        "size_kb": self._screenshot_size_kb,
                                        "ts": self._screenshot_ts,
                                    }
                            except OSError:
                                pass
                        await asyncio.sleep(0.04)
            except Exception as exc:
                LOGGER.info("gamescopectl base_plane_only screenshot skipped: %s", exc)
            self._safe_remove(png_path)

        # 2. Fallbacks (Desktop Mode or if gamescopectl unavailable)
        strategies: List[Tuple[str, List[str], Optional[Dict[str, str]]]] = [
            (
                "gamescope-pw",
                [
                    "gst-launch-1.0",
                    "-q",
                    "pipewiresrc",
                    "path=gamescope",
                    "num-buffers=1",
                    "!",
                    "videoconvert",
                    "!",
                    "jpegenc",
                    "quality=78",
                    "!",
                    "filesink",
                    f"location={jpg_path}",
                ],
                None,
            ),
            (
                "spectacle",
                ["spectacle", "-b", "-n", "-f", "-o", jpg_path],
                {"WAYLAND_DISPLAY": "wayland-0"},
            ),
            (
                "x11-:0",
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "x11grab",
                    "-i",
                    ":0",
                    "-frames:v",
                    "1",
                    "-q:v",
                    "5",
                    "-y",
                    jpg_path,
                ],
                {"DISPLAY": ":0"},
            ),
        ]

        last_err = ""
        for source_name, cmd, env_override in strategies:
            if not shutil.which(cmd[0]):
                continue
            self._safe_remove(jpg_path)

            call_kwargs = dict(sub_kwargs)
            if env_override:
                merged_env = dict(sub_kwargs["env"])
                merged_env.update(env_override)
                call_kwargs["env"] = merged_env

            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                    **call_kwargs,
                )
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=4.5)
                if proc.returncode == 0 and os.path.exists(jpg_path) and os.path.getsize(jpg_path) > 1024:
                    old_shot = self._screenshot_path
                    self._screenshot_path = jpg_path
                    self._screenshot_ts = time.time()
                    self._screenshot_size_kb = round(os.path.getsize(jpg_path) / 1024.0, 1)
                    self._screenshot_source = source_name
                    if old_shot and old_shot != jpg_path:
                        self._safe_remove(old_shot)
                    return {
                        "ok": True,
                        "source": source_name,
                        "size_kb": self._screenshot_size_kb,
                        "ts": self._screenshot_ts,
                    }
                last_err = (stderr or b"").decode("utf-8", errors="replace").strip()
            except asyncio.TimeoutError:
                last_err = f"{source_name} 截屏超时"
                try:
                    proc.kill()
                    await proc.wait()
                except Exception:
                    pass
            except Exception as exc:
                last_err = f"{source_name}: {exc}"

        self._safe_remove(jpg_path)
        return {"ok": False, "error": last_err or "无法截取当前画面"}

    async def start_recording(self, auto_screenshot: bool = True) -> Dict[str, Any]:
        if not shutil.which("pw-record"):
            return {"ok": False, "error": "系统未找到 pw-record 录音工具"}

        await self._abort_tts()
        await self._abort_recording_process()
        self._safe_remove(self._pending_audio_path)
        self._pending_audio_path = None
        self._pending_audio_duration = 0.0
        self._pending_audio_size_kb = 0.0
        self._stream_error = ""

        # Start pw-record IMMEDIATELY (~15ms) so there is zero delay when user starts speaking!
        wav_path = os.path.join(self._tmp_dir, f"mic_{uuid.uuid4().hex}.wav")
        sub_kwargs = _deck_subprocess_kwargs()
        try:
            proc = await asyncio.create_subprocess_exec(
                "pw-record",
                "--format=s16",
                "--rate=16000",
                "--channels=1",
                wav_path,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
                **sub_kwargs,
            )
        except Exception as exc:
            return {"ok": False, "error": f"启动麦克风失败: {exc}"}

        self._rec_proc = proc
        self._rec_path = wav_path
        self._rec_started_at = time.time()
        self._rec_watchdog = asyncio.create_task(self._record_watchdog(proc))

        # Refresh screenshot asynchronously in background while user is speaking (never blocks mic!)
        if auto_screenshot:
            asyncio.create_task(self.capture_screenshot())

        return {
            "ok": True,
            "started_at": self._rec_started_at,
            "state": self._build_state_snapshot(),
        }

    async def stop_recording(self) -> Dict[str, Any]:
        if self._rec_watchdog is not None:
            self._rec_watchdog.cancel()
            self._rec_watchdog = None

        proc = self._rec_proc
        wav_path = self._rec_path
        self._rec_proc = None
        self._rec_path = None
        started_at = self._rec_started_at
        self._rec_started_at = 0.0

        if proc is None or not wav_path:
            return {"ok": False, "error": "当前未在录音", "state": self._build_state_snapshot()}

        if proc.returncode is None:
            proc.send_signal(signal.SIGINT)
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=3.0)
            except asyncio.TimeoutError:
                proc.kill()
                _, stderr = await proc.communicate()
        else:
            _, stderr = await proc.communicate()

        if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 1000:
            self._safe_remove(wav_path)
            err_txt = (stderr or b"").decode("utf-8", errors="replace").strip()
            return {
                "ok": False,
                "error": err_txt or "录音时间太短或未采集到声音，请重试",
                "state": self._build_state_snapshot(),
            }

        duration_sec = round(max(0.0, time.time() - started_at), 1)
        try:
            with wave.open(wav_path, "rb") as w:
                rate = w.getframerate() or 16000
                duration_sec = round(w.getnframes() / float(rate), 1)
        except Exception:
            pass

        if duration_sec < 0.25:
            self._safe_remove(wav_path)
            return {
                "ok": False,
                "error": "录音太短（不足 0.3 秒），请说完后再停止",
                "state": self._build_state_snapshot(),
            }

        old_audio = self._pending_audio_path
        self._pending_audio_path = wav_path
        self._pending_audio_duration = duration_sec
        self._pending_audio_size_kb = round(os.path.getsize(wav_path) / 1024.0, 1)
        if old_audio and old_audio != wav_path:
            self._safe_remove(old_audio)

        return {
            "ok": True,
            "duration_sec": duration_sec,
            "size_kb": self._pending_audio_size_kb,
            "state": self._build_state_snapshot(),
        }

    async def cancel_recording(self) -> Dict[str, Any]:
        await self._abort_recording_process()
        self._safe_remove(self._pending_audio_path)
        self._pending_audio_path = None
        self._pending_audio_duration = 0.0
        self._pending_audio_size_kb = 0.0
        return {"ok": True, "state": self._build_state_snapshot()}

    async def cancel_query(self) -> Dict[str, Any]:
        await self._abort_query_process()
        return {"ok": True, "state": self._build_state_snapshot()}

    async def stop_speaking(self) -> Dict[str, Any]:
        await self._abort_tts()
        return {"ok": True, "state": self._build_state_snapshot()}

    async def toggle_speak_message(self, msg_id: str = "") -> Dict[str, Any]:
        target_id = str(msg_id or "").strip()
        if target_id and (self._speaking_msg_id == target_id or self._tts_loading_msg_id == target_id):
            await self._abort_tts()
            return {"ok": True, "action": "stopped", "state": self._build_state_snapshot()}

        await self._abort_tts()
        for msg in reversed(self._ui_messages):
            if msg.get("role") == "model" and msg.get("text"):
                if not target_id or msg.get("id") == target_id:
                    self._start_tts_background(str(msg["id"]), str(msg["text"]))
                    return {"ok": True, "action": "started", "state": self._build_state_snapshot()}
        return {"ok": False, "error": "未找到对应的攻略回复", "state": self._build_state_snapshot()}

    async def speak_last(self) -> Dict[str, Any]:
        return await self.toggle_speak_message("")

    async def start_query(
        self,
        game_name: str = "",
        app_id: str = "",
        include_screenshot: bool = True,
        text_prompt: str = "",
    ) -> Dict[str, Any]:
        if self._is_querying:
            return {"ok": False, "error": "上一条攻略正在生成中", "state": self._build_state_snapshot()}

        await self._abort_tts()

        agy_bin = _find_agy_binary()
        if not agy_bin:
            return {
                "ok": False,
                "error": "未找到 Antigravity CLI (~/.local/bin/agy)",
                "state": self._build_state_snapshot(),
            }

        if app_id:
            self._session_app_id = str(app_id)
        if game_name:
            self._session_game_name = str(game_name)

        audio_path = self._pending_audio_path if (self._pending_audio_path and os.path.exists(self._pending_audio_path)) else None
        clean_text = (text_prompt or "").strip()

        if include_screenshot and not (self._screenshot_path and os.path.exists(self._screenshot_path)):
            await self.capture_screenshot()
        shot_path = self._screenshot_path if (include_screenshot and self._screenshot_path and os.path.exists(self._screenshot_path)) else None

        if not audio_path and not clean_text and not shot_path:
            return {
                "ok": False,
                "error": "请先录音或开启截屏后再发送",
                "state": self._build_state_snapshot(),
            }

        cfg = self.store.load()
        prompt = _build_agy_prompt(
            game_name=self._session_game_name,
            spoiler_free=bool(cfg.get("spoiler_free", True)),
            audio_path=audio_path,
            screenshot_path=shot_path,
            text_prompt=clean_text,
            is_followup=bool(self._agy_conversation_id),
        )

        cmd: List[str] = [
            agy_bin,
            "--model",
            cfg["model"],
            "--output-format",
            "stream-json",
        ]
        if self._agy_conversation_id:
            cmd.extend(["--resume", self._agy_conversation_id])
        cmd.extend(["-p", prompt])

        self._is_querying = True
        self._stream_status = "正在启动攻略助手…"
        self._stream_text = ""
        self._stream_error = ""
        self._stream_used_search = False

        audio_dur = self._pending_audio_duration if audio_path else 0.0
        self._query_task = asyncio.create_task(
            self._run_agy_stream(
                cmd=cmd,
                model=cfg["model"],
                audio_path=audio_path,
                audio_duration=audio_dur,
                has_screenshot=bool(shot_path),
                text_prompt=clean_text,
            )
        )
        return {"ok": True, "state": self._build_state_snapshot()}

    async def _run_agy_stream(
        self,
        cmd: List[str],
        model: str,
        audio_path: Optional[str],
        audio_duration: float,
        has_screenshot: bool,
        text_prompt: str,
    ) -> None:
        sub_kwargs = _deck_subprocess_kwargs()
        final_response = ""
        result_error = ""
        used_search = False
        succeeded = False

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=self._tmp_dir,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                limit=4 * 1024 * 1024,
                **sub_kwargs,
            )
            self._query_proc = proc

            async def _read_stream() -> None:
                nonlocal final_response, result_error, used_search, succeeded
                assert proc.stdout is not None
                while True:
                    raw_line = await proc.stdout.readline()
                    if not raw_line:
                        break
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    ev = obj.get("event")
                    if ev == "init":
                        cid = obj.get("conversation_id")
                        if cid:
                            self._agy_conversation_id = str(cid)
                        self._stream_status = "正在分析问题…"
                    elif ev == "step_update":
                        su = obj.get("step_update") or {}
                        step_type = su.get("step_type")
                        state = su.get("state")
                        if step_type == "tool" and state == "ACTIVE":
                            tool = su.get("tool_name", "")
                            if tool == "read_file":
                                self._stream_status = "正在读取语音与游戏画面…"
                            elif tool == "search_web":
                                used_search = True
                                self._stream_used_search = True
                                self._stream_status = "正在联网搜索攻略…"
                            else:
                                self._stream_status = "正在整理信息…"
                        elif step_type == "agent_response":
                            delta = su.get("text_delta")
                            if isinstance(delta, str) and delta:
                                self._stream_status = "正在生成攻略…"
                                self._stream_text = _clean_guide_text(self._stream_text + delta)
                    elif ev == "result":
                        res = obj.get("result") or {}
                        cid = res.get("conversation_id")
                        if cid:
                            self._agy_conversation_id = str(cid)
                        if res.get("status") == "SUCCESS":
                            succeeded = True
                            final_response = str(res.get("response") or self._stream_text)
                        else:
                            result_error = str(res.get("error") or f"状态异常: {res.get('status')}")

            await asyncio.wait_for(_read_stream(), timeout=AGY_QUERY_TIMEOUT)
            _, stderr_bytes = await asyncio.wait_for(proc.communicate(), timeout=5.0)
            stderr_txt = (stderr_bytes or b"").decode("utf-8", errors="replace").strip()

            if not succeeded:
                if self._stream_text.strip() and proc.returncode == 0:
                    succeeded = True
                    final_response = self._stream_text
                else:
                    self._stream_error = result_error or stderr_txt[:220] or f"攻略生成失败 (退出码 {proc.returncode})"
                    LOGGER.error("agy query failed: %s", self._stream_error)
                    return

            cleaned = _clean_guide_text(final_response or self._stream_text)
            if not cleaned:
                self._stream_error = "未收到文字攻略，请重试"
                return

            heard_q, guide_body = _extract_heard_question(cleaned) if audio_path else ("", cleaned)
            user_display = (
                heard_q
                if heard_q
                else (
                    text_prompt
                    or (f"语音提问 ({audio_duration:.1f}s)" if audio_path else "看当前画面给下一步提示")
                )
            )

            now_ts = time.time()
            self._ui_messages.append(
                {
                    "id": f"u_{uuid.uuid4().hex[:8]}",
                    "role": "user",
                    "text": user_display,
                    "has_audio": bool(audio_path),
                    "audio_duration": audio_duration,
                    "has_screenshot": has_screenshot,
                    "ts": now_ts,
                }
            )
            reply_msg_id = f"a_{uuid.uuid4().hex[:8]}"
            self._ui_messages.append(
                {
                    "id": reply_msg_id,
                    "role": "model",
                    "text": guide_body,
                    "used_search": used_search,
                    "model": model,
                    "ts": now_ts,
                }
            )

            # Clear pending audio ONLY after successful turn
            if audio_path and self._pending_audio_path == audio_path:
                self._safe_remove(audio_path)
                self._pending_audio_path = None
                self._pending_audio_duration = 0.0
                self._pending_audio_size_kb = 0.0

            # Auto-read walkthrough reply aloud if TTS is enabled in settings (also caches WAV in RAM!)
            if self.store.load().get("tts_enabled", False):
                self._start_tts_background(reply_msg_id, guide_body)

        except asyncio.CancelledError:
            self._stream_status = ""
            self._stream_text = ""
            raise
        except asyncio.TimeoutError:
            self._stream_error = "生成攻略超时，请重试（录音已保留）"
            if self._query_proc and self._query_proc.returncode is None:
                try:
                    self._query_proc.kill()
                    await self._query_proc.wait()
                except Exception:
                    pass
        except Exception as exc:
            self._stream_error = f"执行异常: {str(exc) or type(exc).__name__}"
            LOGGER.exception("agy stream error")
        finally:
            self._query_proc = None
            self._is_querying = False
            self._stream_status = ""
            self._stream_text = ""
