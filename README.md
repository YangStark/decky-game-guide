# Deck Guide AI · Steam Deck 游戏攻略助手

游戏中按右侧「…」键打开 Decky 面板，就能用麦克风提问、附上游戏截图，并在侧栏阅读攻略。

**第一次安装请用 Steam Deck 的浏览器打开本页。** 下列步骤从原版 SteamOS 开始，只需这台 Deck、网络和可使用 Google Antigravity 服务的个人 Google 账号。你可以自己操作，无需编程经验、其他电脑、Git 或编译工具。v2.7.0 的攻略功能使用 Google 的 Antigravity CLI（命令名为 `agy`），第 2 步会把它装好。朗读是可选功能，可以在第一次提问成功后再设置。

## 1. 进入桌面模式，安装 Decky Loader

已经能在「…」菜单里看到 Decky 插头图标的玩家，可以从第 2 步开始。

1. 按左侧 **STEAM** 键 → **电源（Power）** → **切换到桌面（Switch to Desktop）**。在桌面上可以用触屏或右触控板操作。按 **STEAM + X** 可以呼出屏幕键盘。
2. 在桌面浏览器中下载 [Decky 官方安装器](https://github.com/SteamDeckHomebrew/decky-installer/releases/latest/download/decky_installer.desktop)。打开任务栏的文件管理器 **Dolphin**，进入 **Downloads（下载）**。如果 Firefox 把文件保存为 `decky_installer.desktop.download`，将它重命名为 `decky_installer.desktop`。
3. 把安装器拖到桌面，双击运行。如果系统询问是否执行，确认执行。安装器询问管理员密码时，已设置密码的用户输入本机密码；从未设置过的用户可选安装器提供的临时密码方案。
4. 选择 **Latest Release**（稳定版），等待安装完成。先留在桌面，继续下一步。[Decky 官方安装说明](https://github.com/SteamDeckHomebrew/decky-loader#-installation)

## 2. 安装插件提问所需的 Google 工具

1. 点桌面左下角应用菜单，搜索 **Konsole**，打开这个终端程序。使用平常的桌面用户即可。
2. 复制下面一行，在 Konsole 中用 **Ctrl + Shift + V** 或右键 → **粘贴**，按回车，等待安装完成。这是 Google 提供的 Linux 安装命令。[Google 官方安装说明](https://antigravity.google/docs/getting-started/)

   ```sh
   curl -fsSL https://antigravity.google/cli/install.sh | bash
   ```

3. 关闭 Konsole，再打开一个新窗口。分别运行下面两行，每行按一次回车。

   ```sh
   agy --version
   agy acp --help
   ```

   **成功标志**是第一行打印版本号，第二行的帮助里能找到 `--login`。插件内登录使用此选项，Google 从 CLI 1.5.0 开始提供。此时可以关闭 Konsole，登录在第 4 步完成。[Google 登录命令说明](https://antigravity.google/docs/ide/extensions/acp/)

## 3. 下载插件 ZIP，回到游戏模式安装

1. 仍在桌面浏览器里，点击 [下载 decky-game-guide-v2.7.0.zip](https://github.com/YangStark/decky-game-guide/releases/download/v2.7.0/decky-game-guide-v2.7.0.zip)，保存到 **Downloads**，保留 ZIP 原样。如果从 [Release 页面](https://github.com/YangStark/decky-game-guide/releases/tag/v2.7.0) 下载，选 **Assets** 下这个完整文件名。`Source code (zip)` 是给开发者看的源码归档。
2. 双击桌面上的 **Return to Gaming Mode（返回游戏模式）**。按右侧 **「…」**，选 **Decky 插头图标**，再点 **Decky 面板顶部的齿轮**。
3. 在 **General（常规）** 中打开 **Developer mode（开发者模式）**。然后进入 Decky 设置中出现的 **Developer（开发者）** 页。这里用的是 Decky 自己的开关。
4. 在 **Third-Party Plugins** 下找到 **Install Plugin from ZIP File**，点旁边的 **Browse（浏览）**。进入主目录里的 **Downloads**，选中 `decky-game-guide-v2.7.0.zip`，核对文件名并确认安装。
5. 返回 Decky 插件列表。**看到 Deck Guide AI** 就表示插件已装上。打开它。[Decky 官方菜单文字](https://github.com/SteamDeckHomebrew/decky-loader/blob/main/backend/decky_loader/locales/en-US.json)

## 4. 在插件里连接 Google 账号

1. 点 **Deck Guide AI 面板底部的齿轮** → **账号与授权** → **连接 Google 账号**。等待出现 **打开 Google 授权页面**，点它。
2. 在浏览器中用自己的个人 Google 账号完成授权，复制页面给出的**一次性授权码**。如果 Deck 上没有弹出浏览器，返回插件点 **复制授权链接**，把链接粘贴到常用浏览器打开。
3. 返回同一台 Deck 的 **账号与授权**，点 **粘贴一次性授权码**，粘贴后选 **完成登录**。看到 **Google 登录已完成**，点 **返回攻略**。已有可用的本机 `agy` 会话时，可以直接做下一步。

## 5. 用第一条攻略检查安装

1. 启动一款游戏，进入能操作角色或看到菜单的画面。按 **「…」** → **Decky** → **Deck Guide AI**。
2. 看底部的相机图标。**蓝色**表示这次提问会附上游戏画面。只想发声音时，先点一下相机关掉截图。
3. 点 **语音**，问一句「这个画面里我下一步应该做什么？」。说完点中间显示录音时长的**停止按钮**，再点 **发送 …s**。
4. **侧栏开始逐段出现文字回答**，说明提问流程已跑通。你可以继续追问。如果只想看文字攻略，安装到这里就完成了。

## 可选：让插件读出回答

游戏中的语音提问使用上面的 Google 登录。需要把**回答读出声**时，再准备一把有权使用 Gemini TTS 的 Gemini API Key。使用额度及费用取决于你的 Google 项目。

1. 打开插件底部齿轮 → **账号与授权** → **配置朗读 API Key（可选）** → **在 Google AI Studio 获取密钥**。
2. 在 AI Studio 登录并按页面提示选择或创建项目，创建 API Key，复制它。回到插件的 **粘贴 Gemini API Key** 输入框，粘贴并点 **保存朗读密钥**。[Google AI Studio 密钥管理](https://aistudio.google.com/apikey)
3. 看到 **朗读密钥已保存** 后，打开下方 **自动语音朗读回复**。返回攻略，再问一个问题，听到新回答即完成。密钥保存在这台 Deck 的插件设置目录中。

## 遇到问题时

| 看到的情况 | 下一步 |
| --- | --- |
| 游戏模式的「…」菜单没有 Decky 插头 | 回桌面确认第 1 步的安装器已完成并选择了 Latest Release，然后重新进入游戏模式。 |
| 设置里找不到 ZIP 安装按钮 | 打开 Decky 面板**顶部**齿轮，在 General 打开 Developer mode，再进 Developer 页。插件**底部**齿轮是账号和朗读设置。 |
| 安装后没有 Deck Guide AI | 在 Downloads 核对文件名。重新选 Release 附件 `decky-game-guide-v2.7.0.zip` 安装。 |
| 插件显示「安装 Antigravity CLI」，或「语音」按钮是灰色 | 返回桌面，用同一用户打开新的 Konsole，运行第 2 步的两条检查命令。如果提示找不到 `agy`，可以运行 `"$HOME/.local/bin/agy" --version` 检查默认安装位置。若该文件也不存在，重新执行第 2 步。 |
| Google 页面没有打开，或提示「登录已过期」 | 页面打不开时用「复制授权链接」。已过期时重新点「连接 Google 账号」，使用新页面生成的授权码。旧版 CLI 的帮助没有 `--login` 时，先更新 CLI。 |
| 能看到文字，但没有朗读声音 | 确认已保存朗读密钥、已开启「自动语音朗读回复」，再发一条新提问。检查 Deck 媒体音量，以及该密钥所属 Google 项目的 TTS 权限和额度。 |

## 数据与源码

发送提问时，插件将问题、游戏上下文以及选用的录音和截图交给本机 `agy` 处理。录音和截图会使用临时文件；切换或退出游戏时插件清理内存中的对话。使用云端朗读会将回答文本发送给 Google。CLI 和云服务的数据保留行为取决于各自的设置。

[Python 后端](main.py) 与 [Decky 加载的 JavaScript 前端](dist/index.js) 均随仓库公开，采用 [MIT 许可证](LICENSE)。v2.7.0 已通过模拟登录流程及安装包完整性检查；尚未在 Steam Deck 真机上完成从空白系统到首次回答的全流程验证。
