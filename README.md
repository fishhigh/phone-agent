# Phone Agent — 小V手机助手

DeepSeek-V4 驱动的 Android 手机 AI Agent，跑在 Termux 里，通过 Accessibility Service 直接操控手机。27 个工具，后台静默抓网页，危险操作需确认，每步行为可追踪。

## 架构

```
Termux → Python 3.13 → DeepSeek-V4-Pro API → Tool Calling Agent Loop
                                ↕
                    Accessibility Service (localhost:8765)
                                ↕
                         Android 屏幕/点击/输入
```

## 一键安装

```bash
# 1. 在 Android 手机上安装 Termux (GitHub v0.119+) 和 Termux:API
# 2. 克隆仓库
git clone https://github.com/fishhigh/phone-agent.git ~/phone-agent
cd ~/phone-agent

# 3. 运行安装脚本
bash install.sh

# 4. 启动
phone-agent
```

## 手动安装

### 1. 部署 Agent 代码
```bash
pkg install python termux-api
cp agent.py access_tools.py ~/phone-agent/
cp phone-agent ~/.termux/bin/
chmod +x ~/.termux/bin/phone-agent
echo "sk-your-api-key" > ~/.phone-agent/api_key
```

### 2. 安装 AccessService APK
用 Android Studio 打开 `AccessService/` 目录编译，或直接安装预编译 APK。安装后在 设置 → 无障碍 → AccessService Agent 开启服务。

### 3. 启动
```bash
phone-agent
```

## 27 个工具

### 文件与终端
`read_file` `write_file` `list_directory` `search_files` `search_content` `run_shell`

### 系统控制
`send_notification` `get_clipboard` `set_clipboard` `vibrate` `flashlight` `tts_speak` `battery_status` `list_sensors` `device_info` `show_toast`

### 通信与媒体
`list_sms` `send_sms` `open_url` `take_photo` `web_fetch`

### 无障碍控制
`access_screen` `access_click` `access_tap` `access_type` `access_swipe` `access_key` `access_launch_app` `access_confirm`

## 安全设计

- Accessibility Service HTTP 仅绑定 127.0.0.1
- System prompt 内置代码安全规则（防 SQL 注入/命令注入/XSS/密钥硬编码）
- 危险 shell 命令（rm -rf / reboot / chmod 777 等）需弹窗确认
- 禁止支付、权限变更、卸载等敏感操作
- 每步操作前汇报，行为透明可追踪

## 保活配置

不同品牌手机需相应调整：

| 品牌 | 要点 |
|------|------|
| iQOO/Vivo | 后台高耗电允许 + 自启动 + 电池无限制 + 锁定最近任务 |
| 小米/HyperOS | 自启动 + 省电策略→无限制 + 锁定最近任务 |
| 华为/HarmonyOS | 启动管理→手动管理三项全开 + 电池优化→不允许 |
| 三星 | 优化电池使用量→排除 + 后台限制→从不 |

## 项目结构

```
phone-agent/
├── agent.py              # 主程序 (工具定义 + API 调用 + Agent Loop)
├── access_tools.py        # 无障碍服务通信模块 (HTTP client)
├── install.sh             # 一键部署脚本
├── phone-agent            # 启动脚本模板
└── AccessService/         # Android 无障碍服务 (Kotlin + Gradle)
    └── app/src/main/java/com/agent/access/
        ├── AgentAccessService.kt   # 无障碍服务核心
        ├── AgentHttpServer.kt      # HTTP 服务端 (手写，零依赖)
        ├── UiTreeParser.kt         # UI 树解析器
        └── MainActivity.kt         # 主界面
```

## 依赖

- DeepSeek API（deepseek-v4-pro）
- Termux + Termux:API
- Android 8.0+ (API 26+)
- Python 3.13
