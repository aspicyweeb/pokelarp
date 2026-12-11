import discord
from discord.ext import commands

import cogs as storage
from cogs import mon_level


class Stats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def stats(self, ctx):
        users = storage.data.get("users", {})
        spawn_stats = storage.data.get("spawn_stats", {})

        top_spawned = sorted(spawn_stats.items(), key=lambda x: x[1], reverse=True)[:5]
        spawned_lines = [f"**{name}** — {count}" for name, count in top_spawned] or ["No data yet"]

        catch_counts = {}
        shiny_counts = {}
        highest_level = []
        for uid, user in users.items():
            for mon in user.get("pokemon", []):
                name = mon["name"]
                catch_counts[name] = catch_counts.get(name, 0) + 1
                if mon.get("shiny"):
                    shiny_counts[name] = shiny_counts.get(name, 0) + 1
                lvl = mon_level(user, mon)
                if lvl >= 5:
                    highest_level.append((name, lvl))

        top_caught = sorted(catch_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        caught_lines = [f"**{name}** — {count}" for name, count in top_caught] or ["None yet"]

        top_shinies = sorted(shiny_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        shiny_lines = [f"**{name}** — {count}" for name, count in top_shinies] or ["None yet"]

        highest_level.sort(key=lambda x: x[1], reverse=True)
        level_lines = [f"**{name}** — Lv.{lvl}" for name, lvl in highest_level[:5]] or ["None yet"]

        embed = discord.Embed(title="PokéLarp Stats", color=0xFF69B4)
        embed.add_field(name="Most Spawned", value="\n".join(spawned_lines), inline=False)
        embed.add_field(name="Most Caught", value="\n".join(caught_lines), inline=False)
        embed.add_field(name="Most Shinies", value="\n".join(shiny_lines), inline=False)
        embed.add_field(name="Highest Levels", value="\n".join(level_lines), inline=False)
        embed.set_footer(text="Spawn stats start counting from now")

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Stats(bot))