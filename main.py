from discord.ui import Button, View
from dotenv import load_dotenv
from keep_alive import keep_alive
import discord
from discord.ext import commands
import os
import requests
import threading
import time

# Запускаем веб-сервер для поддержания активности

def ping_self():
    while True:
        try:
            requests.get("https://f60cd695-a93a-4147-a2ca-c469e9bf0187-00-25n9e4h193tsb.picard.replit.dev/")
            print("✅ Самопинг отправлен")
        except:
            print("❌ Ошибка самопинга")
        time.sleep(300)  # Каждые 5 минут

# Запускаем в отдельном потоке
threading.Thread(target=ping_self, daemon=True).start()

keep_alive()

load_dotenv()

intents = discord.Intents.default()
intents.members = True
intents.voice_states = True
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

# Словарь для хранения созданных комнат
user_rooms = {}
# Словарь для хранения сообщений с кнопками
control_messages = {}


class PrivateRoom:
    def __init__(self, owner, voice_channel, text_channel):
        self.owner = owner
        self.voice_channel = voice_channel
        self.text_channel = text_channel
        self.members = set()
        self.is_locked = False
        self.is_hidden = False


class RoomControlView(View):
    def __init__(self, room):
        super().__init__(timeout=None)
        self.room = room

    @discord.ui.button(label="🔒 Заблокировать", style=discord.ButtonStyle.gray, custom_id="lock")
    async def lock_button(self, interaction: discord.Interaction, button: Button):
        room = user_rooms.get(self.room.voice_channel.id)
        if not room or room.owner != interaction.user:
            await interaction.response.send_message("❌ Вы не являетесь владельцем этой комнаты!", ephemeral=True)
            return

        guild = interaction.guild
        await room.voice_channel.set_permissions(guild.default_role, connect=False)
        await room.text_channel.set_permissions(guild.default_role, read_messages=False)

        room.is_locked = True
        await room.voice_channel.edit(name=f"🔒 {room.voice_channel.name.replace('🔒', '').replace('🔓', '').strip()}")

        embed = discord.Embed(
            title="🔒 Комната закрыта",
            description="Теперь только добавленные участники могут заходить в комнату!",
            color=0xff9900
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await update_control_message(room)

    @discord.ui.button(label="🔓 Открыть", style=discord.ButtonStyle.gray, custom_id="unlock")
    async def unlock_button(self, interaction: discord.Interaction, button: Button):
        room = user_rooms.get(self.room.voice_channel.id)
        if not room or room.owner != interaction.user:
            await interaction.response.send_message("❌ Вы не являетесь владельцем этой комнаты!", ephemeral=True)
            return

        guild = interaction.guild
        await room.voice_channel.set_permissions(guild.default_role, connect=True)
        await room.text_channel.set_permissions(guild.default_role, read_messages=True)

        room.is_locked = False
        room.is_hidden = False
        await room.voice_channel.edit(name=f"🔓 {room.voice_channel.name.replace('🔒', '').replace('🔓', '').strip()}")

        embed = discord.Embed(
            title="🔓 Комната открыта",
            description="Теперь все участники сервера могут заходить в комнату!",
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await update_control_message(room)

    @discord.ui.button(label="👻 Скрыть", style=discord.ButtonStyle.gray, custom_id="hide")
    async def hide_button(self, interaction: discord.Interaction, button: Button):
        room = user_rooms.get(self.room.voice_channel.id)
        if not room or room.owner != interaction.user:
            await interaction.response.send_message("❌ Вы не являетесь владельцем этой комнаты!", ephemeral=True)
            return

        guild = interaction.guild
        await room.voice_channel.set_permissions(guild.default_role, view_channel=False)
        await room.text_channel.set_permissions(guild.default_role, view_channel=False)

        for member in room.members:
            await room.voice_channel.set_permissions(member, view_channel=True)
            await room.text_channel.set_permissions(member, view_channel=True)

        room.is_hidden = True

        embed = discord.Embed(
            title="👻 Комната скрыта",
            description="Теперь комнату видят только добавленные участники!",
            color=0x666666
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await update_control_message(room)

    @discord.ui.button(label="👀 Показать", style=discord.ButtonStyle.gray, custom_id="unhide")
    async def unhide_button(self, interaction: discord.Interaction, button: Button):
        room = user_rooms.get(self.room.voice_channel.id)
        if not room or room.owner != interaction.user:
            await interaction.response.send_message("❌ Вы не являетесь владельцем этой комнаты!", ephemeral=True)
            return

        guild = interaction.guild
        await room.voice_channel.set_permissions(guild.default_role, view_channel=True)
        await room.text_channel.set_permissions(guild.default_role, view_channel=True)

        room.is_hidden = False

        embed = discord.Embed(
            title="👀 Комната видима",
            description="Теперь комнату видят все участники сервера!",
            color=0x00ff00
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        await update_control_message(room)

    @discord.ui.button(label="ℹ️ Инфо", style=discord.ButtonStyle.blurple, custom_id="info")
    async def info_button(self, interaction: discord.Interaction, button: Button):
        room = user_rooms.get(self.room.voice_channel.id)
        if not room:
            await interaction.response.send_message("❌ Комната не найдена!", ephemeral=True)
            return

        status_emoji = "🔒" if room.is_locked else "🔓"
        visibility_emoji = "👻" if room.is_hidden else "👀"

        embed = discord.Embed(
            title="ℹ️ Информация о комнате",
            color=0x0099ff
        )
        embed.add_field(name="Владелец", value=room.owner.mention, inline=True)
        embed.add_field(name="Статус", value=f"{status_emoji} {'Закрыта' if room.is_locked else 'Открыта'}",
                        inline=True)
        embed.add_field(name="Видимость", value=f"{visibility_emoji} {'Скрыта' if room.is_hidden else 'Видима'}",
                        inline=True)
        embed.add_field(name="Участников", value=f"👥 {len(room.voice_channel.members)}/{room.voice_channel.user_limit}",
                        inline=True)
        embed.add_field(name="Голосовой канал", value=room.voice_channel.mention, inline=True)
        embed.add_field(name="Текстовый канал", value=room.text_channel.mention, inline=True)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🛠 Настройки", style=discord.ButtonStyle.green, custom_id="settings")
    async def settings_button(self, interaction: discord.Interaction, button: Button):
        embed = discord.Embed(
            title="🛠 Управление комнатой",
            description="Используйте кнопки выше или команды ниже для настройки:",
            color=0x0099ff
        )

        embed.add_field(
            name="🔐 Управление доступом",
            value="`!lock` `!unlock` `!hide` `!unhide`",
            inline=False
        )

        embed.add_field(
            name="👥 Управление участниками",
            value="`!add @user` - добавить\n`!remove @user` - удалить\n`!limit число` - лимит",
            inline=True
        )

        embed.add_field(
            name="🎨 Настройки",
            value="`!rename название` - переименовать\n`!roominfo` - информация",
            inline=True
        )

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def update_control_message(room):
    """Обновляет сообщение с кнопками управления"""
    if room.text_channel.id in control_messages:
        try:
            message = control_messages[room.text_channel.id]
            status_emoji = "🔒" if room.is_locked else "🔓"
            visibility_emoji = "👻" if room.is_hidden else "👀"

            embed = discord.Embed(
                title="🎮 Панель управления комнатой",
                description=f"**Владелец:** {room.owner.mention}\n**Статус:** {status_emoji} {'Закрыта' if room.is_locked else 'Открыта'}\n**Видимость:** {visibility_emoji} {'Скрыта' if room.is_hidden else 'Видима'}",
                color=0x00ff00
            )

            await message.edit(embed=embed, view=RoomControlView(room))
        except:
            pass


async def send_control_panel(room):
    """Отправляет панель управления с кнопками"""
    status_emoji = "🔒" if room.is_locked else "🔓"
    visibility_emoji = "👻" if room.is_hidden else "👀"

    embed = discord.Embed(
        title="🎮 Панель управления комнатой",
        description=f"**Владелец:** {room.owner.mention}\n**Статус:** {status_emoji} {'Закрыта' if room.is_locked else 'Открыта'}\n**Видимость:** {visibility_emoji} {'Скрыта' if room.is_hidden else 'Видима'}\n\n**Используйте кнопки для управления:**",
        color=0x00ff00
    )

    view = RoomControlView(room)
    message = await room.text_channel.send(embed=embed, view=view)
    control_messages[room.text_channel.id] = message


@bot.event
async def on_ready():
    print(f'✅ Бот {bot.user.name} успешно запущен!')
    print(f'🔗 ID бота: {bot.user.id}')
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching,
        name="🎮 создание персональных комнат"
    ))


@bot.event
async def on_voice_state_update(member, before, after):
    # Если пользователь зашел в канал-триггер
    if after.channel and after.channel.name == "🎮 Создать комнату 🎮":
        await create_private_room(member, after.channel)

    # Если пользователь вышел из своей комнаты
    if before.channel and before.channel.id in user_rooms:
        room = user_rooms[before.channel.id]
        room.members.discard(member)

        # Проверяем, пустая ли комната
        if len(before.channel.members) == 0:
            await delete_private_room(before.channel.id)


async def create_private_room(member, trigger_channel):
    guild = trigger_channel.guild

    # Создаем категорию для приватных комнат (если её нет)
    category = discord.utils.get(guild.categories, name="🔐 Персональные комнаты 🔐")
    if not category:
        category = await guild.create_category_channel("🔐 Персональные комнаты 🔐")

    # Создаем голосовой канал (по умолчанию открытый)
    voice_channel = await guild.create_voice_channel(
        f"Комната {member.display_name}",
        category=category,
        user_limit=10
    )

    # Создаем текстовый канал
    text_channel = await guild.create_text_channel(
        f"{member.display_name}",
        category=category
    )

    # Устанавливаем права доступа (по умолчанию открыто для всех)
    await voice_channel.set_permissions(member, connect=True, manage_channels=True)
    await text_channel.set_permissions(member, read_messages=True, send_messages=True, manage_messages=True)

    # По умолчанию разрешаем доступ всем
    await voice_channel.set_permissions(guild.default_role, connect=True)
    await text_channel.set_permissions(guild.default_role, read_messages=True)

    # Перемещаем пользователя в созданную комнату
    await member.move_to(voice_channel)

    # Сохраняем информацию о комнате
    room = PrivateRoom(member, voice_channel, text_channel)
    room.members.add(member)
    user_rooms[voice_channel.id] = room

    # Отправляем приветственное сообщение
    welcome_embed = discord.Embed(
        title="🎉 Ваша персональная комната создана!",
        description=f"**Владелец:** {member.mention}\n**Статус:** 🔓 Открыта\n\n**Доступные команды и кнопки:**",
        color=0x00ff00
    )
    welcome_embed.add_field(name="🔐 Управление доступом", value="Кнопки ниже или `!lock`/`!unlock`/`!hide`/`!unhide`",
                            inline=False)
    welcome_embed.add_field(name="👥 Участники", value="`!add @user` `!remove @user` `!limit число`", inline=True)
    welcome_embed.add_field(name="🎨 Настройки", value="`!rename название` `!roominfo` `!settings`", inline=True)

    await text_channel.send(embed=welcome_embed)

    # Отправляем панель управления с кнопками
    await send_control_panel(room)


async def delete_private_room(channel_id):
    if channel_id in user_rooms:
        room = user_rooms[channel_id]

        try:
            # Удаляем каналы
            await room.voice_channel.delete()
            await room.text_channel.delete()
        except:
            pass

        # Удаляем из словарей
        if room.text_channel.id in control_messages:
            del control_messages[room.text_channel.id]
        del user_rooms[channel_id]


# Команды для управления комнатой (оставляем для удобства)
@bot.command()
async def add(ctx, member: discord.Member):
    """Добавить участника в комнату"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    await room.voice_channel.set_permissions(member, connect=True)
    await room.text_channel.set_permissions(member, read_messages=True, send_messages=True)
    room.members.add(member)

    embed = discord.Embed(
        title="✅ Участник добавлен",
        description=f"{member.mention} теперь имеет доступ к вашей комнате!",
        color=0x00ff00
    )
    await ctx.send(embed=embed)


@bot.command()
async def remove(ctx, member: discord.Member):
    """Удалить участника из комнаты"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    await room.voice_channel.set_permissions(member, connect=False)
    await room.text_channel.set_permissions(member, read_messages=False)
    room.members.discard(member)

    embed = discord.Embed(
        title="❌ Участник удален",
        description=f"{member.mention} больше не имеет доступа к вашей комнате!",
        color=0xff0000
    )
    await ctx.send(embed=embed)


@bot.command()
async def rename(ctx, *, new_name):
    """Переименовать комнату"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    await room.voice_channel.edit(name=f"{new_name}")
    await room.text_channel.edit(name=f"{new_name}")

    embed = discord.Embed(
        title="✏️ Комната переименована",
        description=f"Новое название: **{new_name}**",
        color=0x0099ff
    )
    await ctx.send(embed=embed)


@bot.command()
async def limit(ctx, limit: int):
    """Установить лимит пользователей"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    await room.voice_channel.edit(user_limit=limit)

    embed = discord.Embed(
        title="👥 Лимит установлен",
        description=f"Максимальное количество участников: **{limit}**",
        color=0x0099ff
    )
    await ctx.send(embed=embed)


@bot.command()
async def lock(ctx):
    """Закрыть комнату"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    guild = ctx.guild
    await room.voice_channel.set_permissions(guild.default_role, connect=False)
    await room.text_channel.set_permissions(guild.default_role, read_messages=False)
    room.is_locked = True
    await room.voice_channel.edit(name=f"🔒 {room.voice_channel.name.replace('🔒', '').replace('🔓', '').strip()}")

    embed = discord.Embed(
        title="🔒 Комната закрыта",
        description="Теперь только добавленные участники могут заходить в комнату!",
        color=0xff9900
    )
    await ctx.send(embed=embed)
    await update_control_message(room)


@bot.command()
async def unlock(ctx):
    """Открыть комнату"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    guild = ctx.guild
    await room.voice_channel.set_permissions(guild.default_role, connect=True)
    await room.text_channel.set_permissions(guild.default_role, read_messages=True)
    room.is_locked = False
    room.is_hidden = False
    await room.voice_channel.edit(name=f"🔓 {room.voice_channel.name.replace('🔒', '').replace('🔓', '').strip()}")

    embed = discord.Embed(
        title="🔓 Комната открыта",
        description="Теперь все участники сервера могут заходить в комнату!",
        color=0x00ff00
    )
    await ctx.send(embed=embed)
    await update_control_message(room)


@bot.command()
async def hide(ctx):
    """Скрыть комнату"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    guild = ctx.guild
    await room.voice_channel.set_permissions(guild.default_role, view_channel=False)
    await room.text_channel.set_permissions(guild.default_role, view_channel=False)
    room.is_hidden = True

    embed = discord.Embed(
        title="👻 Комната скрыта",
        description="Теперь комнату видят только добавленные участники!",
        color=0x666666
    )
    await ctx.send(embed=embed)
    await update_control_message(room)


@bot.command()
async def unhide(ctx):
    """Показать комнату"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room or room.owner != ctx.author:
        await ctx.send("❌ Вы не являетесь владельцем этой комнаты!")
        return

    guild = ctx.guild
    await room.voice_channel.set_permissions(guild.default_role, view_channel=True)
    await room.text_channel.set_permissions(guild.default_role, view_channel=True)
    room.is_hidden = False

    embed = discord.Embed(
        title="👀 Комната видима",
        description="Теперь комнату видят все участники сервера!",
        color=0x00ff00
    )
    await ctx.send(embed=embed)
    await update_control_message(room)


@bot.command()
async def roominfo(ctx):
    """Информация о комнате"""
    room = None
    for room_data in user_rooms.values():
        if ctx.author.voice and room_data.voice_channel.id == ctx.author.voice.channel.id:
            room = room_data
            break

    if not room:
        await ctx.send("❌ Вы не находитесь в персональной комнате!")
        return

    status_emoji = "🔒" if room.is_locked else "🔓"
    visibility_emoji = "👻" if room.is_hidden else "👀"

    embed = discord.Embed(
        title="ℹ️ Информация о комнате",
        color=0x0099ff
    )
    embed.add_field(name="Владелец", value=room.owner.mention, inline=True)
    embed.add_field(name="Статус", value=f"{status_emoji} {'Закрыта' if room.is_locked else 'Открыта'}", inline=True)
    embed.add_field(name="Видимость", value=f"{visibility_emoji} {'Скрыта' if room.is_hidden else 'Видима'}",
                    inline=True)
    embed.add_field(name="Участников", value=f"👥 {len(room.voice_channel.members)}/{room.voice_channel.user_limit}",
                    inline=True)
    embed.add_field(name="Голосовой канал", value=room.voice_channel.mention, inline=True)
    embed.add_field(name="Текстовый канал", value=room.text_channel.mention, inline=True)

    await ctx.send(embed=embed)


@bot.command()
async def settings(ctx):
    """Панель управления комнатой"""
    embed = discord.Embed(
        title="🛠 Управление комнатой",
        description="Используйте кнопки в панели управления или команды ниже:",
        color=0x0099ff
    )

    embed.add_field(
        name="🔐 Управление доступом",
        value="`!lock` `!unlock` `!hide` `!unhide`",
        inline=False
    )

    embed.add_field(
        name="👥 Управление участниками",
        value="`!add @user` - добавить\n`!remove @user` - удалить\n`!limit число` - лимит",
        inline=True
    )

    embed.add_field(
        name="🎨 Настройки",
        value="`!rename название` - переименовать\n`!roominfo` - информация",
        inline=True
    )

    await ctx.send(embed=embed)


@bot.command()
async def setup(ctx):
    """Команда для настройки сервера"""
    trigger_channel = await ctx.guild.create_voice_channel("🎮 Создать комнату 🎮")

    embed = discord.Embed(
        title="⚙️ Настройка завершена!",
        description="Бот готов к работе. Создан канал для создания комнат:",
        color=0x0099ff
    )
    embed.add_field(
        name="🎮 Как использовать:",
        value="1. Зайдите в голосовой канал '🎮 Создать комнату 🎮'\n2. Бот автоматически создаст вашу персональную комнату\n3. Используйте кнопки управления или команды",
        inline=False
    )
    embed.add_field(
        name="📚 Основные команды:",
        value="`!lock` `!unlock` `!hide` `!add` `!remove` `!rename` `!limit` `!roominfo` `!settings`",
        inline=False
    )

    await ctx.send(embed=embed)


# Запуск бота
if __name__ == "__main__":
    token = os.getenv('DISCORD_TOKEN')
    if not token:
        print("❌ Ошибка: Токен бота не найден! Проверьте файл .env")
    else:
        bot.run(token)