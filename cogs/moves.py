"""
Backfills real level-up moves from PokeAPI onto every Pokémon.
Run !backfillmoves once as owner.
"""

import asyncio
import aiohttp
from discord.ext import commands
import cogs as storage
from cogs import POKEMON

# Gen 1/2 version groups on PokeAPI
GEN12_GROUPS = {"red-blue", "yellow", "gold-silver", "crystal"}


async def fetch_levelup_moves(session, name: str) -> list[str]:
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
            # unique, keep order
            seen = set()
            return [x for x in moves if not (x in seen or seen.add(x))][:8]  # max 8 moves
    except Exception:
        return []


class Moves(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="backfillmoves")
    @commands.is_owner()
    async def backfillmoves(self, ctx):
        await ctx.send("Fetching real level-up moves from PokeAPI…")
        names = set(POKEMON)
        for user in storage.data.get("users", {}).values():
            for mon in user.get("pokemon", []):
                if mon.get("name"):
                    names.add(mon["name"])

        session = aiohttp.ClientSession()
        updated = 0
        try:
            for name in sorted(names):
                moves = await fetch_levelup_moves(session, name)
                if not moves:
                    continue
                # store on every mon of this species
                for user in storage.data.get("users", {}).values():
                    for mon in user.get("pokemon", []):
                        if mon.get("name") == name:
                            mon["moves"] = moves
                            updated += 1
                await asyncio.sleep(0.2)
            storage.save()
            await ctx.send(f"Done. Updated moves on **{updated}** Pokémon.")
        finally:
            await session.close()


async def setup(bot):
    await bot.add_cog(Moves(bot))