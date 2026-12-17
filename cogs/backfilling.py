"""
Pokelarp stats cog.
- !stats <pokemon>          → show calculated battle stats
- !backfillstats            → owner-only, pull real base stats from PokeAPI
                               and write them onto every existing mon + future spawns
"""

import asyncio
import math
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
)


# ---------------------------------------------------------------------------
# Stat calculation (Gen 3+ formula, 0 IV / 0 EV / neutral nature)
# ---------------------------------------------------------------------------

def calc_stat(base: int, level: int, is_hp: bool = False) -> int:
    inner = math.floor((2 * base) * level / 100)
    if is_hp:
        return inner + level + 10
    return inner + 5


# ---------------------------------------------------------------------------
# PokeAPI fetch
# ---------------------------------------------------------------------------

STAT_MAP = {
    "hp": "hp",
    "attack": "atk",
    "defense": "def",
    "special-attack": "spa",
    "special-defense": "spd",
    "speed": "spe",
}


async def fetch_base_stats(session: aiohttp.ClientSession, name: str) -> dict | None:
    slug = (
        name.lower()
        .replace("♀", "-f")
        .replace("♂", "-m")
        .replace(".", "")
        .replace("'", "")
        .replace(" ", "-")
    )
    # common special cases
    if slug in ("nidoran-f", "nidoran-m", "mr-mime", "farfetchd"):
        pass  # already correct
    elif "nidoran" in slug:
        slug = slug.replace("nidoran", "nidoran-")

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


# ---------------------------------------------------------------------------
# Cog
# ---------------------------------------------------------------------------

class Stats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ------------------------------------------------------------------
    # !stats
    # ------------------------------------------------------------------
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
        base = found.get("stats") or {}

        if not base:
            tup = BASE_STATS.get(found["name"], (50, 50, 50, 50, 50, 50))
            base = {
                "hp": tup[0], "atk": tup[1], "def": tup[2],
                "spa": tup[3], "spd": tup[4], "spe": tup[5],
            }

        order = ["hp", "atk", "def", "spa", "spd", "spe"]
        labels = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]

        lines = ["```", "Stat   Base   Final", "──────────────────"]
        for key, label in zip(order, labels):
            b = base.get(key, 0)
            final = calc_stat(b, level, is_hp=(key == "hp"))
            lines.append(f"{label:<5}  {b:>4}   {final:>5}")
        lines.append("```")
        lines.append(f"*Level {level} • 0 IVs / 0 EVs / Neutral nature*")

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

    # ------------------------------------------------------------------
    # !backfillstats (owner only)
    # ------------------------------------------------------------------
    @commands.command(name="backfillstats")
    @commands.is_owner()
    async def backfillstats(self, ctx):
        """Pull real base stats from PokeAPI onto every existing mon and future spawns."""
        await ctx.send("Starting backfill from PokeAPI… this may take a minute.")

        names = set()
        for user in storage.data.get("users", {}).values():
            for mon in user.get("pokemon", []):
                if mon.get("name"):
                    names.add(mon["name"])
        names.update(POKEMON)

        updated = 0
        failed = []
        session = aiohttp.ClientSession()

        try:
            for name in sorted(names):
                stats = await fetch_base_stats(session, name)
                if not stats:
                    failed.append(name)
                    continue

                # update global BASE_STATS so future new_mon() calls get it
                BASE_STATS[name] = (
                    stats["hp"], stats["atk"], stats["def"],
                    stats["spa"], stats["spd"], stats["spe"],
                )
                updated += 1

                # write onto every existing mon of this species
                for user in storage.data.get("users", {}).values():
                    for mon in user.get("pokemon", []):
                        if mon.get("name") == name:
                            mon["stats"] = stats

                await asyncio.sleep(0.15)

            storage.save()

            msg = (
                f"Backfill complete.\n"
                f"Updated **{updated}** species from PokeAPI.\n"
                f"Future spawns will use the new data."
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