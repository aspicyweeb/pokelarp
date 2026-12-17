import discord
from discord.ext import commands
import cogs as storage
from cogs import find_owned, mon_level


class Favorites(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(aliases=["fav"])
    async def favorite(self, ctx, *, name: str = None):
        """Mark a Pokémon as a favorite. !fav pikachu"""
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

    @commands.command(aliases=["unfav"])
    async def unfavorite(self, ctx, *, name: str = None):
        """Remove favorite status. !unfav pikachu"""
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

    @commands.command(aliases=["favs", "favorites"])
    async def bagfavs(self, ctx):
        """Show your favorite Pokémon."""
        user = storage.ensure_user(ctx.author.id)
        favs = [m for m in user.get("pokemon", []) if m.get("favorite")]
        if not favs:
            await ctx.send("You have no favorites. Use `!fav <pokemon>`")
            return

        lines = []
        for mon in favs:
            lv = mon_level(user, mon)
            shiny = "✨ " if mon.get("shiny") else ""
            lines.append(f"{shiny}**{mon['name']}** — Lv.{lv}")

        embed = discord.Embed(
            title=f"{ctx.author.display_name}'s Favorites",
            description="\n".join(lines),
            color=0xFFD700,
        )
        await ctx.send(embed=embed)

    @commands.command(aliases=["favtop", "topfav"])
    async def favhighest(self, ctx, *, name: str = None):
        """Favorite your highest level Pokémon of a species.
        !favhighest pikachu   or   !favhighest
        """
        user = storage.ensure_user(ctx.author.id)
        mons = user.get("pokemon", [])
        if not mons:
            await ctx.send("You don't have any Pokémon.")
            return

        if name:
            matches = [m for m in mons if m["name"].lower() == name.lower()]
            if not matches:
                await ctx.send(f"You don't have a {name}.")
                return
            best = max(matches, key=lambda m: m.get("level", 1))
        else:
            best = max(mons, key=lambda m: m.get("level", 1))

        best["favorite"] = True
        storage.save()
        lv = best.get("level", 1)
        await ctx.send(f"⭐ Favorited your highest **{best['name']}** (Lv.{lv})")


async def setup(bot):
    await bot.add_cog(Favorites(bot)) 