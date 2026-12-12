# Deck Guide AI

Steam Deck 上的 Decky Loader 游戏攻略助手。用手柄录下问题，可选择附上当前游戏截图，在侧栏阅读流式攻略或播放语音回答。

## 安装 v2.7.0

1. 在 Steam Deck 安装 Decky Loader，并为普通 SteamOS 用户安装支持 `agy acp --login` 的 [Antigravity CLI](https://antigravity.google/docs/getting-started/)（1.5.0 或更新版本）。
2. 在项目的 GitHub Releases 下载 `decky-game-guide-v2.7.0.zip`。
3. 在游戏模式下打开快捷菜单 → Decky → 设置 → Developer → Install Plugin from ZIP，选择下载的文件。

## 首次连接 Google 账号

打开插件设置 → 账号与授权 → 连接 Google 账号 → 打开 Google 授权页面。使用个人 Google 账号完成授权，复制页面上的一次性授权码，返回插件设置粘贴，然后选择「完成登录」。也可以选择「复制授权链接」，在常用浏览器上完成同一流程。已有可用的 CLI 登录会话时，可以直接提问。

如果设置页显示「安装 Antigravity CLI」，先在桌面模式下按官方说明安装 CLI，再回到插件设置。授权码只用于当前登录流程；登录会话由 CLI 管理。

## 语音朗读

攻略问答使用本机已登录的 Antigravity CLI。可选的语音朗读调用 Gemini TTS，需要单独的 Gemini API 密钥。在「账号与授权」选择「配置朗读 API Key」，打开 Google AI Studio 创建密钥，粘贴并保存，再开启「自动语音朗读回复」。插件从 Decky 插件设置目录中的 `api_key.txt` 或后端环境变量 `GEMINI_API_KEY` 读取密钥。

## 数据流

提问时，插件把问题、游戏上下文以及选用的录音和截图交给 CLI 处理。录音和截图在设备上使用临时文件，游戏切换或退出时插件会清理内存中的对话。开启云端朗读会将回答文本发送给 Google。CLI 和云服务各自的数据保留行为取决于其设置。

## 源码

`main.py` 是 Python 后端，`dist/index.js` 是 Decky 直接加载的 JavaScript 前端。

## 许可证

MIT，见 LICENSE。
