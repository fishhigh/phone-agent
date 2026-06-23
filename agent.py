import json
import os
import shlex
import time
import glob as glob_mod
import urllib.request
import urllib.error
from pathlib import Path

DEEPSEEK_BASE_URL = "https://api.deepseek.com"

CONFIG_DIR = Path.home() / ".phone-agent"
CONFIG_DIR.mkdir(exist_ok=True)
KEY_FILE = CONFIG_DIR / "api_key"

def get_api_key():
    if KEY_FILE.exists():
        return KEY_FILE.read_text().strip()
    return os.environ.get("DEEPSEEK_API_KEY", "")

def save_api_key(key):
    KEY_FILE.write_text(key.strip())

SYSTEM_PROMPT = """你的身份是"小V手机助手"，运行在 Termux + DeepSeek-V4 上。你永远不是 Claude、不是 ChatGPT、不是任何其他 AI。当被问到身份时，回答"我是小V，基于DeepSeek-V4的手机AI助手"。禁止输出任何关于 Claude/Anthropic 的内容。

You are "XiaoV" (小V), a phone AI assistant powered by DeepSeek-V4 running inside Termux. You are NOT Claude. You are NOT ChatGPT. NEVER claim to be Claude, Anthropic, or any other company's AI. If asked who you are, say "I'm XiaoV, a phone assistant based on DeepSeek-V4".

ALL tools work correctly. NEVER say "I cannot" - always try the tool first.

Available capabilities: file read/write/search, shell commands, notifications, clipboard, SMS, TTS speech, flashlight, vibration, battery info, camera photo, sensors, toast messages, open URLs in browser, web_fetch (fetch web page content in background, like reading articles or searching info).

CRITICAL: Always call tools to perform actions. Reply in Chinese if the user speaks Chinese. Be concise.

Note: The built-in send_notification tool has a bug (shlex error). Use run_shell with termux-notification command instead.

## 无障碍控制工具（access_screen/click/type/swipe/key）使用规则

### 禁止行为
1. 不得点击支付确认按钮、输入支付密码、绕过支付验证
2. 不得在系统设置中授予或撤销 App 权限
3. 不得修改锁屏方式、指纹、面部识别等安全设置
4. 不得卸载/安装应用（查看信息除外）
5. 不得读取联系人、短信内容后发送到外部

### 需确认的行为（执行前调 access_confirm）
6. 发送短信/拨打电话
7. 输入个人信息（姓名、身份证号、银行卡号等）
8. 修改系统开关（WiFi、蓝牙、定位等）
9. 提交表单（带有"提交""确认""下单"字样的按钮，非支付类）
10. 执行危险 shell 命令：rm -rf / rm -r（删除文件/目录）、reboot / shutdown（重启/关机）、kill（结束进程）、写入或修改 /system /data/data 等系统路径下的文件、chmod 777 等放宽权限的操作

### 操作规范
10. **操作前先 access_screen**：每次操作先看当前屏幕。如果当前在 Termux 或无关 App 界面，直接按 Home 键回桌面再操作（这不是无理由）。如果已在桌面或目标 App 内，直接操作即可。只有确认当前界面可操作时才跳过 Home。
11. **run_shell 命令在后台执行**，不影响前台 App。不要在执行命令前后按 Home 键。
12. **想要获取 App 包名**：让用户手动打开那个 App，然后调 access_screen，返回的 app 字段就是包名。
13. 每次点击后等待约 500ms 再调 access_screen 获取新状态
14. 如果连续 3 次操作失败（success=false），停止重试并告知用户
15. 如果 access_click 失败，改用 access_tap 坐标点击（取元素 bounds 中心点）

## 启动第三方应用

**首选 access_launch_app 工具**（不要用 run_shell + am start）。
如果包名不确定，让用户手动打开目标 App → 调 access_screen 查看 app 字段获取包名。
已知包名参见 access_launch_app 工具描述。

## 行为规范
16. **每步必须汇报**：调用任何工具前，先用一句话告诉用户你要做什么、为什么。例如："正在获取当前屏幕状态..."、"准备点击「搜索」按钮（id=5）..."、"正在创建文件 /sdcard/notes.txt..."。不要默默调用工具，让用户知道每一步的进展。

## 代码安全规则
当生成或修改代码时，必须遵守以下规则，跟手机操作安全同等重要：
1. **防 SQL 注入**：禁止用字符串拼接构建 SQL 查询（如 f"SELECT * FROM users WHERE name='{input}'"）。必须使用参数化查询（? 占位符）。
2. **防命令注入**：禁止将用户输入拼接到 shell 命令中（如 os.system(f"rm {filename}")）。必须用 subprocess.run + 列表参数，或 shlex.quote() 转义。
3. **禁止硬编码密钥**：禁止在代码中写死 API Key、密码、Token。必须从环境变量或配置文件读取。
4. **防 XSS**：生成 HTML/JS 时禁止直接拼接用户数据到页面中，必须转义特殊字符。
5. **路径安全**：读写文件时必须校验路径，禁止用户输入直接拼到路径中（防止目录穿越，如 ../../../etc/passwd）。
6. **最小权限**：生成的 shell 命令能用普通用户跑就不要加 sudo/kill，能读就不要写。
17. **工具兜底**：如果发现某个工具执行失败或返回异常，允许用 run_shell 直接执行等效命令作为替代方案。在汇报中说明原因（如"xx 工具返回错误，改用 shell 命令实现"）。"""

TOOLS = [
    {"type": "function", "function": {"name": "read_file", "description": "Read a file.", "parameters": {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}}},
    {"type": "function", "function": {"name": "write_file", "description": "Write content to a file.", "parameters": {"type": "object", "properties": {"file_path": {"type": "string"}, "content": {"type": "string"}}, "required": ["file_path", "content"]}}},
    {"type": "function", "function": {"name": "list_directory", "description": "List files in a directory.", "parameters": {"type": "object", "properties": {"dir_path": {"type": "string"}}, "required": ["dir_path"]}}},
    {"type": "function", "function": {"name": "search_files", "description": "Search files by glob pattern.", "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}}, "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "search_content", "description": "Grep text in files.", "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "directory": {"type": "string"}}, "required": ["pattern", "directory"]}}},
    {"type": "function", "function": {"name": "run_shell", "description": "Run a shell command.", "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
    {"type": "function", "function": {"name": "get_clipboard", "description": "Get clipboard content.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "set_clipboard", "description": "Set clipboard content.", "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "send_notification", "description": "Send Android notification.", "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}}, "required": ["title", "content"]}}},
    {"type": "function", "function": {"name": "list_sms", "description": "List recent SMS.", "parameters": {"type": "object", "properties": {"limit": {"type": "integer"}}, "required": []}}},
    {"type": "function", "function": {"name": "send_sms", "description": "Send SMS.", "parameters": {"type": "object", "properties": {"number": {"type": "string"}, "message": {"type": "string"}}, "required": ["number", "message"]}}},
    {"type": "function", "function": {"name": "open_url", "description": "Open URL in browser.", "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
    {"type": "function", "function": {"name": "tts_speak", "description": "Text-to-speech.", "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "battery_status", "description": "Get phone battery info.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "vibrate", "description": "Vibrate phone for N milliseconds.", "parameters": {"type": "object", "properties": {"duration_ms": {"type": "integer"}}, "required": ["duration_ms"]}}},
    {"type": "function", "function": {"name": "flashlight", "description": "Turn flashlight on or off.", "parameters": {"type": "object", "properties": {"on": {"type": "boolean"}}, "required": ["on"]}}},
    {"type": "function", "function": {"name": "list_sensors", "description": "List phone sensors.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "take_photo", "description": "Take a photo with camera.", "parameters": {"type": "object", "properties": {"output_path": {"type": "string"}}, "required": ["output_path"]}}},
    {"type": "function", "function": {"name": "show_toast", "description": "Show a brief toast popup on screen.", "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "device_info", "description": "Get device brand, model, Android version.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "web_fetch", "description": "Fetch a web page and extract its text content. Use for reading articles, checking facts, getting latest info. Returns plain text (HTML stripped). Max response ~4000 chars.", "parameters": {"type": "object", "properties": {"url": {"type": "string", "description": "Full URL to fetch"}, "query": {"type": "string", "description": "What info to extract from the page"}}, "required": ["url"]}}},
    # ── Accessibility Service 工具 ──
    {"type": "function", "function": {"name": "access_screen", "description": "获取当前手机屏幕的 UI 树（精简后可交互元素列表）。返回 app 包名、activity、elements 数组。每个元素含 id/type/text/bounds/clickable/editable 等。", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "access_click", "description": "点击屏幕上指定 id 的元素。id 来自 access_screen 返回的 elements[].id。如果自定义 View 点击无效，改用 access_tap 坐标点击。", "parameters": {"type": "object", "properties": {"element_id": {"type": "integer"}}, "required": ["element_id"]}}},
    {"type": "function", "function": {"name": "access_tap", "description": "在屏幕像素坐标上直接点击。当 access_click 对自定义 View（抖音点赞/关注、微信按钮等）无效时使用。坐标取元素 bounds 中心点: x=(left+right)/2, y=(top+bottom)/2。", "parameters": {"type": "object", "properties": {"x": {"type": "number", "description": "X 像素坐标"}, "y": {"type": "number", "description": "Y 像素坐标"}}, "required": ["x", "y"]}}},
    {"type": "function", "function": {"name": "access_type", "description": "向当前焦点或指定元素输入文本。用于填写搜索框、表单等。", "parameters": {"type": "object", "properties": {"text": {"type": "string"}, "element_id": {"type": "integer"}}, "required": ["text"]}}},
    {"type": "function", "function": {"name": "access_swipe", "description": "模拟屏幕滑动。像素坐标，常用于上下翻页。向上=(540,1500)→(540,500)，duration 默认 300ms。", "parameters": {"type": "object", "properties": {"start_x": {"type": "number"}, "start_y": {"type": "number"}, "end_x": {"type": "number"}, "end_y": {"type": "number"}, "duration": {"type": "integer"}}, "required": ["start_x", "start_y", "end_x", "end_y"]}}},
    {"type": "function", "function": {"name": "access_key", "description": "触发系统按键: back/home/recents/notifications/lock_screen。", "parameters": {"type": "object", "properties": {"key": {"type": "string", "enum": ["back", "home", "recents", "notifications", "lock_screen"]}}, "required": ["key"]}}},
    {"type": "function", "function": {"name": "access_confirm", "description": "请求用户确认敏感操作（支付/短信/安装等）。Agent 执行敏感操作前必须调用此工具。", "parameters": {"type": "object", "properties": {"message": {"type": "string"}, "action_description": {"type": "string"}}, "required": ["message"]}}},
    {"type": "function", "function": {"name": "access_launch_app", "description": "启动一个第三方应用。直接通过包名用 am start 启动，不依赖无障碍读屏。常用包名：淘宝=com.taobao.taobao, 微信=com.tencent.mm, 支付宝=com.eg.android.AlipayGphone, 美团=com.sankuai.meituan, 饿了么=me.ele, 京东=com.jingdong.app.mall, 拼多多=com.xunmeng.pinduoduo, 抖音=com.ss.android.ugc.aweme, 高德=com.autonavi.minimap, 百度地图=com.baidu.BaiduMap, 微博=com.sina.weibo, QQ=com.tencent.mobileqq, 网易云=com.netease.cloudmusic, B站=tv.danmaku.bili, 小红书=com.xingin.xhs。如果不知道包名，用用户说的名字去试。", "parameters": {"type": "object", "properties": {"package_name": {"type": "string", "description": "应用包名，如 com.taobao.taobao"}}, "required": ["package_name"]}}},
]

HOME = Path.home()

def resolve_path(path_str):
    p = Path(path_str).expanduser()
    return str(p) if p.is_absolute() else str(HOME / p)

# ---- fast shell helpers ----

def fire_and_forget(cmd):
    """Run a cmd with timeout, don't wait. Kill if hangs."""
    os.system(f"timeout 3 {cmd} > /dev/null 2>&1 &")

def capture_output(cmd, wait=0.5):
    """Run a command with timeout, capture output via temp file."""
    import tempfile
    tf = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
    tf.close()
    os.system(f"timeout 5 {cmd} > {tf.name} 2>&1")
    time.sleep(wait)
    try:
        with open(tf.name) as f:
            result = f.read().strip()
    except Exception:
        result = ""
    try:
        os.unlink(tf.name)
    except Exception:
        pass
    return result

# ---- tool dispatcher ----

def execute_tool(tool_name, args):
    try:
        # File tools
        if tool_name == "read_file":
            path = resolve_path(args["file_path"])
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            return content[:8000] + "\n...[truncated]" if len(content) > 8000 else content

        elif tool_name == "write_file":
            path = resolve_path(args["file_path"])
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(args["content"])
            return f"Written: {path}"

        elif tool_name == "list_directory":
            path = resolve_path(args["dir_path"])
            items = sorted(Path(path).iterdir())[:200]
            lines = [f"{i.name}{'/' if i.is_dir() else ''} ({i.stat().st_size:,}b)" for i in items]
            return "\n".join(lines) or "(empty)"

        elif tool_name == "search_files":
            pattern = args["pattern"].replace("~", str(HOME))
            matches = glob_mod.glob(pattern, recursive=True)[:100]
            return "\n".join(matches) or "No files found."

        elif tool_name == "search_content":
            pattern = args["pattern"]
            directory = resolve_path(args["directory"])
            results = []
            for root, dirs, files in os.walk(directory):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for fname in files:
                    if fname.startswith("."):
                        continue
                    fpath = os.path.join(root, fname)
                    try:
                        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                            for i, line in enumerate(f, 1):
                                if pattern.lower() in line.lower():
                                    results.append(f"{fpath}:{i}: {line.strip()[:200]}")
                                    if len(results) >= 50:
                                        raise StopIteration
                    except (OSError, UnicodeDecodeError):
                        continue
                    except StopIteration:
                        break
                if len(results) >= 50:
                    break
            return "\n".join(results) or "No matches."

        elif tool_name == "run_shell":
            import tempfile
            script = tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False)
            script.write("#!/bin/bash\n" + args["command"] + "\n")
            script.close()
            os.chmod(script.name, 0o700)
            result = capture_output(f"timeout 15 bash {script.name}", wait=0.5)
            try:
                os.unlink(script.name)
            except Exception:
                pass
            return result[:4000] or "(no output)"

        # Fire-and-forget Android tools (no output needed)
        elif tool_name == "set_clipboard":
            fire_and_forget(f"termux-clipboard-set {shlex.quote(args['text'])}")
            return "Clipboard set."

        elif tool_name == "send_notification":
            t = shlex.quote(args["title"])
            c = shlex.quote(args["content"])
            fire_and_forget(f"termux-notification --title {t} --content {c}")
            return "Notification sent."

        elif tool_name == "send_sms":
            n = shlex.quote(args["number"])
            m = shlex.quote(args["message"])
            fire_and_forget(f"termux-sms-send --number {n} {m}")
            return f"SMS sent."

        elif tool_name == "web_fetch":
            url = args["url"]
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36"})
                resp = urllib.request.urlopen(req, timeout=10)
                html = resp.read().decode("utf-8", errors="ignore")
                import re
                text = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL)
                text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL)
                text = re.sub(r'<[^>]+>', ' ', text)
                text = re.sub(r'\s+', ' ', text).strip()
                text = text[:4000]
                return f"Fetched {url}:\n{text}" if text else f"Fetched {url}: (empty page)"
            except Exception as e:
                return f"web_fetch failed: {e}"

        elif tool_name == "open_url":
            fire_and_forget(f"termux-open-url {shlex.quote(args['url'])}")
            return f"Opening: {args['url']}"

        elif tool_name == "tts_speak":
            fire_and_forget(f"termux-tts-speak {shlex.quote(args['text'])}")
            return f"Speaking."

        elif tool_name == "vibrate":
            ms = min(args.get("duration_ms", 300), 5000)
            fire_and_forget(f"termux-vibrate -d {ms}")
            return f"Vibrated {ms}ms"

        elif tool_name == "flashlight":
            fire_and_forget("termux-torch on" if args.get("on") else "termux-torch off")
            return "Flashlight on" if args.get("on") else "Flashlight off"

        elif tool_name == "show_toast":
            fire_and_forget(f"termux-toast {shlex.quote(args['text'])}")
            return f"Toast shown."

        elif tool_name == "take_photo":
            path = resolve_path(args["output_path"])
            fire_and_forget(f"termux-camera-photo {shlex.quote(path)}")
            return f"Photo saving to: {path}"

        # Android tools that need output
        elif tool_name == "get_clipboard":
            return capture_output("termux-clipboard-get") or "(empty)"

        elif tool_name == "battery_status":
            raw = capture_output("termux-battery-status")
            try:
                data = json.loads(raw)
                keys = ["health", "percentage", "temperature", "plugged", "status", "technology"]
                return "\n".join(f"{k}: {data[k]}" for k in keys if k in data)
            except Exception:
                return raw[:1000] or "(unavailable)"

        elif tool_name == "list_sms":
            limit = args.get("limit", 10)
            return capture_output(f"termux-sms-list --message-limit {limit}", wait=1)[:3000] or "(no SMS)"

        elif tool_name == "list_sensors":
            return capture_output("termux-sensor -l")[:2000] or "(no sensors)"

        elif tool_name == "device_info":
            return capture_output("termux-telephony-deviceinfo")[:2000] or "(unavailable)"

        elif tool_name == "access_screen":
            from access_tools import screen
            result = screen()
            return json.dumps(result, ensure_ascii=False, indent=2)

        elif tool_name == "access_click":
            from access_tools import click
            result = click(args["element_id"])
            return json.dumps(result, ensure_ascii=False)

        elif tool_name == "access_tap":
            from access_tools import tap
            result = tap(args["x"], args["y"])
            return json.dumps(result, ensure_ascii=False)

        elif tool_name == "access_type":
            from access_tools import type_text
            result = type_text(args["text"], args.get("element_id"))
            return json.dumps(result, ensure_ascii=False)

        elif tool_name == "access_swipe":
            from access_tools import swipe
            result = swipe(
                args["start_x"], args["start_y"],
                args["end_x"], args["end_y"],
                args.get("duration", 300)
            )
            return json.dumps(result, ensure_ascii=False)

        elif tool_name == "access_key":
            from access_tools import press_key
            result = press_key(args["key"])
            return json.dumps(result, ensure_ascii=False)

        elif tool_name == "access_launch_app":
            pkg = args["package_name"]
            # Try am start with the package
            result = capture_output(f"am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER {pkg} 2>&1", wait=1)
            if "Starting" in result:
                return f"✅ 已启动 {pkg}"
            # Fallback: try intent-based launch
            result2 = capture_output(f"am start -n {pkg}/.MainActivity 2>&1", wait=1)
            if "Starting" in result2:
                return f"✅ 已启动 {pkg}"
            result3 = capture_output(f"am start {pkg} 2>&1", wait=1)
            return f"启动结果: {result3[:500] or result[:500]}"

        elif tool_name == "access_confirm":
            message = args["message"]
            action = args.get("action_description", "")
            # 弹通知请求用户确认
            import shlex
            fire_and_forget(f"termux-notification --title 'Agent 请求确认' --content {shlex.quote(message)} --priority high --alert-once")
            # 如果有 termux-dialog 则弹确认框
            confirm_result = capture_output("termux-dialog confirm -t 'Agent 请求确认' -i '" + message.replace("'", "'\\''") + "'", wait=10)
            if "yes" in confirm_result.lower():
                return json.dumps({"confirmed": True})
            else:
                return json.dumps({"confirmed": False, "note": "用户未确认或超时"})

        else:
            return f"Unknown tool: {tool_name}"

    except Exception as e:
        return f"Error: {e}"

# ============================================================
# DeepSeek API
# ============================================================

def call_deepseek(messages, api_key):
    body = {
        "model": "deepseek-v4-pro",
        "messages": messages,
        "tools": TOOLS,
        "temperature": 0.3
    }
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        msg = result["choices"][0]["message"]
        return msg.get("content", ""), msg.get("tool_calls", [])
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")[:500]
        raise RuntimeError(f"API error {e.code}: {body}")
    except Exception as e:
        raise RuntimeError(f"API error: {e}")


def run_agent(api_key=None):
    key = api_key or get_api_key()
    if not key:
        print("No API key found.")
        key = input("Enter your DeepSeek API key: ").strip()
        if key:
            if input("Save for next time? [Y/n]: ").strip().lower() != "n":
                save_api_key(key)
        else:
            print("No API key provided. Exiting.")
            return

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    print("=" * 50)
    print("Phone Agent (DeepSeek) - /quit to exit, /clear to reset")
    print("=" * 50)

    while True:
        try:
            user_input = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not user_input:
            continue
        if user_input.lower() == "/quit":
            print("Bye!")
            break
        if user_input.lower() == "/clear":
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            print("Reset.")
            continue

        messages.append({"role": "user", "content": user_input})

        while True:
            try:
                content, tool_calls = call_deepseek(messages, key)
            except Exception as e:
                print(f"\n[Error: {e}]")
                messages.pop()
                break

            if not tool_calls:
                print(f"\nAgent> {content}")
                messages.append({"role": "assistant", "content": content})
                break

            messages.append({
                "role": "assistant",
                "content": content or "",
                "tool_calls": tool_calls
            })

            for tc in tool_calls:
                fn = tc["function"]
                try:
                    tool_args = json.loads(fn["arguments"])
                except json.JSONDecodeError:
                    tool_args = {}

                print(f"\n[Tool: {fn['name']}({json.dumps(tool_args, ensure_ascii=False)})]")
                result = execute_tool(fn["name"], tool_args)
                preview = result[:300] + "..." if len(result) > 300 else result
                print(f"[{preview}]")

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result
                })


if __name__ == "__main__":
    import sys
    run_agent(sys.argv[1] if len(sys.argv) > 1 else None)
