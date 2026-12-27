import asyncio
import datetime
import random
from collections import deque

import discord
import yt_dlp
from discord.ext import commands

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


class Song:
    def __init__(
        self,
        origin,
        host,
        base_url=None,
        uploader=None,
        title=None,
        duration=None,
        page_url=None,   # store the original YouTube page URL here
        thumbnail=None,
        embed_color=0x000000,
        songinfo_uploader="Uploader",
        songinfo_duration="Duration",
        songinfo_unknown_duration="Unknown"
    ):
        self.host = host
        self.origin = origin
        self.base_url = base_url        # will hold the fresh stream URL when playing
        self.page_url = page_url        # original YouTube URL
        self.embed_color = embed_color
        self.songinfo_uploader = songinfo_uploader
        self.songinfo_duration = songinfo_duration
        self.songinfo_unknown_duration = songinfo_unknown_duration

        self.info = self.SongInfo(uploader, title, duration, page_url, thumbnail, self)

    def __repr__(self):
        return f"<Song title={self.info.title} host={self.host}>"

    class SongInfo:
        def __init__(self, uploader, title, duration, page_url, thumbnail, parent):
            self.uploader = uploader
            self.title = title
            self.duration = duration
            self.page_url = page_url
            self.thumbnail = thumbnail
            self.parent = parent  # reference to outer Song instance

        def format_output(self, playtype):
            """Return a nicely formatted Discord embed for the song."""
            embed = discord.Embed(
                title=playtype,
                description=f"[{self.title}]({self.page_url})" if self.page_url else self.title,
                color=self.parent.embed_color
            )

            if self.thumbnail:
                embed.set_thumbnail(url=self.thumbnail)

            embed.add_field(
                name=self.parent.songinfo_uploader,
                value=self.uploader or "Unknown",
                inline=False
            )

            if self.duration is not None:
                duration_str = str(datetime.timedelta(seconds=self.duration))
            else:
                duration_str = self.parent.songinfo_unknown_duration

            embed.add_field(
                name=self.parent.songinfo_duration,
                value=duration_str,
                inline=False
            )

            return embed


class Playlist:
    def __init__(self):
        # Double-ended queues for efficient pops/appends
        self.playlist = deque()
        self.playlist_history = deque()
        self.trackname_history = deque()
        self.max_track_len = 10  # maximum number of history items to store
        self.looping = False

    def get_len(self):
        return len(self.playlist)

    def add_track(self, track):
        """Add a track to the playlist."""
        self.playlist.append(track)
    
    def get_track(self):
        """Return the current track"""
        return self.playlist[0]

    def randomize(self):
        """Randomly shuffle the playlist."""
        temp = list(self.playlist)
        random.shuffle(temp)
        self.playlist = deque(temp)

    def clear_playlist(self):
        """Clear the current playlist and its history."""
        self.playlist.clear()
        self.playlist_history.clear()
        self.trackname_history.clear()

    def add_name(self, name):
        """Keep track of the names of recently played tracks."""
        self.trackname_history.append(name)
        if len(self.trackname_history) > self.max_track_len:
            self.trackname_history.popleft()

    def play_next(self):
        """Play the next track."""
        if not self.playlist:
            return None

        current_track = self.playlist.popleft() 
        self.playlist_history.append(current_track)
        self.add_name(current_track)

        if self.looping:
            self.playlist.append(current_track)

        if len(self.playlist_history) > self.max_track_len:
            self.playlist_history.popleft()

        return current_track

    def play_prev(self):
        """Go back to the previous track (if any)."""
        if not self.playlist_history:
            return None

        prev_track = self.playlist_history.pop()
        self.playlist.appendleft(prev_track)
        return prev_track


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