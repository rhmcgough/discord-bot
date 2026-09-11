'''
import discord
import asyncio
import yt_dlp
from discord.ext import commands
from playlist import Playlist
from song import Song

FFMPEG_OPTIONS = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn -c:a libopus -f opus'
}

ytdl_opts = {
    'format': 'bestaudio/best',
    'quiet': True,
    'default_search': 'ytsearch',
    'noplaylist': True,
}
ytdl = yt_dlp.YoutubeDL(ytdl_opts)


class Music(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.playlist = Playlist()  # each cog instance gets its own playlist

    async def _play_next(self, ctx):
        next_song = self.playlist.play_next()
        vc = ctx.voice_client

        if not vc or not next_song:
            await ctx.send("✅ Playlist ended.")
            return

        try:
            info = ytdl.extract_info(next_song.page_url, download=False)
            source_url = info['url']
            next_song.base_url = source_url

            vc.play(
                discord.FFmpegOpusAudio(source_url, **FFMPEG_OPTIONS),
                after=lambda e: asyncio.run_coroutine_threadsafe(
                    self._play_next(ctx), self.bot.loop
                )
            )
            await ctx.send(embed=next_song.info.format_output("Now Playing 🎵"))

        except Exception as e:
            await ctx.send(f"❌ Error playing {next_song.info.title}: {e}")
            await self._play_next(ctx)

    @commands.command()
    async def join(self, ctx):
        if ctx.author.voice:
            await ctx.author.voice.channel.connect()
        else:
            await ctx.send("❌ You're not in a voice channel.")

    @commands.command()
    async def leave(self, ctx):
        if ctx.voice_client:
            await ctx.guild.voice_client.disconnect()
            await ctx.send("Left voice channel.")
        else:
            await ctx.send("Not in a voice channel.")

    @commands.command()
    async def play(self, ctx, *, query):
        vc = ctx.voice_client
        if not vc:
            if ctx.author.voice:
                vc = await ctx.author.voice.channel.connect()
            else:
                await ctx.send("❌ You need to be in a voice channel.")
                return

        try:
            info = ytdl.extract_info(query, download=False)
            if 'entries' in info:
                info = info['entries'][0]

            song = Song(
                origin="YouTube",
                host=ctx.author.name,
                base_url=None,
                uploader=info.get('uploader', 'Unknown'),
                title=info.get('title', 'Unknown'),
                duration=info.get('duration'),
                page_url=info.get('webpage_url'),
                thumbnail=info.get('thumbnail')
            )

            self.playlist.add_track(song)
            await ctx.send(embed=song.info.format_output("Added to Queue"))

            if not vc.is_playing() and self.playlist.get_len() > 0:
                await self._play_next(ctx)

        except Exception as e:
            await ctx.send(f"❌ Failed to add/play song: {e}")

    @commands.command()
    async def pause(self, ctx):
        vc = ctx.voice_client
        if vc and vc.is_playing():
            vc.pause()
            await ctx.send("⏸ Paused playback")
        else:
            await ctx.send("❌ Nothing is currently playing.")

    @commands.command()
    async def resume(self, ctx):
        vc = ctx.voice_client
        if vc and vc.is_paused():
            vc.resume()
            await ctx.send("▶ Resumed playback")
        else:
            await ctx.send("❌ Nothing is paused.")

    @commands.command()
    async def queue(self, ctx):
        if self.playlist.get_len() == 0 and not self.playlist.playlist_history:
            await ctx.send("❌ The playlist is empty")
            return

        lines = []
        if self.playlist.playlist_history:
            lines.append(f"🎵 Now playing: {self.playlist.playlist_history[-1].info.title}")
        for i, song in enumerate(self.playlist.playlist):
            lines.append(f"{i+1}. {song.info.title}")

        await ctx.send("\n".join(lines))

    @commands.command()
    async def clear(self, ctx):
        vc = ctx.voice_client
        if vc and vc.is_playing():
            vc.stop()
        self.playlist.clear_playlist()
        await ctx.send("✅ Cleared the playlist")

    @commands.command()
    async def skip(self, ctx):
        vc = ctx.voice_client
        if vc and vc.is_playing():
            vc.stop()
            await ctx.send("⏭️ Skipped.")
        else:
            await ctx.send("❌ No song is currently playing.")


async def setup(bot):
    await bot.add_cog(Music(bot))
'''