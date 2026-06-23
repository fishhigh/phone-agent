"""
AccessService 通信模块
通过 localhost HTTP 调用无障碍服务 API
"""
import json
import urllib.request
import urllib.error

ACCESS_BASE = "http://127.0.0.1:8765"
TIMEOUT = 5


def _post(endpoint: str, data: dict) -> dict:
    url = f"{ACCESS_BASE}{endpoint}"
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        return {"success": False, "error": f"HTTP error: {e.reason}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _get(endpoint: str) -> dict:
    url = f"{ACCESS_BASE}{endpoint}"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        return {"success": False, "error": f"HTTP error: {e.reason}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def is_available() -> bool:
    result = _get("/status")
    return result.get("ok", False)


def screen() -> dict:
    """获取当前屏幕的 UI 树（精简版）

    返回:
    {
        "app": "com.meituan.android",
        "activity": "...",
        "elements": [
            {"id": 0, "type": "Button", "text": "搜索", "bounds": [...], "clickable": true},
            ...
        ]
    }
    """
    return _get("/screen")


def click(element_id: int) -> dict:
    """点击指定 id 的元素"""
    return _post("/click", {"id": element_id})


def type_text(text: str, element_id: int = None) -> dict:
    """在指定元素或当前焦点输入文本"""
    data = {"text": text}
    if element_id is not None:
        data["id"] = element_id
    return _post("/type", data)


def swipe(start_x: float, start_y: float,
          end_x: float, end_y: float,
          duration: int = 300) -> dict:
    """模拟滑动手势，坐标单位像素，duration 毫秒"""
    return _post("/swipe", {
        "start_x": start_x, "start_y": start_y,
        "end_x": end_x, "end_y": end_y,
        "duration": duration
    })


def tap(x: float, y: float) -> dict:
    """坐标点击——在像素坐标位置模拟点击。适用于无障碍 click 不生效的自定义 View（如抖音点赞、微信按钮等）。
    坐标来自 access_screen() 返回的元素 bounds: [left, top, right, bottom]，传入中心点 (left+right)/2, (top+bottom)/2
    """
    return _post("/swipe", {
        "start_x": x, "start_y": y,
        "end_x": x, "end_y": y,
        "duration": 50
    })


def press_key(key: str) -> dict:
    """触发系统按键: back/home/recents/notifications/lock_screen"""
    return _post("/key", {"key": key})
