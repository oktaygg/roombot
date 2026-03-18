from flask import Flask
from threading import Thread
import time

app = Flask('')

@app.route('/')
def home():
    return "🎮 Room Bot is alive and running! Uptime: " + get_uptime()

start_time = time.time()

def get_uptime():
    uptime_seconds = int(time.time() - start_time)
    hours = uptime_seconds // 3600
    minutes = (uptime_seconds % 3600) // 60
    seconds = uptime_seconds % 60
    return f"{hours}h {minutes}m {seconds}s"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()