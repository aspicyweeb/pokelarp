"""
Backfills real level-up moves from PokeAPI onto every Pokémon.
Run !backfillmoves once as an admin.
"""

import asyncio
import aiohttp
from discord.ext import commands
import cogs as storage
from cogs import POKEMON

GEN12_GROUPS = {"red-blue", "yellow", "gold-silver", "crystal", "ruby-sapphire", "emerald"}


def is_admin(ctx):
    perms = getattr(ctx.author, "guild_permissions", None)
    return bool(perms and perms.administrator)


async def fetch_levelup_moves(session, name: str) -> list[str]:
    if name.lower() == "deoxys":
        slug = "deoxys-normal"
    else:
        slug = name.lower().replace("♀", "-f").replace("♂", "-m").replace(".", "").replace("'", "").replace(" ", "-")
    url = f"https://pokeapi.co/api/v2/pokemon/{slug}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status != 200:
                return []
            data = await resp.json()
            moves = []
            for m in data.get("moves", []):
                for detail in m.get("version_group_details", []):
                    if detail["version_group"]["name"] in GEN12_GROUPS and detail["move_learn_method"]["name"] == "level-up":
                        moves.append(m["move"]["name"].replace("-", " ").title())
                        break
            seen = set()
            return [x for x in moves if not (x in seen or seen.add(x))][:8]
    except Exception:
        return []


class Moves(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="backfillmoves")
    async def backfillmoves(self, ctx):
        if not is_admin(ctx):
            await ctx.send("Admins only.")
            return
        await ctx.send("Fetching real level-up moves from PokeAPI…")
        names = set(POKEMON)
        for user in storage.data.get("users", {}).values():
            if not isinstance(user, dict):
                continue
            for mon in user.get("pokemon", []):
                if isinstance(mon, dict) and mon.get("name"):
                    names.add(mon["name"])

        session = aiohttp.ClientSession()
        updated = 0
        try:
            for name in sorted(names):
                moves = await fetch_levelup_moves(session, name)
                if not moves:
                    continue
                for user in storage.data.get("users", {}).values():
                    if not isinstance(user, dict):
                        continue
                    for mon in user.get("pokemon", []):
                        if isinstance(mon, dict) and mon.get("name") == name:
                            mon["moves"] = list(moves)
                            updated += 1
                await asyncio.sleep(0.2)
            storage.save()
            await ctx.send(f"Done. Updated moves on **{updated}** Pokémon.")
        finally:
            await session.close()


async def setup(bot):
    await bot.add_cog(Moves(bot))