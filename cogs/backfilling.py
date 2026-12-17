"""
Pokelarp stats cog.
- !stats <pokemon>          → show calculated battle stats
- !backfillstats            → admin, pull real base stats from PokeAPI
                               and write them onto every existing mon + the save file
"""

import asyncio
import aiohttp
import discord
from discord.ext import commands

import cogs as storage
from cogs import (
    BASE_STATS,
    POKEMON,
    find_owned,
    mon_level,
    get_sprite,
    TYPES,
    set_species_base,
    ensure_spread,
    calc_battle_stat,
)


STAT_MAP = {
    "hp": "hp",
    "attack": "atk",
    "defense": "def",
    "special-attack": "spa",
    "special-defense": "spd",
    "speed": "spe",
}


def is_admin(ctx):
    perms = getattr(ctx.author, "guild_permissions", None)
    return bool(perms and perms.administrator)


async def fetch_base_stats(session: aiohttp.ClientSession, name: str) -> dict | None:
    slug = (
        name.lower()
        .replace("♀", "-f")
        .replace("♂", "-m")
        .replace(".", "")
        .replace("'", "")
        .replace(" ", "-")
    )
    url = f"https://pokeapi.co/api/v2/pokemon/{slug}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            stats = {}
            for s in data["stats"]:
                key = STAT_MAP.get(s["stat"]["name"])
                if key:
                    stats[key] = s["base_stat"]
            return stats if len(stats) == 6 else None
    except Exception:
        return None


class Stats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="stats", aliases=["battlestats", "bstats"])
    async def stats_cmd(self, ctx, *, name: str = None):
        """Show calculated battle stats for one of your Pokémon."""
        if not name:
            await ctx.send("Usage: `!stats <pokemon>`")
            return

        user = storage.data.get("users", {}).get(str(ctx.author.id))
        if not user:
            await ctx.send("You don't have any Pokémon yet.")
            return

        found = find_owned(user, name)
        if found is None:
            await ctx.send(f"You don't have a {name}.")
            return

        level = mon_level(user, found)
        shiny = found.get("shiny", False)
        if ensure_spread(found):
            storage.save()
        base = found.get("stats") or {}

        if not base:
            tup = BASE_STATS.get(found["name"], (50, 50, 50, 50, 50, 50))
            base = {
                "hp": tup[0], "atk": tup[1], "def": tup[2],
                "spa": tup[3], "spd": tup[4], "spe": tup[5],
            }
            found["stats"] = dict(base)

        order = ["hp", "atk", "def", "spa", "spd", "spe"]
        labels = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]

        lines = ["```", "Stat  Base   IV   EV  Final", "─────────────────────────"]
        for key, label in zip(order, labels):
            b = base.get(key, 0)
            iv = int(found["ivs"].get(key, 0))
            ev = int(found["evs"].get(key, 0))
            final = calc_battle_stat(found, key, level)
            lines.append(f"{label:<4} {b:>4}  {iv:>3}  {ev:>3}  {final:>5}")
        lines.append("```")
        lines.append(f"*Level {level} • Neutral nature*")

        types = ", ".join(TYPES.get(found["name"], ["???"]))

        embed = discord.Embed(
            title=f"{'✨ ' if shiny else ''}{found['name']} — Battle Stats",
            description="\n".join(lines),
            color=0xFFD700 if shiny else 0xFF69B4,
        )
        embed.add_field(name="Level", value=str(level), inline=True)
        embed.add_field(name="Type", value=types, inline=True)
        embed.add_field(name="Dex", value=f"#{found.get('dex', '?')}", inline=True)
        if found.get("dex"):
            embed.set_thumbnail(url=get_sprite(found["dex"], shiny))
        embed.set_footer(text="Pokelarp • Gen 3+ formula")

        await ctx.send(embed=embed)

    @commands.command(name="backfillstats")
    async def backfillstats(self, ctx):
        """Pull real base stats from PokeAPI onto every existing mon and the save file."""
        if not is_admin(ctx):
            await ctx.send("Admins only.")
            return
        await ctx.send("Starting backfill from PokeAPI… this may take a minute.")

        names = set(POKEMON)
        for user in storage.data.get("users", {}).values():
            if not isinstance(user, dict):
                continue
            for mon in user.get("pokemon", []):
                if isinstance(mon, dict) and mon.get("name"):
                    names.add(mon["name"])

        updated = 0
        failed = []
        session = aiohttp.ClientSession()

        try:
            for name in sorted(names):
                stats = await fetch_base_stats(session, name)
                if not stats:
                    failed.append(name)
                    continue

                set_species_base(name, stats)
                updated += 1
                block = dict(stats)
                for user in storage.data.get("users", {}).values():
                    if not isinstance(user, dict):
                        continue
                    for mon in user.get("pokemon", []):
                        if isinstance(mon, dict) and mon.get("name") == name:
                            mon["stats"] = dict(block)

                await asyncio.sleep(0.15)

            storage.save()

            msg = (
                f"Backfill complete.\n"
                f"Updated **{updated}** species from PokeAPI.\n"
                f"Saved onto the data file, so new catches keep these stats after a restart."
            )
            if failed:
                msg += f"\nFailed ({len(failed)}): {', '.join(failed[:10])}"
                if len(failed) > 10:
                    msg += "…"
            await ctx.send(msg)

        finally:
            await session.close()


async def setup(bot):
    await bot.add_cog(Stats(bot))