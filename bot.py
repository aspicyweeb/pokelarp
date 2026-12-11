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
_legendary_task_started = False

LEGENDARIES = ["Mew", "Mewtwo", "Articuno", "Zapdos", "Moltres", "Raikou", "Entei", "Suicune", "Lugia", "Ho-Oh", "Celebi"]


async def announce_spawn(channel, spawn):
    name = spawn["name"]
    shiny = spawn.get("shiny", False)
    legendary = spawn.get("legendary", False)
    test = spawn.get("test", False)

    if legendary:
        title = f"✨ A legendary {name} appeared!"
        if test:
            description = (
                "**TEST Legendary!**\n"
                "This is only a test. Catching it will **not** give you the Pokémon\n"
                "and will **not** use a Master Ball.\n"
                "Type **catch** to test."
            )
        else:
            description = (
                "**Weekly Legendary!**\n"
                "Only one person can catch this.\n"
                "You need a **Master Ball** (500 coins in the shop).\n"
                "Type **catch** if you have one."
            )
        color = 0xFFD700
    else:
        title = f"✨ A wild shiny {name} appeared!" if shiny else f"A wild {name} appeared!"
        description = "Type **catch** to catch it!"
        color = 0xFFD700 if shiny else 0xFF69B4

    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_image(url=spawn["sprite"])
    dex = spawn.get("dex", 1)
    gen = "Gen 2" if dex >= 152 else "Gen 1"
    footer = f"Pokelarp • {gen}"
    if shiny:
        footer += " • SHINY"
    if legendary:
        footer += " • LEGENDARY"
    if test:
        footer += " • TEST"
    embed.set_footer(text=footer)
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
    storage.record_spawn(name)
    rates = storage.spawn_channel_map().get(channel_id)
    if rates:
        wait = random.randint(rates["min"], rates["max"])
        storage.schedule_next_spawn(channel_id, now + timedelta(minutes=wait))
    storage.save()
    return spawn


def create_legendary_spawn(channel_id, now=None, test=False):
    now = now or datetime.now(timezone.utc)
    name = random.choice(LEGENDARIES)
    dex = storage.NAME_TO_DEX[name]
    spawn = {
        "name": name,
        "dex": dex,
        "sprite": storage.get_sprite(dex, False),
        "shiny": False,
        "spawned_at": now.isoformat(),
        "channel_id": channel_id,
        "legendary": True,
        "test": test,
    }
    storage.data.setdefault("spawns", {})[str(channel_id)] = spawn
    storage.record_spawn(name)
    storage.save()
    return spawn


def next_weekly_legendary_time():
    start = storage.data.get("legendary_start")
    if not start:
        return None
    start_dt = storage.parse_dt(start)
    now = datetime.now(timezone.utc)
    weeks = int((now - start_dt).total_seconds() // (7 * 24 * 3600))
    next_time = start_dt + timedelta(weeks=weeks + 1)
    if next_time <= now:
        next_time += timedelta(weeks=1)
    return next_time


async def run_weekly_legendary():
    channels = list(storage.spawn_channel_map().keys())
    if not channels:
        return
    channel_id = random.choice(channels)
    channel = await visible_channel(channel_id)
    if not channel:
        return
    if str(channel_id) in storage.data.get("spawns", {}):
        return
    spawn = create_legendary_spawn(channel_id, test=False)
    await announce_spawn(channel, spawn)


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
    global _booted, _legendary_task_started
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
    if not _legendary_task_started:
        _legendary_task_started = True
        legendary_loop.start()


@tasks.loop(minutes=1)
async def spawn_loop():
    try:
        await spawn_due_channels()
    except Exception:
        traceback.print_exc()


@tasks.loop(hours=1)
async def legendary_loop():
    try:
        nxt = next_weekly_legendary_time()
        if not nxt:
            return
        if datetime.now(timezone.utc) >= nxt:
            await run_weekly_legendary()
            storage.data["legendary_start"] = nxt.isoformat()
            storage.save()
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

    is_test = spawn.get("test", False)

    if spawn.get("legendary") and not is_test:
        if not user.get("inventory", {}).get("masterball", 0):
            await channel.send("You need a **Master Ball** to catch this legendary!")
            return
        user["inventory"]["masterball"] -= 1
        if user["inventory"]["masterball"] <= 0:
            user["inventory"].pop("masterball", None)

    name = spawn["name"]
    dex = spawn["dex"]
    shiny = apply_shiny_charm(user, bool(spawn.get("shiny", False)))

    spawned_at = storage.parse_dt(spawn.get("spawned_at", datetime.now(timezone.utc).isoformat()))
    catch_time = datetime.now(timezone.utc)
    seconds = max(0, (catch_time - spawned_at).total_seconds())
    mins = int(seconds // 60)
    secs = round(seconds % 60, 1)

    storage.data.get("spawns", {}).pop(str(spawn_channel_id), None)

    if is_test:
        storage.save()
        embed = discord.Embed(
            description=(
                f"**TEST CATCH** — **{author.display_name}** caught the test **{name}**!\n"
                "You did **not** keep this Pokémon and no Master Ball was used."
            ),
            color=0xAAAAAA,
        )
        embed.set_thumbnail(url=get_sprite(dex, shiny))
        await channel.send(embed=embed)
        return

    _, coins = grant_catch(user, name, dex, shiny)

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

        choice = STARTERS[reply.content]
        name = choice["name"]
        dex = choice["dex"]
        user["pokemon"].append(new_mon(name, dex, False, starter=True))
        remember_species_level(user, name, 1)
        note_dex(user, dex)
        user["has_starter"] = True
        storage.save()

        embed = discord.Embed(
            title=f"You chose {name}!",
            description=f"**{ctx.author.display_name}** got a level 1 **{name}** as their starter!",
            color=0xFF69B4,
        )
        embed.set_image(url=get_sprite(dex))
        await ctx.send(embed=embed)
    finally:
        if user.get("picking_starter"):
            user["picking_starter"] = False
            storage.save()


@bot.command()
async def spawn(ctx):
    if not is_admin(ctx):
        await ctx.send("Only admins can force a spawn.")
        return
    if str(ctx.channel.id) in storage.data.get("spawns", {}):
        await ctx.send("There's already a Pokémon spawned in this channel!")
        return
    created = create_spawn(ctx.channel.id)
    await announce_spawn(ctx.channel, created)


@bot.command()
async def legendary(ctx):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    if str(ctx.channel.id) in storage.data.get("spawns", {}):
        await ctx.send("There's already a Pokémon spawned in this channel!")
        return
    created = create_legendary_spawn(ctx.channel.id, test=True)
    await announce_spawn(ctx.channel, created)


@bot.command()
async def legendarystart(ctx):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    now = datetime.now(timezone.utc)
    storage.data["legendary_start"] = now.isoformat()
    storage.save()
    nxt = next_weekly_legendary_time()
    await ctx.send(
        f"Weekly legendary cycle started!\n"
        f"Next automatic legendary will spawn around `{nxt.strftime('%Y-%m-%d %H:%M UTC')}`."
    )


@bot.command()
async def balance(ctx):
    user = storage.data.get("users", {}).get(str(ctx.author.id), {})
    await ctx.send(f"You have **{user.get('coins', 0)}** coins.")


@bot.command()
async def give(ctx, amount: int = None, item: str = None):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    if amount is None:
        await ctx.send("Usage: `!give 500` or `!give 5 stone`")
        return
    if amount < 1:
        await ctx.send("Amount has to be at least 1.")
        return

    user = storage.ensure_user(ctx.author.id)
    if item:
        item = item.lower()
        user["inventory"][item] = user["inventory"].get(item, 0) + amount
        storage.save()
        await ctx.send(f"Gave yourself **{amount} {item}**(s).")
    else:
        user["coins"] += amount
        storage.save()
        await ctx.send(f"Gave yourself **{amount}** coins. Balance: {user['coins']}.")


@bot.command()
async def daily(ctx):
    user = storage.ensure_user(ctx.author.id)
    wait = storage.cooldown_remaining(user.get("last_daily"), 24)
    if wait is not None:
        await ctx.send(f"Already claimed. Try again in {storage.format_wait(wait)}.")
        return
    user["coins"] += 25
    user["last_daily"] = datetime.now(timezone.utc).isoformat()
    storage.save()
    await ctx.send(f"+25 coins! You now have **{user['coins']}**.")


@bot.command()
async def evolve(ctx, *, name: str = None):
    if not name:
        await ctx.send("Usage: `!evolve <pokemon>`")
        return
    user = storage.data.get("users", {}).get(str(ctx.author.id))
    if not user or not user.get("pokemon"):
        await ctx.send("You don't have any Pokémon.")
        return

    target = find_owned(user, name)
    if not target:
        await ctx.send(f"You don't have a {name}.")
        return
    if storage.mon_offered(target):
        await ctx.send("That Pokémon is offered in a trade. `!cancel` the trade first.")
        return
    if target["name"] not in EVO_MAP:
        if target["name"] in STONE_EVOLUTIONS or target["name"] == "Eevee":
            await ctx.send(f"**{target['name']}** needs an Evolution Stone. Use `!stone`.")
        else:
            await ctx.send(f"**{target['name']}** can't evolve.")
        return

    wait = storage.cooldown_remaining(user.get("last_evolve"), 24)
    if wait is not None:
        await ctx.send(f"Already used evolve. Try again in {storage.format_wait(wait)}.")
        return

    old = apply_evolution(user, target, EVO_MAP[target["name"]])
    user["last_evolve"] = datetime.now(timezone.utc).isoformat()
    storage.save()
    await ctx.send(f"**{old}** evolved into **{target['name']}**!")


@bot.command()
async def checkdaily(ctx, member: discord.Member = None):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    target = member or ctx.author
    user = storage.data.get("users", {}).get(str(target.id), {})
    await ctx.send(
        f"**{target.display_name}**\n"
        f"Last daily: `{user.get('last_daily', 'never')}`\n"
        f"Last evolve: `{user.get('last_evolve', 'never')}`\n"
        f"Coins: {user.get('coins', 0)}"
    )


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set.")
    storage.load()
    bot.run(TOKEN)