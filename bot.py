"""Pokelarp — a Gen 1 + Gen 2 Discord catch bot.

    DISCORD_TOKEN=... DATA_PATH=/data/pokelarp_data.json python bot.py

Turn on the Message Content intent in the Discord developer portal or `catch`
and the other prefix commands never fire.
"""
import asyncio
import os
import random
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
    add_xp,
    apply_evolution,
    apply_shiny_charm,
    canonical_species,
    get_grinder,
    grant_catch,
    new_mon,
    note_dex,
)

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None, case_insensitive=True)

_missing_channels = set()
_booted = False
_LATE_HINT = timedelta(minutes=15)


def roll_spawn():
    weights = []
    names = []
    for name in storage.POKEMON:
        weight = storage.RARITY.get(name, storage.RARITY["default"])
        if storage.NAME_TO_DEX.get(name, 999) <= 151:
            weight = int(weight * 1.15)
        weights.append(weight)
        names.append(name)
    name = random.choices(names, weights=weights, k=1)[0]
    return name, storage.NAME_TO_DEX[name]


async def visible_channel(channel_id):
    channel = bot.get_channel(channel_id)
    if channel is not None:
        return channel
    try:
        return await bot.fetch_channel(channel_id)
    except discord.HTTPException:
        return None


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
    footer = f"Pokelarp • {gen}"
    if shiny:
        footer += " • SHINY"
    embed.set_footer(text=footer)
    message = await channel.send(embed=embed)
    spawn["message_id"] = message.id
    storage.record_spawn(name)
    storage.save()


async def load_cogs():
    cog_dir = Path(__file__).resolve().parent / "cogs"
    for filename in sorted(os.listdir(cog_dir)):
        if not filename.endswith(".py") or filename == "__init__.py":
            continue
        ext = f"cogs.{filename[:-3]}"
        if ext in bot.extensions:
            continue
        try:
            await bot.load_extension(ext)
            print(f"Loaded cog: {filename}")
        except Exception as exc:
            print(f"Failed to load {filename}: {exc}")
            traceback.print_exc()


async def tick_channel(channel_id, rates, now):
    key = str(channel_id)
    spawns = storage.data.setdefault("spawns", {})
    current = spawns.get(key)
    nxt = storage.next_spawn_at(channel_id)
    due = nxt is None or now >= nxt

    if current and not current.get("caught") and not due:
        return

    channel = None
    if current and not current.get("caught") and due:
        channel = await visible_channel(channel_id)
        spawns.pop(key, None)
        storage.save()
        if channel is not None:
            try:
                await channel.send(f"**{current['name']}** fled.")
            except discord.HTTPException:
                traceback.print_exc()
    elif not due:
        return
    else:
        spawns.pop(key, None)

    if channel is None:
        channel = await visible_channel(channel_id)
    if channel is None:
        if channel_id not in _missing_channels:
            print(f"Missing channel {channel_id}")
            _missing_channels.add(channel_id)
        return

    name, dex = roll_spawn()
    shiny = random.random() < SHINY_CHANCE
    spawn = {
        "name": name,
        "dex": dex,
        "shiny": shiny,
        "sprite": storage.get_sprite(dex, shiny),
        "caught": False,
        "spawned_at": now.isoformat(),
    }
    lo = max(1, int(rates["min"]))
    hi = max(lo, int(rates["max"]))
    delay = random.randint(lo, hi)
    storage.schedule_next_spawn(channel_id, now + timedelta(minutes=delay))
    spawns[key] = spawn
    try:
        await announce_spawn(channel, spawn)
    except discord.HTTPException:
        traceback.print_exc()
        spawns.pop(key, None)
        storage.schedule_next_spawn(channel_id, now + timedelta(seconds=30))
        storage.save()


@tasks.loop(seconds=30)
async def spawn_loop():
    if not _booted:
        return
    now = datetime.now(timezone.utc)
    for channel_id, rates in storage.spawn_channel_map().items():
        try:
            await tick_channel(channel_id, rates, now)
        except Exception:
            traceback.print_exc()


@bot.event
async def on_ready():
    global _booted
    print(f"Logged in as {bot.user}")
    print(f"Saving data to {storage.DATA_PATH}")
    await load_cogs()
    if not _booted:
        _booted = True
        try:
            synced = await bot.tree.sync()
            print(f"Synced {len(synced)} slash commands")
        except Exception as exc:
            print(f"Failed to sync slash commands: {exc}")
    if not spawn_loop.is_running():
        spawn_loop.start()


@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return
    if message.content.strip().lower() == "catch":
        await handle_catch(message.channel, message.author)
        return
    if not message.content.startswith("!"):
        user = storage.ensure_user(message.author.id)
        grinder = get_grinder(user)
        if grinder:
            now = datetime.now(timezone.utc).timestamp()
            last = user.get("last_grind") or 0
            try:
                last = float(last)
            except (TypeError, ValueError):
                last = 0
            if now - last >= 5:
                user["last_grind"] = now
                _leveled, evolved = add_xp(user, grinder, random.randint(2, 5))
                storage.save()
                if evolved:
                    embed = discord.Embed(
                        title=f"Evolved into {evolved}!",
                        color=0xFF69B4,
                    )
                    embed.set_image(url=storage.get_sprite(grinder.get("dex", 1), grinder.get("shiny")))
                    await message.channel.send(embed=embed)
    await bot.process_commands(message)


async def handle_catch(channel, author):
    key = str(channel.id)
    spawns = storage.data.setdefault("spawns", {})
    spawn = spawns.get(key)
    if not spawn or spawn.get("caught"):
        late = storage.get_late_catch(channel.id)
        if late:
            mon, at = late
            if datetime.now(timezone.utc) - at <= _LATE_HINT:
                await channel.send(f"Too late! **{mon['name']}** was already caught.")
                return
        await channel.send("Nothing to catch here.")
        return

    user = storage.ensure_user(author.id)
    if not user.get("has_starter", False) and user.get("catches_without_starter", 0) >= 2:
        options = ", ".join(STARTERS)
        await channel.send(
            f"**{author.display_name}**, pick a starter with `!starter` before you catch more.\n"
            f"Choices: **{options}**"
        )
        return

    spawn = spawns.pop(key, None)
    if not spawn:
        await channel.send("Nothing to catch here.")
        return

    name = spawn["name"]
    dex = spawn["dex"]
    shiny = apply_shiny_charm(user, bool(spawn.get("shiny", False)))
    spawned_at = storage.parse_dt(spawn.get("spawned_at", datetime.now(timezone.utc).isoformat()))
    catch_time = datetime.now(timezone.utc)
    seconds = max(0, (catch_time - spawned_at).total_seconds())
    mins = int(seconds // 60)
    secs = round(seconds % 60, 1)

    mon, coins = grant_catch(user, name, dex, shiny)
    grinder = get_grinder(user)
    if grinder and grinder.get("id") != mon["id"]:
        old_name = grinder["name"]
        _leveled, evolved = add_xp(user, grinder, random.randint(15, 30))
        if evolved:
            evo = discord.Embed(
                description=f"**{author.display_name}**'s **{old_name}** evolved into **{evolved}**!",
                color=0xFFD700,
            )
            evo.set_image(url=storage.get_sprite(grinder.get("dex", 1), grinder.get("shiny")))
            await channel.send(embed=evo)

    storage.set_late_catch(channel.id, {"name": name, "dex": dex, "shiny": shiny}, catch_time)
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
        remaining = 2 - user.get("catches_without_starter", 0)
        if remaining > 0:
            word = "catch" if remaining == 1 else "catches"
            desc += f"\n\nYou still need to pick a starter with `!starter` ({remaining} free {word} left)."
        else:
            desc += "\n\nThat's your last free catch! Use `!starter` before you can catch more."

    embed = discord.Embed(description=desc, color=0xFFD700 if shiny else 0xFF69B4)
    embed.set_thumbnail(url=storage.get_sprite(dex, shiny))
    await channel.send(embed=embed)


@bot.command(name="catch")
async def catch_cmd(ctx):
    await handle_catch(ctx.channel, ctx.author)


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
    if user.get("has_starter"):
        await ctx.send("You already picked a starter.")
        return
    options = ", ".join(STARTERS)
    await ctx.send(f"Choose your starter! Reply with one of: **{options}**")

    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel

    try:
        msg = await bot.wait_for("message", check=check, timeout=60)
    except asyncio.TimeoutError:
        await ctx.send("Timed out.")
        return

    if storage.ensure_user(ctx.author.id).get("has_starter"):
        await ctx.send("You already picked a starter.")
        return

    choice = canonical_species(msg.content)
    if choice not in STARTERS:
        await ctx.send("That's not a valid starter.")
        return

    mon = new_mon(choice, storage.NAME_TO_DEX[choice], False, starter=True)
    user.setdefault("pokemon", []).append(mon)
    user["has_starter"] = True
    note_dex(user, mon["dex"])
    storage.save()
    await ctx.send(f"You chose **{choice}**! It's now in your bag.")


@bot.command()
async def evolve(ctx, *, name: str):
    user = storage.ensure_user(ctx.author.id)
    target = storage.find_owned(user, name)
    if not target:
        await ctx.send(f"You don't have a **{name}**.")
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


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set.")
    storage.load()
    bot.run(TOKEN)