"""Pokelarp — a Gen 1 + Gen 2 + Gen 3 Discord catch bot.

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
_legendary_started = False
_LATE_HINT = timedelta(minutes=15)

# Chance a normal spawn is a Gen 1 legendary (still needs a Master Ball).
GEN1_LEGENDARY_CHANCE = 0.01
# Chance the weekly legendary is a Gen 1 one.
WEEKLY_GEN1_BIAS = 0.25

GEN1_LEGENDARIES = (
    "Mew", "Mewtwo", "Articuno", "Zapdos", "Moltres",
)

LEGENDARIES = GEN1_LEGENDARIES + (
    "Raikou", "Entei", "Suicune", "Lugia", "Ho-Oh", "Celebi",
    "Regirock", "Regice", "Registeel", "Latias", "Latios",
    "Kyogre", "Groudon", "Rayquaza", "Jirachi", "Deoxys",
)

VALID_ITEMS = {
    "ball", "greatball", "lure", "typelure", "candy",
    "stone", "charm", "masterball", "potion",
}


def is_admin(ctx):
    perms = getattr(ctx.author, "guild_permissions", None)
    return bool(perms and perms.administrator)


def _weighted_name(names):
    weights = []
    for name in names:
        weight = storage.RARITY.get(name, storage.RARITY["default"])
        if storage.NAME_TO_DEX.get(name, 999) <= 151:
            weight = int(weight * 1.15)
        weights.append(max(weight, 1))
    return random.choices(names, weights=weights, k=1)[0]


def roll_spawn():
    if random.random() < GEN1_LEGENDARY_CHANCE:
        name = random.choice(GEN1_LEGENDARIES)
        return name, storage.NAME_TO_DEX[name]
    names = [name for name in storage.POKEMON if name not in LEGENDARIES]
    name = _weighted_name(names)
    return name, storage.NAME_TO_DEX[name]


def roll_typed_spawn(element):
    element = element.lower()
    names = []
    for name in storage.POKEMON:
        if name in LEGENDARIES:
            continue
        types = [t.lower() for t in storage.TYPES.get(name, [])]
        if element in types:
            names.append(name)
    if not names:
        return None, None
    name = _weighted_name(names)
    return name, storage.NAME_TO_DEX[name]


def _make_spawn(name, dex, shiny):
    return {
        "name": name,
        "dex": dex,
        "shiny": shiny,
        "sprite": storage.get_sprite(dex, shiny),
        "caught": False,
        "spawned_at": datetime.now(timezone.utc).isoformat(),
        "legendary": name in GEN1_LEGENDARIES,
    }


async def force_spawn(channel, element=None):
    channel_id = channel.id
    if channel_id not in storage.spawn_channel_map():
        return "Lures only work in a spawn channel."
    key = str(channel_id)
    spawns = storage.data.setdefault("spawns", {})
    current = spawns.get(key)
    if current and not current.get("caught"):
        return "There's already a Pokémon in this channel."
    if element:
        name, dex = roll_typed_spawn(element)
        if name is None:
            return f"No Pokémon of type **{element}**."
    else:
        name, dex = roll_spawn()
    now = datetime.now(timezone.utc)
    shiny = random.random() < SHINY_CHANCE
    spawn = _make_spawn(name, dex, shiny)
    rates = storage.spawn_channel_map()[channel_id]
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
        return "Couldn't post the spawn. Your lure was returned."
    return None


bot.force_spawn = force_spawn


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
    legendary = spawn.get("legendary", False)
    test = spawn.get("test", False)
    if legendary:
        title = f"✨ A legendary {name} appeared!"
        if test:
            description = (
                "**TEST Legendary!**\n"
                "Catching this does **not** give you the Pokémon and does **not** use a Master Ball.\n"
                "Type **catch** to test."
            )
        else:
            description = (
                "**Legendary!**\n"
                "Only one person can catch this.\n"
                "You need a **Master Ball** (`!buy masterball`, 500 coins).\n"
                "Type **catch** if you have one. It stays up until someone does."
            )
        color = 0xFFD700
    else:
        title = f"✨ A wild shiny {name} appeared!" if shiny else f"A wild {name} appeared!"
        description = "Type **catch** to catch it!"
        color = 0xFFD700 if shiny else 0xFF69B4
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_image(url=spawn["sprite"])
    dex = spawn.get("dex", 1)
    if dex >= 252:
        gen = "Gen 3"
    elif dex >= 152:
        gen = "Gen 2"
    else:
        gen = "Gen 1"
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
    if current and current.get("legendary") and not current.get("test") and not current.get("caught"):
        return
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
    spawn = _make_spawn(name, dex, shiny)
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


def create_legendary_spawn(test=False):
    now = datetime.now(timezone.utc)
    if random.random() < WEEKLY_GEN1_BIAS:
        name = random.choice(GEN1_LEGENDARIES)
    else:
        name = random.choice(LEGENDARIES)
    dex = storage.NAME_TO_DEX[name]
    return {
        "name": name,
        "dex": dex,
        "shiny": False,
        "sprite": storage.get_sprite(dex, False),
        "caught": False,
        "spawned_at": now.isoformat(),
        "legendary": True,
        "test": test,
    }


def next_weekly_legendary_time():
    start = storage.data.get("legendary_start")
    if not start:
        return None
    start_dt = storage.parse_dt(start)
    now = datetime.now(timezone.utc)
    weeks = int((now - start_dt).total_seconds() // (7 * 24 * 3600))
    nxt = start_dt + timedelta(weeks=weeks + 1)
    if nxt <= now:
        nxt += timedelta(weeks=1)
    return nxt


async def run_weekly_legendary():
    channels = list(storage.spawn_channel_map().keys())
    random.shuffle(channels)
    spawns = storage.data.setdefault("spawns", {})
    for channel_id in channels:
        current = spawns.get(str(channel_id))
        if current and not current.get("caught"):
            continue
        channel = await visible_channel(channel_id)
        if channel is None:
            continue
        spawn = create_legendary_spawn(test=False)
        spawns[str(channel_id)] = spawn
        try:
            await announce_spawn(channel, spawn)
        except discord.HTTPException:
            traceback.print_exc()
            spawns.pop(str(channel_id), None)
            storage.save()
            continue
        return True
    return False


@tasks.loop(hours=1)
async def legendary_loop():
    try:
        nxt = next_weekly_legendary_time()
        if nxt is None or datetime.now(timezone.utc) < nxt:
            return
        if await run_weekly_legendary():
            storage.data["legendary_start"] = nxt.isoformat()
            storage.save()
    except Exception:
        traceback.print_exc()


@bot.event
async def on_ready():
    global _booted, _legendary_started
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
    if not _legendary_started:
        _legendary_started = True
        legendary_loop.start()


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

    if spawn.get("test"):
        storage.save()
        embed = discord.Embed(
            description=(
                f"**TEST CATCH** — **{author.display_name}** caught the test **{spawn['name']}**.\n"
                "You did **not** keep it, and no Master Ball was used."
            ),
            color=0xAAAAAA,
        )
        embed.set_thumbnail(url=storage.get_sprite(spawn["dex"], False))
        await channel.send(embed=embed)
        return

    legendary = bool(spawn.get("legendary"))
    if legendary:
        inv = user.setdefault("inventory", {})
        if inv.get("masterball", 0) < 1:
            spawns[key] = spawn
            await channel.send(
                "You need a **Master Ball** to catch this. It stays up until someone who has one catches it.\n"
                "`!buy masterball` is 500 coins."
            )
            return
        inv["masterball"] -= 1
        if inv["masterball"] <= 0:
            inv.pop("masterball", None)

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

    if not legendary:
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
    if legendary:
        desc += "\nUsed a **Master Ball**. Only one person can catch this."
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
    extra = ""
    if old == "Nincada":
        shedinja = new_mon("Shedinja", storage.NAME_TO_DEX["Shedinja"], target.get("shiny", False), level=target.get("level", 1))
        user.setdefault("pokemon", []).append(shedinja)
        note_dex(user, shedinja["dex"])
        storage.remember_species_level(user, "Shedinja", shedinja["level"])
        extra = " A **Shedinja** also appeared!"
    user["last_evolve"] = datetime.now(timezone.utc).isoformat()
    storage.save()
    await ctx.send(f"**{old}** evolved into **{target['name']}**!{extra}")


@bot.command()
async def daily(ctx):
    user = storage.ensure_user(ctx.author.id)
    wait = storage.cooldown_remaining(user.get("last_daily"), 24)
    if wait is not None:
        await ctx.send(f"Already claimed. Try again in {storage.format_wait(wait)}.")
        return
    user["coins"] = user.get("coins", 0) + 25
    user["last_daily"] = datetime.now(timezone.utc).isoformat()
    storage.save()
    await ctx.send(f"+25 coins! You now have **{user['coins']}**.")


@bot.command()
async def heal(ctx):
    user = storage.ensure_user(ctx.author.id)
    pokemon = user.get("pokemon") or []
    if not pokemon:
        await ctx.send("You don't have any Pokémon to heal.")
        return

    wait = storage.cooldown_remaining(user.get("last_heal"), 24)
    if wait is not None:
        await ctx.send(f"The Pokémon Center is busy. Come back in {storage.format_wait(wait)}.")
        return

    nurse = "https://archives.bulbagarden.net/media/upload/9/90/Nurse_Joy_anime.png"
    chansey = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/113.png"

    embed = discord.Embed(
        title="Pokémon Center",
        description="Welcome! Please hand over your Pokémon.\nNurse Joy is taking care of them...",
        color=0xFF69B4,
    )
    embed.set_thumbnail(url=nurse)
    embed.set_image(url=chansey)
    msg = await ctx.send(embed=embed)

    await asyncio.sleep(2)

    healed = 0
    for mon in pokemon:
        if not isinstance(mon, dict):
            continue
        mon["current_hp"] = None
        mon.pop("status", None)
        mon.pop("ailment", None)
        healed += 1

    user["last_heal"] = datetime.now(timezone.utc).isoformat()
    storage.save()

    done = discord.Embed(
        title="Pokémon Center",
        description=(
            f"Thank you for waiting!\n"
            f"**{healed}** Pokémon are fully healed and ready to go.\n"
            f"We hope to see you again!"
        ),
        color=0xFF69B4,
    )
    done.set_thumbnail(url=nurse)
    done.set_footer(text=f"{ctx.author.display_name}'s Pokémon are all better ♡")
    await msg.edit(embed=done)


@bot.command()
async def legendary(ctx):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    key = str(ctx.channel.id)
    current = storage.data.get("spawns", {}).get(key)
    if current and not current.get("caught"):
        await ctx.send("There's already a Pokémon in this channel.")
        return
    spawn = create_legendary_spawn(test=True)
    storage.data.setdefault("spawns", {})[key] = spawn
    try:
        await announce_spawn(ctx.channel, spawn)
    except discord.HTTPException:
        storage.data.get("spawns", {}).pop(key, None)
        storage.save()
        await ctx.send("Couldn't post the test legendary.")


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
        "Weekly legendary cycle started.\n"
        f"Next one is around `{nxt.strftime('%Y-%m-%d %H:%M UTC')}`."
    )


@bot.command()
async def spawn(ctx):
    if not is_admin(ctx):
        await ctx.send("Only admins can force a spawn.")
        return
    key = str(ctx.channel.id)
    current = storage.data.get("spawns", {}).get(key)
    if current and not current.get("caught"):
        await ctx.send("There's already a Pokémon in this channel.")
        return
    name, dex = roll_spawn()
    now = datetime.now(timezone.utc)
    shiny = random.random() < SHINY_CHANCE
    made = _make_spawn(name, dex, shiny)
    rates = storage.spawn_channel_map().get(ctx.channel.id)
    if rates:
        lo = max(1, int(rates["min"]))
        hi = max(lo, int(rates["max"]))
        storage.schedule_next_spawn(ctx.channel.id, now + timedelta(minutes=random.randint(lo, hi)))
    storage.data.setdefault("spawns", {})[key] = made
    try:
        await announce_spawn(ctx.channel, made)
    except discord.HTTPException:
        storage.data.get("spawns", {}).pop(key, None)
        storage.save()
        await ctx.send("Couldn't post the spawn.")


@bot.command()
async def balance(ctx):
    user = storage.ensure_user(ctx.author.id)
    await ctx.send(f"You have **{user.get('coins', 0)}** coins.")


@bot.command()
async def give(ctx, amount: int = None, item: str = None):
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    if amount is None or amount < 1:
        await ctx.send("Usage: `!give 500` or `!give 5 stone`")
        return
    user = storage.ensure_user(ctx.author.id)
    if item:
        item = item.lower().strip()
        if item not in VALID_ITEMS:
            await ctx.send(f"Unknown item. Valid items: {', '.join(sorted(VALID_ITEMS))}")
            return
        user.setdefault("inventory", {})[item] = user["inventory"].get(item, 0) + amount
        storage.save()
        await ctx.send(f"Gave yourself **{amount} {item}**.")
    else:
        user["coins"] = user.get("coins", 0) + amount
        storage.save()
        await ctx.send(f"Gave yourself **{amount}** coins. Balance: **{user['coins']}**.")


@bot.command()
async def cleanjoke(ctx):
    """Remove only the non-item keys (friend mentions, etc.)."""
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    user = storage.ensure_user(ctx.author.id)
    inv = user.get("inventory", {})
    removed = []
    for key in list(inv.keys()):
        if key not in VALID_ITEMS:
            removed.append(f"{key} ×{inv.pop(key)}")
    storage.save()
    if removed:
        await ctx.send("Removed:\n" + "\n".join(removed))
    else:
        await ctx.send("No joke items found.")


@bot.command()
async def setitem(ctx, amount: int, item: str = None):
    """Set coins or an item. `!setitem 500` or `!setitem 500 coins` or `!setitem 10 ball`."""
    if not is_admin(ctx):
        await ctx.send("Admins only.")
        return
    if amount < 0:
        await ctx.send("Amount can't be negative.")
        return
    user = storage.ensure_user(ctx.author.id)

    if item is None or item.lower().strip() in ("coins", "coin", "money"):
        user["coins"] = amount
        storage.save()
        await ctx.send(f"Set coins to **{amount}**.")
        return

    item = item.lower().strip()
    if item not in VALID_ITEMS:
        await ctx.send(f"Unknown item. Valid: coins, {', '.join(sorted(VALID_ITEMS))}")
        return
    if amount == 0:
        user.get("inventory", {}).pop(item, None)
    else:
        user.setdefault("inventory", {})[item] = amount
    storage.save()
    await ctx.send(f"Set **{item}** to **{amount}**.")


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


@bot.command(name="deoxys")
async def deoxys_form(ctx, form: str = None):
    if not form:
        await ctx.send("Usage: `!deoxys normal|attack|defense|speed`")
        return
    user = storage.ensure_user(ctx.author.id)
    mon = storage.find_owned(user, "deoxys")
    if not mon:
        await ctx.send("You don't have a Deoxys.")
        return
    form = form.lower()
    forms = {
        "normal": (50, 150, 50, 150, 50, 150),
        "attack": (50, 180, 20, 180, 20, 150),
        "defense": (50, 70, 160, 70, 160, 90),
        "speed": (50, 95, 90, 95, 90, 180),
    }
    if form not in forms:
        await ctx.send("Invalid form. Use `normal`, `attack`, `defense`, or `speed`.")
        return
    stats = forms[form]
    mon["stats"] = {
        "hp": stats[0], "atk": stats[1], "def": stats[2],
        "spa": stats[3], "spd": stats[4], "spe": stats[5],
    }
    mon["form"] = form
    storage.save()
    await ctx.send(f"Deoxys changed to **{form.title()}** form.")


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set.")
    storage.load()
    bot.run(TOKEN)
