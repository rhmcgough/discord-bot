# api.py
#
# Serves the dashboard, and the API it gets its data from.
# To add an endpoint, write a method and list it in cog_load().
import hmac
import aiosqlite
from aiohttp import BasicAuth, web
from discord.ext import commands
from config import API_HOST, API_PORT, BACKEND_DIR, DASHBOARD_PASSWORD, LOG_DB_PATH

DASHBOARD_DIR = (BACKEND_DIR.parent / "frontend" / "dist").resolve()


# Asks for the password on every request. Any username works.
@web.middleware
async def require_password(request, handler):
    if DASHBOARD_PASSWORD:
        try:
            given = BasicAuth.decode(request.headers.get('Authorization', ''), 'utf-8').password
        except ValueError:
            given = ''
        if not hmac.compare_digest(given.encode(), DASHBOARD_PASSWORD.encode()):
            raise web.HTTPUnauthorized(headers={'WWW-Authenticate': 'Basic realm="Dashboard", charset="UTF-8"'})
    return await handler(request)


class Api(commands.Cog):
    def __init__(self, client):
        self.client = client

    async def cog_load(self):
        if API_HOST not in ('127.0.0.1', 'localhost', '::1') and not DASHBOARD_PASSWORD:
            raise RuntimeError('set DASHBOARD_PASSWORD in backend/.env before opening the dashboard to your network')

        app = web.Application(middlewares=[require_password])
        app.add_routes([
            web.get('/api/bot-stats', self.bot_stats),
            web.get('/api/recent-actions', self.recent_actions),
            web.get('/{path:.*}', self.dashboard),
        ])
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        await web.TCPSite(self.runner, API_HOST, API_PORT).start()
        print(f'[api.py] Dashboard running at http://{API_HOST}:{API_PORT}')

    async def cog_unload(self):
        await self.runner.cleanup()


# =================================
# API
# =================================

    async def bot_stats(self, request):
        guilds = self.client.guilds
        return web.json_response({
            "guilds": [guild.name for guild in guilds],
            "users": sum(guild.member_count or 0 for guild in guilds),
            "status": str(self.client.status) if self.client.is_ready() else "offline",
            "voice-channels": [f"{guild.name}: {channel.name}" for guild in guilds for channel in guild.voice_channels],
            "text-channels": [f"{guild.name}: {channel.name}" for guild in guilds for channel in guild.text_channels],
            "roles": [f"{guild.name}: {role.name}" for guild in guilds for role in guild.roles if role.name != "@everyone"],
        })

    async def recent_actions(self, request):
        try:
            async with aiosqlite.connect(f"{LOG_DB_PATH.as_uri()}?mode=ro", uri=True) as db:
                rows = await db.execute_fetchall("SELECT message, time FROM actions ORDER BY id DESC LIMIT 5")
        except aiosqlite.OperationalError:  # nothing logged yet
            rows = []
        return web.json_response([{"message": message, "time": time} for message, time in reversed(list(rows))])


# =================================
# React Dashboard
# =================================

    async def dashboard(self, request):
        path = request.match_info['path']
        if path.startswith('api/'):
            raise web.HTTPNotFound()

        # Only serve files inside the dashboard folder. React handles every other address.
        file = (DASHBOARD_DIR / path).resolve()
        if not (file.is_relative_to(DASHBOARD_DIR) and file.is_file()):
            file = DASHBOARD_DIR / 'index.html'
        if not file.is_file():
            raise web.HTTPNotFound(text="The dashboard isn't built yet. See the README.")
        return web.FileResponse(file)


async def setup(client):
    await client.add_cog(Api(client))
