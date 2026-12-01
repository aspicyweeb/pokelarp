"""Pokelarp — a Gen 1 Discord catch bot.

    DISCORD_TOKEN=... DATA_PATH=/data/pokelarp_data.json python bot.py

Turn on the Message Content intent in the Discord developer portal or `catch`
and the other prefix commands never fire.
"""
import os
import random
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

import discord
from discord.ext import commands, tasks

import cogs as storage
from cogs import (
    EVO_MAP,
    SHINY_CHANCE,
    STARTERS,
    STONE_EVOLUTIONS,
    apply_evolution,
    apply_shiny_charm,
    find_owned,
    get_sprite,
    get_weighted_pokemon,
    grant_catch,
    new_mon,
    note_dex,
    remember_species_level,
    add_xp,
    get_grinder,
)

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None, case_insensitive=True)

_missing_channels = set()
_booted = False


async def announce_spawn(channel, spawn):
    name = spawn["name"]
    shiny = spawn.get("shiny", False)
    title = f"✨ A wild shiny {name} appeared!" if shiny else f"A wild {name} appeared!"
    embed = discord.Embed(
        title=title,
        description="Type **catch** to catch it!",
        color=0xFFD700 if shiny else 0xFF69B4,
    )
    embed.set_image(url=spawn["sprite"])
    dex = spawn.get("dex", 1)
    gen = "Gen 2" if dex >= 152 else "Gen 1"
    embed.set_footer(text=f"Pokelarp • {gen}" + (" • SHINY" if shiny else ""))
    message = await channel.send(embed=embed)
    spawn["message_id"] = message.id
    storage.save()
    return message


def is_admin(ctx):
    if ctx.guild is None:
        return False
    perms = getattr(ctx.author, "guild_permissions", None)
    return bool(perms and perms.administrator)


async def visible_channel(channel_id):
    channel = bot.get_channel(channel_id)
    if channel is not None:
        _missing_channels.discard(channel_id)
        return channel
    try:
        channel = await bot.fetch_channel(channel_id)
    except (discord.HTTPException, discord.InvalidData):
        channel = None
    if channel is None:
        if channel_id not in _missing_channels:
            print(f"Spawn channel {channel_id} is not visible to the bot. Check the id and permissions.")
            _missing_channels.add(channel_id)
        return None
    _missing_channels.discard(channel_id)
    return channel


async def spawn_message_exists(channel, spawn):
    message_id = spawn.get("message_id")
    if not message_id:
        return False
    try:
        await channel.fetch_message(int(message_id))
        return True
    except discord.NotFound:
        return False
    except (discord.HTTPException, TypeError, ValueError):
        # Can't tell. Don't post a duplicate on every restart.
        return True


def create_spawn(channel_id, now=None):
    now = now or datetime.now(timezone.utc)
    dex, name = get_weighted_pokemon()
    shiny = random.random() < SHINY_CHANCE
    spawn = {
        "name": name,
        "dex": dex,
        "sprite": get_sprite(dex, shiny),
        "shiny": shiny,
        "spawned_at": now.isoformat(),
        "channel_id": channel_id,
    }
    storage.data.setdefault("spawns", {})[str(channel_id)] = spawn
    rates = storage.spawn_channel_map().get(channel_id)
    if rates:
        wait = random.randint(rates["min"], rates["max"])
        storage.schedule_next_spawn(channel_id, now + timedelta(minutes=wait))
    storage.save()
    return spawn


async def load_cogs():
    cog_dir = Path(__file__).resolve().parent / "cogs"
    for filename in sorted(os.listdir(cog_dir)):
        if filename.endswith(".py") and filename != "__init__.py":
            ext = f"cogs.{filename[:-3]}"
            if ext in bot.extensions:
                continue
            try:
                await bot.load_extension(ext)
                print(f"Loaded cog: {filename}")
            except Exception as exc:
                print(f"Failed to load {filename}: {exc}")


@bot.event
async def on_ready():
    global _booted
    print(f"Pokelarp is online as {bot.user}")
    print(f"Saving data to {storage.DATA_PATH}")
    await load_cogs()
    if not _booted:
        _booted = True
        try:
            synced = await bot.tree.sync()
            print(f"Synced {len(synced)} slash commands")
        except Exception as exc:
            print(f"Failed to sync slash commands: {exc}")
        for channel_id, spawn in list(storage.data.get("spawns", {}).items()):
            channel = await visible_channel(int(channel_id))
            if channel is None:
                continue
            try:
                if await spawn_message_exists(channel, spawn):
                    continue
                await announce_spawn(channel, spawn)
            except discord.HTTPException as exc:
                print(f"Could not reannounce spawn in {channel_id}: {exc}")
    if not spawn_loop.is_running():
        spawn_loop.start()


@tasks.loop(minutes=1)
async def spawn_loop():
    try:
        await spawn_due_channels()
    except Exception:
        traceback.print_exc()


async def spawn_due_channels():
    now = datetime.now(timezone.utc)
    spawns = storage.data.setdefault("spawns", {})
    for channel_id, _rates in storage.spawn_channel_map().items():
        if str(channel_id) in spawns:
            continue
        nxt = storage.next_spawn_at(channel_id)
        if nxt is not None and now < nxt:
            continue
        channel = await visible_channel(channel_id)
        if channel is None:
            continue
        spawn = create_spawn(channel_id, now)
        try:
            await announce_spawn(channel, spawn)
        except discord.HTTPException as exc:
            print(f"Failed to announce in {channel_id}: {exc}")
            spawns.pop(str(channel_id), None)
            storage.data.get("next_spawn", {}).pop(str(channel_id), None)
            storage.save()


async def handle_catch(channel, author, spawn_channel_id, spawn):
    user = storage.ensure_user(author.id)
    if not user.get("has_starter", False) and user.get("catches_without_starter", 0) >= 2:
        await channel.send(
            f"**{author.display_name}**, you need to pick a starter first!\n"
            "Use `!starter` to choose Bulbasaur, Charmander, or Squirtle before catching more."
        )
        return

    name = spawn["name"]
    dex = spawn["dex"]
    shiny = apply_shiny_charm(user, bool(spawn.get("shiny", False)))

    spawned_at = storage.parse_dt(spawn.get("spawned_at", datetime.now(timezone.utc).isoformat()))
    catch_time = datetime.now(timezone.utc)
    seconds = max(0, (catch_time - spawned_at).total_seconds())
    mins = int(seconds // 60)
    secs = round(seconds % 60, 1)

    storage.data.get("spawns", {}).pop(str(spawn_channel_id), None)
    _, coins = grant_catch(user, name, dex, shiny)

    # Bonus XP to grinder on catch
    grinder = storage.get_grinder(user)
    if grinder:
        leveled, evolved = storage.add_xp(user, grinder, random.randint(15, 30))
        if evolved:
            embed = discord.Embed(
                description=f"**{author.display_name}**’s **{grinder['name']}** is evolving into **{evolved}**!",
                color=0xFFD700
            )
            embed.set_image(url=storage.get_sprite(storage.NAME_TO_DEX[evolved]))
            await channel.send(embed=embed)

    storage.set_late_catch(spawn_channel_id, {"name": name, "dex": dex, "shiny": shiny}, catch_time)
    storage.save()

    count = sum(1 for p in user["pokemon"] if p["name"] == name)
    shiny_text = "✨ **SHINY** " if shiny else ""
    time_text = f"{mins} minute{'s' if mins != 1 else ''} {secs} seconds" if mins else f"{secs} seconds"
    desc = (
        f"**{author.display_name}** caught {shiny_text}**{name}**!!!!1!\n"
        f"You now have **{count}** of that type!!!\n"
        f"this cutie was caught in {time_text}!!!!\n"
        f"+{coins} coins"
    )
    if not user.get("has_starter", False):
        remaining = 2 - user["catches_without_starter"]
        if remaining > 0:
            word = "catch" if remaining == 1 else "catches"
            desc += f"\n\nYou still need to pick a starter with `!starter` ({remaining} free {word} left)."
        else:
            desc += "\n\nThat's your last free catch! Use `!starter` before you can catch more."

    embed = discord.Embed(description=desc, color=0xFFD700 if shiny else 0xFF69B4)
    embed.set_thumbnail(url=get_sprite(dex, shiny))
    await channel.send(embed=embed)


def spawn_lookup_ids(channel):
    ids = [channel.id]
    parent_id = getattr(channel, "parent_id", None)
    if parent_id:
        ids.append(parent_id)
    return ids


async def reply_catch(channel, author):
    try:
        spawns = storage.data.get("spawns", {})
        spawn = None
        spawn_channel_id = None
        for channel_id in spawn_lookup_ids(channel):
            spawn = spawns.get(str(channel_id))
            if spawn:
                spawn_channel_id = channel_id
                break
        if not spawn:
            await channel.send("Nothing wild is up in this channel.")
            return
        await handle_catch(channel, author, spawn_channel_id, spawn)
    except Exception:
        traceback.print_exc()
        await channel.send("Catch failed. Try again.")


@bot.command(name="catch")
async def catch_cmd(ctx):
    await reply_catch(ctx.channel, ctx.author)


@bot.event
async def on_message(message):
    if message.author.bot:
        return
    content = message.content.lower().strip()
    if content == "catch":
        await reply_catch(message.channel, message.author)
        return

    # Grind XP from any non-command message (5s cooldown)
    if not content.startswith("!"):
        user = storage.ensure_user(message.author.id)
        grinder = storage.get_grinder(user)
        if grinder:
            now = time.time()
            last = user.get("last_grind", 0)
            if now - last >= 5:
                xp = random.randint(2, 5)
                leveled, evolved = storage.add_xp(user, grinder, xp)
                user["last_grind"] = now
                storage.save()
                if evolved:
                    embed = discord.Embed(
                        description=f"**{message.author.display_name}**’s **{grinder['name']}** is evolving into **{evolved}**!",
                        color=0xFFD700
                    )
                    embed.set_image(url=storage.get_sprite(storage.NAME_TO_DEX[evolved]))
                    await message.channel.send(embed=embed)

    await bot.process_commands(message)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("You don't have permission to do that.")
        return
    if isinstance(error, commands.MemberNotFound):
        await ctx.send("Couldn't find that member. Mention them.")
        return
    if isinstance(error, commands.UserInputError):
        await ctx.send("Couldn't read that. Check `/commands` for the usage.")
        return
    if isinstance(error, commands.CommandInvokeError):
        error = error.original
    traceback.print_exception(type(error), error, error.__traceback__)
    await ctx.send("Something broke on that command. Try again in a second.")


@bot.command()
async def starter(ctx):
    user = storage.ensure_user(ctx.author.id)
    if user.get("has_starter", False):
        await ctx.send("You already picked a starter!")
        return
    if user.get("picking_starter"):
        await ctx.send("You're already picking a starter in this channel.")
        return

    user["picking_starter"] = True
    try:
        storage.save()
        embed = discord.Embed(
            title="Choose your starter!",
            description="Reply with **1**, **2**, or **3**",
            color=0xFF69B4,
        )
        embed.add_field(name="1. Bulbasaur", value="🌱 Grass type", inline=False)
        embed.add_field(name="2. Charmander", value="🔥 Fire type", inline=False)
        embed.add_field(name="3. Squirtle", value="💧 Water type", inline=False)
        embed.set_footer(text="You can only pick once!")
        await ctx.send(embed=embed)

        def check(reply):
            return reply.author == ctx.author and reply.channel == ctx.channel and reply.content in ["1", "2", "3"]

        try:
            reply = await bot.wait_for("message", check=check, timeout=60)
        except TimeoutError:
            await ctx.send("Took too long! Try `!starter` again.")
            return

        if user.get("has_starter", False):
            await ctx.send("You already picked a starter!")
            return

        choice =