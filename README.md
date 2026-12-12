# Deck Guide AI

Steam Deck 上的 Decky Loader 游戏攻略助手。用手柄录下问题，可选择附上当前游戏截图，在侧栏阅读流式攻略或播放语音回答。

## 安装 v2.6.1

1. 在 Steam Deck 安装 Decky Loader，并为普通 SteamOS 用户安装和登录 Antigravity CLI（`agy`）。
2. 在项目的 GitHub Releases 下载 `decky-game-guide-v2.6.1.zip`。
3. 在游戏模式下打开快捷菜单 → Decky → 设置 → Developer → Install Plugin from ZIP，选择下载的文件。

## 语音朗读

攻略问答使用本机已登录的 Antigravity CLI。可选的语音朗读调用 Gemini TTS，需要单独的 Gemini API 密钥。插件从 Decky 插件设置目录中的 `api_key.txt` 或后端环境变量 `GEMINI_API_KEY` 读取密钥。

## 数据流

提问时，插件把问题、游戏上下文以及选用的录音和截图交给 CLI 处理。录音和截图在设备上使用临时文件，游戏切换或退出时插件会清理内存中的对话。开启云端朗读会将回答文本发送给 Google。CLI 和云服务各自的数据保留行为取决于其设置。

## 源码

`main.py` 是 Python 后端，`dist/index.js` 是 Decky 直接加载的 JavaScript 前端。

## 许可证

MIT，见 LICENSE。
