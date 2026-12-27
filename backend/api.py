# api.py
#
# Starts the dashboard for people to see bot data.
# Also provides an API. 
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import json
import os
from config import LOG_PATH

app = Flask(
    __name__,
    static_folder='../frontend/dist'
)
CORS(app)


# =================================
# Flask API
# =================================


bot_stats = {
    "guilds": [],
    "voice-channels": [],
    "text-channels": [],
    "roles": [],
    "recent-actions": [],
    "users": 0,
    "status": "offline"

}


# Called by main.py to pass the bot's current state to the dashboard.
def update_bot_stats(client):
    bot_stats['guilds'] = [guild.name for guild in client.guilds]
    bot_stats['users'] = sum(guild.member_count for guild in client.guilds)
    bot_stats['status'] = str(client.status)
    bot_stats['voice-channels'] = [f"{guild.name}: {channel.name}" for guild in client.guilds for channel in guild.voice_channels]
    bot_stats['text-channels'] = [f"{guild.name}: {channel.name}" for guild in client.guilds for channel in guild.text_channels]
    bot_stats['roles'] = [f"{guild.name}: {role.name}" for guild in client.guilds for role in guild.roles if role.name != "@everyone"]


@app.route('/api/bot-stats')
def get_bot_stats():    
    return jsonify(bot_stats)


@app.route('/api/recent-actions')
def get_recent_actions():
    try:
        with open(LOG_PATH, 'r') as f:
            actions = json.load(f)
        return jsonify(actions[-5:])
    except FileNotFoundError:
        return jsonify([])

# =================================
# React Dashboard
# =================================


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):

    if path == "":
        return send_from_directory(app.static_folder, 'index.html')
    

    file_path = os.path.join(app.static_folder, path)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return send_from_directory(app.static_folder, path)
    
    
    return send_from_directory(app.static_folder, 'index.html')


def run_flask():
    app.run(host='0.0.0.0', port=8005, debug=False)