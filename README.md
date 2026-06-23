# Phone Agent — 小V手机助手

DeepSeek-V4 驱动的 Android 手机 AI Agent，跑在 Termux 里，通过 Accessibility Service 直接操控手机。

## 架构

```
Termux → Python 3.13 → DeepSeek-V4-Pro API → Tool Calling Agent Loop
                                ↕
                    Accessibility Service (localhost:8765)
                                ↕
                         Android 屏幕/点击/输入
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
- 危险 shell 命令（rm -rf / reboot / chmod 777 等）需用户确认
- 禁止支付、权限变更、卸载等敏感操作

## 快速开始

1. 在 Android 手机上安装 Termux，安装 Python 3.13
2. 编译安装 AccessService Agent APK（`~/AccessService/`）
3. 将 API Key 写入 `~/.phone-agent/api_key`
4. 将脚本 `phone-agent` 放入 `~/.termux/bin/`
5. 在 Termux 中运行 `phone-agent`

## 依赖

- DeepSeek API（deepseek-v4-pro）
- Termux:API（通知、振动、手电筒等）
- Android Accessibility Service
