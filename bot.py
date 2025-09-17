import discord
import asyncio
from yt_dlp import YoutubeDL
import random
import os
import glob
import subprocess
import google.generativeai as genai
import re

# --- Konfigurasi Token ---
# Ganti dengan token Discord bot kamu
DISCORD_TOKEN = 'MTQxNDcwNzM3NTQ3MDAxODczMg.Gc7FKh.cvxc5my_iAqY_0dsZMpJfLl3ANhVRxGgMJePY8'

# Ganti dengan kunci API Gemini kamu
GEMINI_API_KEY = 'AIzaSyBBYrJUymu9_e4Q6THLc3i1OHBZFwwBtsI'

# Konfigurasi Gemini
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

# --- Konfigurasi Keamanan ---
TOXIC_WORDS = ['anjg', 'memek', 'kontol', 'bangsat', 'bitch', 'fuck', 'asu', 'perek']
BLOCKED_DOMAINS = ['phising.com', 'scam-link.net'] 
SPAM_THRESHOLD = 5
SPAM_INTERVAL = 10
spam_tracker = {}

# Konfigurasi Link Discord
# Tambahkan ID channel yang diizinkan untuk mengirim link invite Discord
ALLOWED_INVITE_CHANNELS = []

# --- Konfigurasi Video & Audio ---
YTDL_OPTS_PLAY = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True
}

QUIZ_QUESTIONS = {
    "ibukota negara Indonesia?": "jakarta", "berapa jumlah planet di tata surya?": "8",
    "siapa presiden pertama Indonesia?": "soekarno",
    "ibukota provinsi Jawa Barat?": "bandung", "sungai terpanjang di dunia?": "nil", "siapa penemu lampu pijar?": "thomas edison",
    "gunung tertinggi di Indonesia?": "puncak jaya", "berapa jumlah sisi segitiga?": "3", "organ tubuh yang memompa darah?": "jantung"
}

# --- Konfigurasi Bot Discord ---
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

voice_client = None

@client.event
async def on_ready():
    print(f'Bot sudah online sebagai {client.user}')

@client.event
async def on_message(message):
    global voice_client

    if message.author == client.user:
        return
    
    # --- Periksa Keamanan untuk Setiap Pesan ---
    content_lower = message.content.lower()

    # Fungsionalitas Anti-Link Discord
    if 'discord.gg/' in content_lower or 'discord.com/invite/' in content_lower:
        if message.channel.id not in ALLOWED_INVITE_CHANNELS:
            await message.delete()
            embed = discord.Embed(description=f'Pesan {message.author.mention} dihapus karena berisi link undangan Discord yang tidak diizinkan di channel ini.', color=0xff0000)
            await message.channel.send(embed=embed, delete_after=10)
            return

    # Fungsionalitas Anti-Spam
    current_time = asyncio.get_event_loop().time()
    user_id = message.author.id
    if user_id not in spam_tracker:
        spam_tracker[user_id] = {'count': 1, 'last_time': current_time}
    else:
        time_diff = current_time - spam_tracker[user_id]['last_time']
        if time_diff < SPAM_INTERVAL:
            spam_tracker[user_id]['count'] += 1
            if spam_tracker[user_id]['count'] > SPAM_THRESHOLD:
                await message.channel.send(f'{message.author.mention}, tolong jangan spam.')
                async for msg in message.channel.history(limit=SPAM_THRESHOLD):
                    if msg.author == message.author:
                        await msg.delete()
                spam_tracker[user_id]['count'] = 0
        else:
            spam_tracker[user_id]['count'] = 1
        spam_tracker[user_id]['last_time'] = current_time

    # Fungsionalitas Anti-Toxic & Anti-Link
    if any(word in content_lower for word in TOXIC_WORDS):
        await message.delete()
        embed = discord.Embed(description=f'Pesan {message.author.mention} dihapus karena mengandung kata-kata tidak pantas.', color=0xff0000)
        await message.channel.send(embed=embed)
        return
    
    urls = re.findall('http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', content_lower)
    for url in urls:
        if any(domain in url for domain in BLOCKED_DOMAINS):
            await message.delete()
            embed = discord.Embed(description=f'Pesan {message.author.mention} dihapus karena mengandung link terlarang.', color=0xff0000)
            await message.channel.send(embed=embed)
            return

    # --- Fungsionalitas Berdasarkan Perintah/Tindakan ---
    content = message.content.lower().strip()

    if content == '!help' or content == '!commands':
        embed = discord.Embed(title="Daftar Perintah Bot", description="Berikut adalah perintah yang bisa kamu gunakan:", color=0x00ff00)
        embed.add_field(name="  Musik", value="`!v-join`\n`!v-play [URL/nama_lagu]`\n`!v-stop`\n`!v-leave`\n`!v-download-audio [URL]`", inline=False)
        embed.add_field(name="  Permainan", value="`!game-kuis`", inline=False)
        embed.add_field(name="  Moderasi (Khusus Admin)", value="`!allowchannel [ID channel]`\n`!unallowchannel [ID channel]`\n`!allowcategory [ID kategori]`\n`!unallowcategory [ID kategori]`", inline=False)
        embed.add_field(name="  Gemini AI", value="`@botgemini [pertanyaan]`", inline=False)
        embed.add_field(name="  Download Video", value="[Tempel URL YouTube/TikTok]", inline=False)
        await message.channel.send(embed=embed)
    
    # Perintah baru untuk mengelola channel yang diizinkan (Khusus Admin)
    elif content.startswith('!allowchannel'):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("Maaf, perintah ini hanya bisa digunakan oleh administrator.")
            return
        
        channel_id_str = content[len('!allowchannel '):].strip()
        try:
            channel_id = int(channel_id_str)
            if channel_id not in ALLOWED_INVITE_CHANNELS:
                ALLOWED_INVITE_CHANNELS.append(channel_id)
                await message.channel.send(f'Channel dengan ID `{channel_id}` telah diizinkan untuk mengirim link undangan Discord.')
            else:
                await message.channel.send(f'Channel dengan ID `{channel_id}` sudah terdaftar.')
        except ValueError:
            await message.channel.send("ID channel tidak valid. Pastikan kamu memasukkan angka.")

    elif content.startswith('!unallowchannel'):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("Maaf, perintah ini hanya bisa digunakan oleh administrator.")
            return

        channel_id_str = content[len('!unallowchannel '):].strip()
        try:
            channel_id = int(channel_id_str)
            if channel_id in ALLOWED_INVITE_CHANNELS:
                ALLOWED_INVITE_CHANNELS.remove(channel_id)
                await message.channel.send(f'Channel dengan ID `{channel_id}` telah dihapus dari daftar yang diizinkan.')
            else:
                await message.channel.send(f'Channel dengan ID `{channel_id}` tidak ditemukan dalam daftar.')
        except ValueError:
            await message.channel.send("ID channel tidak valid. Pastikan kamu memasukkan angka.")
    
    elif content.startswith('!allowcategory'):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("Maaf, perintah ini hanya bisa digunakan oleh administrator.")
            return

        category_id_str = content[len('!allowcategory '):].strip()
        try:
            category_id = int(category_id_str)
            category = client.get_channel(category_id)
            if category and isinstance(category, discord.CategoryChannel):
                count = 0
                for channel in category.channels:
                    if channel.id not in ALLOWED_INVITE_CHANNELS:
                        ALLOWED_INVITE_CHANNELS.append(channel.id)
                        count += 1
                await message.channel.send(f'Berhasil mengizinkan {count} channel di dalam kategori `{category.name}` untuk mengirim link undangan Discord.')
            else:
                await message.channel.send(f'ID kategori tidak valid atau tidak ditemukan.')
        except ValueError:
            await message.channel.send("ID kategori tidak valid. Pastikan kamu memasukkan angka.")

    elif content.startswith('!unallowcategory'):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("Maaf, perintah ini hanya bisa digunakan oleh administrator.")
            return

        category_id_str = content[len('!unallowcategory '):].strip()
        try:
            category_id = int(category_id_str)
            category = client.get_channel(category_id)
            if category and isinstance(category, discord.CategoryChannel):
                count = 0
                for channel in category.channels:
                    if channel.id in ALLOWED_INVITE_CHANNELS:
                        ALLOWED_INVITE_CHANNELS.remove(channel.id)
                        count += 1
                await message.channel.send(f'Berhasil menghapus izin {count} channel di dalam kategori `{category.name}`.')
            else:
                await message.channel.send(f'ID kategori tidak valid atau tidak ditemukan.')
        except ValueError:
            await message.channel.send("ID kategori tidak valid. Pastikan kamu memasukkan angka.")

    elif content.startswith('!v-join'):
        if message.author.voice and message.author.voice.channel:
            channel = message.author.voice.channel
            if voice_client is None:
                voice_client = await channel.connect()
                embed = discord.Embed(description=f'Berhasil bergabung ke {channel.name}', color=0x00ff00)
                await message.channel.send(embed=embed)
            else:
                embed = discord.Embed(description='Bot sudah berada di channel lain.', color=0xff0000)
                await message.channel.send(embed=embed)
        else:
            embed = discord.Embed(description='Kamu harus berada di voice channel untuk memanggil bot.', color=0xff0000)
            await message.channel.send(embed=embed)
    
    elif content.startswith('!v-play'):
        if voice_client and voice_client.is_connected():
            query = content[len('!v-play '):].strip()
            if not query:
                embed = discord.Embed(description='Tolong berikan URL atau nama lagu setelah perintah `!v-play`', color=0xff0000)
                await message.channel.send(embed=embed)
                return
            
            try:
                async with message.channel.typing():
                    with YoutubeDL(YTDL_OPTS_PLAY) as ydl:
                        if "http" not in query:
                            info = ydl.extract_info(f"ytsearch:{query}", download=False)
                            if 'entries' in info and info['entries']:
                                url = info['entries'][0]['url']
                                title = info['entries'][0]['title']
                            else:
                                await message.channel.send('Tidak ada hasil yang ditemukan.')
                                return
                        else:
                            info = ydl.extract_info(query, download=False)
                            url = info['url']
                            title = info['title']
                
                voice_client.stop()
                voice_client.play(discord.FFmpegPCMAudio(url, options='-vn'))
                embed = discord.Embed(description=f'Memutar lagu: **{title}**', color=0x00ff00)
                await message.channel.send(embed=embed)
            except Exception as e:
                embed = discord.Embed(description=f"Terjadi kesalahan saat memproses video: {e}", color=0xff0000)
                await message.channel.send(embed=embed)
                return
    
    elif content.startswith('!v-stop'):
        if voice_client and voice_client.is_playing():
            voice_client.stop()
            embed = discord.Embed(description='Pemutaran dihentikan.', color=0xff0000)
            await message.channel.send(embed=embed)
    
    elif content.startswith('!v-leave'):
        if voice_client and voice_client.is_connected():
            await voice_client.disconnect()
            voice_client = None
            embed = discord.Embed(description='Bot telah keluar dari voice channel.', color=0xff0000)
            await message.channel.send(embed=embed)

    elif content.startswith('!v-download-audio'):
        url = content[len('!v-download-audio '):].strip()
        if not url:
            await message.channel.send('Tolong berikan URL setelah perintah `!v-download-audio`')
            return

        await message.channel.send("Mendeteksi URL, mulai mengunduh audio...")
        downloaded_file = None
        try:
            output_template = f"temp_audio.%(ext)s"
            
            command = [
                'yt-dlp',
                '-x',  # Ekstrak audio saja
                '--audio-format', 'mp3',
                '--no-mtime', '--no-warnings', '--output', output_template,
                '--no-check-certificate',
                url
            ]
            
            subprocess.run(command, capture_output=True, text=True, check=True)
            
            for file in glob.glob("temp_audio.*"):
                if os.path.exists(file):
                    downloaded_file = file
                    break
            
            if downloaded_file:
                await message.channel.send(file=discord.File(downloaded_file))
            else:
                await message.channel.send("Gagal menemukan file audio yang diunduh.")
        except subprocess.CalledProcessError as e:
            # Perbaikan di sini: memberitahu pengguna mengapa unduhan gagal
            await message.channel.send(f"Gagal mengunduh audio. Kemungkinan video tidak tersedia atau dibatasi.\nError: {e.stderr}")
        except Exception as e:
            await message.channel.send(f"Terjadi kesalahan: {e}")
        finally:
            if downloaded_file and os.path.exists(downloaded_file):
                os.remove(downloaded_file)

    elif content.startswith('!game-kuis'):
        question, answer = random.choice(list(QUIZ_QUESTIONS.items()))
        embed = discord.Embed(title="  Permainan Kuis!", description=f'**{question}**\nJawab dalam 30 detik!', color=0x00ff00)
        await message.channel.send(embed=embed)
        
        def check(m):
            return m.author == message.author and m.channel == message.channel
        
        try:
            response_msg = await client.wait_for('message', timeout=30.0, check=check)
            if response_msg.content.lower() == answer:
                embed = discord.Embed(description=f'Benar, {message.author.mention}! Jawabannya adalah `{answer}`.', color=0x00ff00)
                await message.channel.send(embed=embed)
            else:
                embed = discord.Embed(description=f'Salah, {message.author.mention}. Jawabannya adalah `{answer}`.', color=0xff0000)
                await message.channel.send(embed=embed)
        except asyncio.TimeoutError:
            embed = discord.Embed(description=f'Waktu habis! Jawabannya adalah `{answer}`.', color=0xff0000)
            await message.channel.send(embed=embed)

    elif ('youtube.com' in message.content or 'tiktok.com' in message.content) and not message.content.startswith('!v-play'):
        url = message.content.split(' ')[0]
        await message.channel.send("Mendeteksi URL video, mulai mengunduh...")
        try:
            output_template = f"temp_video.%(ext)s"
            downloaded_file = None
            
            command = [
                'yt-dlp',
                '-f', 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]',
                '--no-mtime', '--no-warnings', '--output', output_template,
                '--no-check-certificate', '--merge-output-format', 'mp4',
                url
            ]
            
            subprocess.run(command, capture_output=True, text=True, check=True)
            
            for file in glob.glob("temp_video.*"):
                if os.path.exists(file):
                    downloaded_file = file
                    break
            
            if downloaded_file:
                await message.channel.send(file=discord.File(downloaded_file))
            else:
                await message.channel.send("Gagal menemukan file video yang diunduh.")
        except subprocess.CalledProcessError as e:
            await message.channel.send(f"Gagal mengunduh:\n{e.stderr}")
        except Exception as e:
            await message.channel.send(f"Terjadi kesalahan: {e}")
        finally:
            if downloaded_file and os.path.exists(downloaded_file):
                os.remove(downloaded_file)

    elif client.user.mentioned_in(message):
        prompt = message.content.replace(f'<@{client.user.id}>', '').strip()
        if not prompt:
            await message.channel.send("Ya, ada yang bisa saya bantu?")
            return
        try:
            async with message.channel.typing():
                response = model.generate_content(prompt)
                await message.channel.send(response.text)
        except Exception as e:
            await message.channel.send(f"Terjadi kesalahan: {e}")
            print(f'Terjadi kesalahan: {e}')

client.run(DISCORD_TOKEN)

