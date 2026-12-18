# -*- coding: utf-8 -*-
"""
冰水群控平台 - 桌面壳
- 启动本地静态服务器（随机端口，线程化），serve 打包进 exe 的 index.html
- 用系统 WebView（Windows: Edge WebView2）打开窗口
- 通过原生保存桥向磁盘落盘，绕开 WebView2 内 Blob 下载不弹框的问题
- 不弹控制台；壳侧异常写入本地日志便于排查
"""
import os, sys, threading, http.server, socketserver, random, time, base64, traceback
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


def app_bundle_dir():
    # 可写数据放在 EXE 所在目录（放在 D 盘时不写 C 盘）；源码运行时在脚本同目录
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _writable_dir(d):
    try:
        os.makedirs(d, exist_ok=True)
        return os.access(d, os.W_OK)
    except Exception:
        return False


def storage_dir():
    # WebView2 网页数据（缓存/本地存储）目录，优先跟随 EXE 所在盘；不可写则回落到默认
    d = os.path.join(app_bundle_dir(), "webview-data")
    return d if _writable_dir(d) else None


def log_path():
    candidates = [os.path.join(app_bundle_dir(), "app.log")]
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(os.path.join(appdata, "HVAC-Platform", "app.log"))
    candidates.append(os.path.join(os.path.expanduser("~"), "hvac-app.log"))
    for p in candidates:
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            test = p + ".write_test"
            open(test, "w", encoding="utf-8").close()
            os.remove(test)
            return p
        except Exception:
            continue
    return candidates[-1]


def write_log(msg):
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """窗口化模式下没有控制台，避免请求日志写 stderr 造成阻塞。"""

    def log_message(self, *args):
        pass


class _ThreadingServer(socketserver.ThreadingTCPServer):
    # 每个本地请求独立线程，避免单个慢请求把后续页面资源请求一起排队
    daemon_threads = True
    allow_reuse_address = True


def start_server():
    root = resource_dir()
    os.chdir(root)
    port = random.randint(18000, 25000)
    httpd = _ThreadingServer(("127.0.0.1", port), _QuietHandler)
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
    try:
        port = start_server()
        bridge = Bridge()
        window = webview.create_window(
            "冰水系统能耗预测与参数化运行优化平台",
            "http://127.0.0.1:%d/index.html" % port,
            width=1440, height=900, min_size=(1100, 700),
            js_api=bridge,
        )
        bridge.window = window
        webview.start(storage_path=storage_dir())
    except Exception:
        write_log(traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
