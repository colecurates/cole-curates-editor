"""Launch Cole Curates Studio: local server + native Mac window (falls back to the browser)."""
import socket, threading, time, sys, os
import uvicorn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def free_port(preferred=8765):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", preferred)); port = preferred
    except OSError:
        s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    s.close()
    return port


class Bridge:
    """Functions the UI can call inside the native window (window.pywebview.api.*)."""
    window = None

    def pick_video(self):
        import webview
        res = self.window.create_file_dialog(webview.OPEN_DIALOG, allow_multiple=False,
                                             file_types=("Videos (*.mov;*.mp4;*.m4v)", "All files (*.*)"))
        return res[0] if res else None


def already_running():
    """Only one Studio at a time: two copies would edit the same projects and could both auto-post."""
    import fcntl
    from engine.config import DATA_DIR
    fh = open(DATA_DIR / ".studio-app.lock", "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def main():
    lock = already_running()
    if lock is None:
        if sys.platform == "darwin":
            import subprocess
            subprocess.run(["osascript", "-e", 'display dialog "Cole Curates Studio is already open. Switch to it from the Dock '
                            '(or quit it with Cmd+Q first if you meant to restart it)." buttons {"OK"} default button "OK" '
                            'with title "Cole Curates Studio"'])
        else:
            print("Cole Curates Studio is already running.")
        return
    port = free_port()
    from server import app
    t = threading.Thread(target=lambda: uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning"), daemon=True)
    t.start()
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close(); break
        except OSError:
            time.sleep(0.1)
    url = f"http://127.0.0.1:{port}/"
    try:
        import webview
        bridge = Bridge()
        bridge.window = webview.create_window("Cole Curates Studio", url, js_api=bridge, width=1440, height=920,
                                              min_size=(1100, 720), background_color="#0B1A30")
        webview.start()
    except Exception as e:
        print("Native window unavailable, opening browser:", e)
        import webbrowser
        webbrowser.open(url)
        t.join()


if __name__ == "__main__":
    main()
