# CareAI Oncology Platform - Standalone Hospital Workstation Desktop Application
import sys
import os
import time
import subprocess
import atexit
import urllib.request
import webview

PORT = 8501
URL = f'http://localhost:{PORT}'
SERVER_PROCESS = None

def is_server_running(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1.5) as response:
            return response.status in (200, 304)
    except Exception:
        return False

def start_backend_server():
    global SERVER_PROCESS
    if is_server_running(URL):
        print(f'[CareAI Desktop] Detected active server on {URL}')
        return

    print('[CareAI Desktop] Initializing CareAI Hospital Engine in background...')
    cmd = [
        sys.executable,
        '-m', 'streamlit', 'run',
        os.path.join(os.path.dirname(__file__), 'frontend', 'app.py'),
        '--server.port', str(PORT),
        '--server.headless', 'true',
        '--browser.serverAddress', 'localhost',
        '--server.enableCORS', 'false',
        '--server.enableXsrfProtection', 'false'
    ]

    # Spawn hidden or background process
    kwargs = {}
    if os.name == 'nt':
        # CREATE_NO_WINDOW flag on Windows
        kwargs['creationflags'] = 0x08000000

    SERVER_PROCESS = subprocess.Popen(cmd, **kwargs)
    
    # Wait for server to be responsive
    max_wait = 25
    start_time = time.time()
    print('[CareAI Desktop] Waiting for workstation engine to become ready...')
    while time.time() - start_time < max_wait:
        if is_server_running(URL):
            print('[CareAI Desktop] Workstation engine is online and responsive!')
            return
        time.sleep(0.5)

    print('[CareAI Desktop] Warning: Server start took longer than expected, launching window now...')

def cleanup():
    global SERVER_PROCESS
    if SERVER_PROCESS and SERVER_PROCESS.poll() is None:
        print('[CareAI Desktop] Terminating background server...')
        SERVER_PROCESS.terminate()
        try:
            SERVER_PROCESS.wait(timeout=3)
        except Exception:
            SERVER_PROCESS.kill()

atexit.register(cleanup)

def main():
    start_backend_server()
    
    # Create native Windows Workstation Desktop Application Window
    print('[CareAI Desktop] Launching CareAI Standalone Hospital Workstation Window...')
    window = webview.create_window(
        title='CareAI Oncology Platform | Hospital Clinical Workstation',
        url=URL,
        width=1440,
        height=920,
        resizable=True,
        fullscreen=False,
        min_size=(1050, 700),
        text_select=True,
        confirm_close=False
    )
    
    # Start WebView2 native desktop engine
    webview.start(private_mode=False)
    cleanup()

if __name__ == '__main__':
    main()
