"""Pokelarp — a Gen 1 + Gen 2 Discord catch bot.

    DISCORD_TOKEN=... DATA_PATH=/data/pokelarp_data.json python bot.py

Turn on the Message Content intent in the Discord developer portal or `catch`
and the other prefix commands never fire.
"""
import os
import random
import time
import traceback
from datetime import datetime, timedelta, timezone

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
    grant_catch,
    new_mon,
    note_dex,
    remember_species_level,
    get_grinder,
    set_grinder,
    BASE_STATS,
)

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None, case_insensitive=True)

_missing_channels = set()
_booted = False


def is_admin(ctx):
    return ctx.author.guild_permissions.administrator


def get_sprite(name, shiny=False):
    # Placeholder — replace with your real sprite URL logic if you have one
    base = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon"
    if shiny:
        base += "/shiny"
    # Very rough dex lookup; improve if needed
    dex = storage.NAME_TO_DEX.get(name, 1)
    return f"{base}/{dex}.png"


def get_weighted_pokemon():
    weights = []
    names = []
    for name in storage.POKEMON:
        weight = storage.RARITY.get(name, storage.RARITY["default"])
        # Slight Gen 1 boost
        if storage.NAME_TO_DEX.get(name, 999) <= 151:
            weight = int(weight * 1.15)
        weights.append(weight)
        names.append(name)
    return random.choices(names, weights=weights, k=1)[0]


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
    storage.record_spawn(name)
    storage.save()


@tasks.loop(seconds=30)
async def spawn_loop():
    global _booted
    if not _booted:
        return
    now = datetime.now(timezone.utc)
    channels = storage.spawn_channel_map()
    for channel_id, rates in channels.items():
        next_at = storage.next_spawn_at(channel_id)
        if next_at and now < next_at:
            continue
        channel = bot.get_channel(channel_id)
        if not channel:
            if channel_id not in _missing_channels:
                print(f"Missing channel {channel_id}")
                _missing_channels.add(channel_id)
            continue
        name = get_weighted_pokemon()
        shiny = random.random() < SHINY_CHANCE
        spawn = {
            "name": name,
            "dex": storage.NAME_TO_DEX.get(name, 1),
            "shiny": shiny,
            "sprite": get_sprite(name, shiny),
            "caught": False,
        }
        storage.data.setdefault("spawns", {})[str(channel_id)] = spawn
        delay = random.randint(rates["min"], rates["max"])
        storage.schedule_next_spawn(channel_id, now + timedelta(minutes=delay))
        storage.save()
        try:
            await announce_spawn(channel, spawn)
        except Exception:
            traceback.print_exc()


@bot.event
async def on_ready():
    global _booted
    print(f"Logged in as {bot.user}")
    if not spawn_loop.is_running():
        spawn_loop.start()
    _booted = True


@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return
    # Grind XP (any non-command message, 5s cooldown)
    if not message.content.startswith("!"):
        user = storage.ensure_user(message.author.id)
        grinder = get_grinder(user)
        if grinder:
            last = user.get("last_grind")
            now = time.time()
            if not last or now - last >= 5:
                xp = random.randint(2, 5)
                # Simple level system (you can expand later)
                grinder["xp"] = grinder.get("xp", 0) + xp
                user["last_grind"] = now
                # Level up every 100 XP for now
                if grinder["xp"] >= grinder.get("level", 1) * 100:
                    grinder["level"] = grinder.get("level", 1) + 1
                    grinder["xp"] = 0
                    # Silent except evolve at 25
                    if grinder["level"] >= 25 and grinder["name"] in EVO_MAP:
                        new_name = EVO_MAP[grinder["name"]]
                        old = apply_evolution(user, grinder, new_name)
                        embed = discord.Embed(
                            title=f"{old} evolved into {new_name}!",
                            color=0xFF69B4,
                        )
                        embed.set_image(url=get_sprite(new_name, grinder.get("shiny")))
                        await message.channel.send(embed=embed)
                storage.save()
    await bot.process_commands(message)


@bot.command()
async def catch(ctx):
    channel_id = str(ctx.channel.id)
    spawn = storage.data.get("spawns", {}).get(channel_id)
    if not spawn or spawn.get("caught"):
        late = storage.get_late_catch(ctx.channel.id)
        if late:
            mon, at = late
            await ctx.send(f"Too late! **{mon['name']}** was already caught.")
        else:
            await ctx.send("Nothing to catch here.")
        return

    spawn["caught"] = True
    storage.set_late_catch(ctx.channel.id, spawn)
    user = storage.ensure_user(ctx.author.id)
    shiny = apply_shiny_charm(user, spawn.get("shiny", False))
    mon, coins = grant_catch(user, spawn["name"], spawn["dex"], shiny)
    # Bonus XP to grinder
    grinder = get_grinder(user)
    if grinder and grinder["id"] != mon["id"]:
        grinder["xp"] = grinder.get("xp", 0) + 15
    storage.save()

    shiny_txt = "✨ shiny " if mon["shiny"] else ""
    await ctx.send(
        f"**{ctx.author.display_name}** caught a {shiny_txt}**{mon['name']}**! (+{coins} coins)"
    )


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
    except Exception:
        await ctx.send("Timed out.")
        return

    choice = storage.canonical_species(msg.content)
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
async def grind(ctx, *, name: str = None):
    user = storage.ensure_user(ctx.author.id)
    if not name:
        grinder = get_grinder(user)
        if grinder:
            await ctx.send(f"Currently grinding **{grinder['name']}** (Lv. {grinder.get('level', 1)})")
        else:
            await ctx.send("You're not grinding anything. Use `!grind <pokemon>`")
        return
    mon = find_owned(user, name)
    if not mon:
        await ctx.send(f"You don't have a **{name}**.")
        return
    set_grinder(user, mon)
    storage.save()
    await ctx.send(f"Now grinding **{mon['name']}**.")


@bot.command()
async def bag(ctx, member: discord.Member = None):
    target = member or ctx.author
    user = storage.ensure_user(target.id)
    mons = user.get("pokemon", [])
    if not mons:
        await ctx.send(f"**{target.display_name}** has no Pokémon.")
        return
    lines = []
    for mon in mons[:30]:  # limit so it doesn't explode
        shiny = "✨ " if mon.get("shiny") else ""
        nick = f" ({mon['nickname']})" if mon.get("nickname") else ""
        lines.append(f"{shiny}**{mon['name']}**{nick} Lv.{mon.get('level', 1)}")
    extra = f"\n… and {len(mons) - 30} more" if len(mons) > 30 else ""
    await ctx.send(f"**{target.display_name}**'s bag:\n" + "\n".join(lines) + extra)


@bot.command()
async def stats(ctx, *, name: str = None):
    user = storage.ensure_user(ctx.author.id)
    mon = find_owned(user, name) if name else get_grinder(user)
    if not mon:
        await ctx.send("Specify a Pokémon or set a grinder first.")
        return
    s = mon.get("stats", {})
    embed = discord.Embed(
        title=f"{'✨ ' if mon.get('shiny') else ''}{mon['name']} (Lv. {mon.get('level', 1)})",
        color=0xFFD700 if mon.get("shiny") else 0xFF69B4,
    )
    embed.add_field(name="HP", value=s.get("hp", "?"), inline=True)
    embed.add_field(name="Atk", value=s.get("atk", "?"), inline=True)
    embed.add_field(name="Def", value=s.get("def", "?"), inline=True)
    embed.add_field(name="SpA", value=s.get("spa", "?"), inline=True)
    embed.add_field(name="SpD", value=s.get("spd", "?"), inline=True)
    embed.add_field(name="Spe", value=s.get("spe", "?"), inline=True)
    embed.set_thumbnail(url=get_sprite(mon["name"], mon.get("shiny")))
    await ctx.send(embed=embed)


@bot.command()
async def evolve(ctx, *, name: str):
    user = storage.ensure_user(ctx.author.id)
    target = find_owned(user, name)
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


@bot.command()
async def checkstats(ctx):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    total = 0
    with_stats = 0
    for user in storage.data.get("users", {}).values():
        for mon in user.get("pokemon", []):
            if not isinstance(mon, dict):
                continue
            total += 1
            if isinstance(mon.get("stats"), dict) and mon["stats"].get("hp"):
                with_stats += 1
    await ctx.send(f"**Stats check:** {with_stats}/{total} Pokémon have base stats.")


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set.")
    storage.load()
    bot.run(TOKEN)