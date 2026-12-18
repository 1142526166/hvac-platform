# -*- coding: utf-8 -*-
"""
冰水群控平台 - 桌面壳
- 启动本地静态服务器（随机端口），serve 打包进 exe 的 index.html
- 用系统 WebView（Windows: Edge WebView2）打开窗口
- 通过原生保存桥向磁盘落盘，绕开 WebView2 内 Blob 下载不弹框的问题
- 不弹控制台
"""
import os, sys, threading, http.server, socketserver, random, time
import base64
import webview


class Bridge:
    """暴露给前端 window.pywebview.api 的原生方法。"""

    def __init__(self):
        self.window = None

    def saveFile(self, filename, b64, mime=""):
        """把 base64 文件内容保存到磁盘。
        filename: 建议文件名；b64: DataURL 之外的 base64 串；mime: 备用类型。
        返回 {"ok": True, "path": ...} / {"ok": False, "cancelled": True} / {"ok": False, "error": ...}
        """
        try:
            if self.window:
                result = self.window.create_file_dialog(
                    webview.SAVE_DIALOG, save_filename=filename
                )
                if not result:
                    return {"ok": False, "cancelled": True}
                path = result[0]
            else:
                folder = os.path.join(os.path.expanduser("~"), "Downloads")
                os.makedirs(folder, exist_ok=True)
                path = os.path.join(folder, filename)
            data = base64.b64decode(b64)
            with open(path, "wb") as f:
                f.write(data)
            return {"ok": True, "path": path}
        except Exception as e:  # 桥内异常不能抛到前端
            return {"ok": False, "error": str(e)}


def resource_dir():
    # PyInstaller 打包后资源在 sys._MEIPASS；源码运行时在脚本同目录
    if hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def start_server():
    root = resource_dir()
    os.chdir(root)
    port = random.randint(18000, 25000)
    handler = lambda *a: http.server.SimpleHTTPRequestHandler(*a)
    httpd = socketserver.TCPServer(("127.0.0.1", port), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    for _ in range(50):
        try:
            import urllib.request
            urllib.request.urlopen("http://127.0.0.1:%d/index.html" % port, timeout=0.3)
            break
        except Exception:
            time.sleep(0.1)
    return port


def main():
    port = start_server()
    bridge = Bridge()
    window = webview.create_window(
        "冰水系统能耗预测与参数化运行优化平台",
        "http://127.0.0.1:%d/index.html" % port,
        width=1440, height=900, min_size=(1100, 700),
        js_api=bridge,
    )
    bridge.window = window
    webview.start()


if __name__ == "__main__":
    main()
