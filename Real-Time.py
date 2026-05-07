import smtplib
import pyperclip
import time
import threading
import psutil
import win32gui
import win32process
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from PIL import ImageGrab
import os
from pynput import keyboard
import socket
import uuid
import platform
import requests

# ================= CONFIG =================
COOLDOWN = 30  # seconds between alerts

EMAIL_ADDRESS = input("Enter sender email (Gmail): ")
EMAIL_PASSWORD = input("Enter Gmail App Password: ")
TO_EMAIL = input("Enter receiver email: ")
SYSTEM_ID = input("Enter System ID / Student ID: ")

# ================= GLOBAL VARIABLES =================
last_clipboard_time = 0
last_ai_time = 0
last_window_time = 0
last_key_time = 0

detected_processes = set()

# ================= SYSTEM INFO =================
def get_system_info():
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        public_ip = requests.get("https://api64.ipify.org?format=json").json().get("ip", "Unavailable")
        mac = ':'.join(['{:02x}'.format((uuid.getnode() >> i) & 0xff)
                        for i in range(0, 8 * 6, 8)][::-1])

        return f"""
System ID: {SYSTEM_ID}
Hostname: {hostname}
Local IP: {local_ip}
Public IP: {public_ip}
MAC: {mac}
OS: {platform.system()} {platform.release()}
Processor: {platform.processor()}
"""
    except Exception as e:
        return f"Error retrieving system info: {e}"

SYSTEM_INFO = get_system_info()

# ================= EMAIL =================
def send_email(subject, body, screenshot_path=None):
    try:
        msg = MIMEMultipart()
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = TO_EMAIL
        msg["Subject"] = subject

        msg.attach(MIMEText(body + "\n\n" + SYSTEM_INFO, "plain"))

        if screenshot_path and os.path.exists(screenshot_path):
            with open(screenshot_path, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header("Content-Disposition",
                                f"attachment; filename={os.path.basename(screenshot_path)}")
                msg.attach(part)

        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()

        print(f"[EMAIL SENT] {subject}")

    except Exception as e:
        print(f"[EMAIL ERROR] {e}")

# ================= SCREENSHOT =================
def take_screenshot():
    filename = f"screenshot_{int(time.time())}.png"
    ImageGrab.grab().save(filename)
    return filename

# ================= CLIPBOARD =================
def monitor_clipboard():
    global last_clipboard_time
    last_data = ""

    while True:
        try:
            data = pyperclip.paste()

            if data != last_data:
                last_data = data

                if time.time() - last_clipboard_time > COOLDOWN:
                    print("[ALERT] Copy-Paste detected")

                    path = take_screenshot()
                    send_email("Copy-Paste Alert", f"Clipboard:\n{data}", path)

                    if os.path.exists(path):
                        os.remove(path)

                    last_clipboard_time = time.time()

        except Exception as e:
            print("Clipboard error:", e)

        time.sleep(1)

# ================= AI DETECTION =================
def detect_ai_usage():
    global last_ai_time
    ai_tools = ["chatgpt", "gemini", "bard", "openai"]

    while True:
        try:
            for proc in psutil.process_iter(['name']):
                name = proc.info['name'].lower()

                if any(ai in name for ai in ai_tools):
                    if name not in detected_processes:
                        if time.time() - last_ai_time > COOLDOWN:
                            detected_processes.add(name)

                            print("[ALERT] AI Tool detected:", name)

                            path = take_screenshot()
                            send_email("AI Tool Detected", f"Detected: {name}", path)

                            if os.path.exists(path):
                                os.remove(path)

                            last_ai_time = time.time()

            time.sleep(5)

        except Exception as e:
            print("AI detection error:", e)

# ================= WINDOW MONITOR =================
def monitor_window():
    global last_window_time
    last_window = None

    ignore_apps = ["SearchHost.exe", "StartMenuExperienceHost.exe"]

    while True:
        try:
            hwnd = win32gui.GetForegroundWindow()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process = psutil.Process(pid)

            current = process.name()

            if current in ignore_apps:
                last_window = current
                continue

            if current != last_window:
                print("[INFO] Switched to:", current)

                if time.time() - last_window_time > COOLDOWN:
                    print("[ALERT] Window changed:", current)

                    path = take_screenshot()
                    send_email("Window Change Alert", f"Switched to: {current}", path)

                    if os.path.exists(path):
                        os.remove(path)

                    last_window_time = time.time()

                last_window = current  # IMPORTANT FIX

        except Exception as e:
            print("Window error:", e)

        time.sleep(1)

# ================= KEY MONITOR =================
def on_key_press(key):
    global last_key_time

    try:
        if key == keyboard.Key.tab:
            if time.time() - last_key_time > COOLDOWN:
                print("[ALERT] Tab key pressed")

                path = take_screenshot()
                send_email("Suspicious Key Alert", "Tab key pressed", path)

                if os.path.exists(path):
                    os.remove(path)

                last_key_time = time.time()

    except Exception as e:
        print("Key error:", e)

# ================= MAIN =================
def main():
    print("=== Exam Monitoring System Started ===")

    threading.Thread(target=monitor_clipboard, daemon=True).start()
    threading.Thread(target=detect_ai_usage, daemon=True).start()
    threading.Thread(target=monitor_window, daemon=True).start()

    with keyboard.Listener(on_press=on_key_press) as listener:
        listener.join()

if __name__ == "__main__":
    main()