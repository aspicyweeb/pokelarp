import discord
from discord.ext import commands
import cogs as storage
from cogs import find_owned


class Favorites(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="fav")
    async def fav(self, ctx, *, name: str = None):
        if not name:
            await ctx.send("Usage: `!fav <pokemon>`")
            return
        user = storage.ensure_user(ctx.author.id)
        mon = find_owned(user, name)
        if not mon:
            await ctx.send(f"You don't have a {name}.")
            return
        mon["favorite"] = True
        storage.save()
        await ctx.send(f"⭐ **{mon['name']}** is now a favorite.")

    @commands.command(name="unfav")
    async def unfav(self, ctx, *, name: str = None):
        if not name:
            await ctx.send("Usage: `!unfav <pokemon>`")
            return
        user = storage.ensure_user(ctx.author.id)
        mon = find_owned(user, name)
        if not mon:
            await ctx.send(f"You don't have a {name}.")
            return
        mon["favorite"] = False
        storage.save()
        await ctx.send(f"**{mon['name']}** is no longer a favorite.")

    @commands.command(name="favs")
    async def favs(self, ctx):
        user = storage.ensure_user(ctx.author.id)
        favs = [m for m in user.get("pokemon", []) if m.get("favorite")]
        if not favs:
            await ctx.send("You have no favorites.")
            return
        lines = [f"**{m['name']}** — Lv.{m.get('level', 1)}" for m in favs]
        embed = discord.Embed(title="Favorites", description="\n".join(lines), color=0xFFD700)
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Favorites(bot))