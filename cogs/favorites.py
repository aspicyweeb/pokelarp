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
        lv = mon.get("level", 1)
        await ctx.send(f"⭐ **{mon['name']}** (Lv.{lv}) is now a favorite.")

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

        favs.sort(key=lambda m: m.get("level", 1), reverse=True)

        lines = []
        for mon in favs:
            lv = mon.get("level", 1)
            shiny = "✨ " if mon.get("shiny") else ""
            lines.append(f"{shiny}**{mon['name']}** — Lv.{lv}")

        embed = discord.Embed(
            title=f"{ctx.author.display_name}'s Favorites",
            description="\n".join(lines),
            color=0xFFD700,
        )
        await ctx.send(embed=embed)

    @commands.command(name="list")
    async def list_species(self, ctx, *, name: str = None):
        """Show all copies of a Pokémon with their levels.
        !list raichu
        """
        if not name:
            await ctx.send("Usage: `!list <pokemon>`")
            return
        user = storage.ensure_user(ctx.author.id)
        matches = [m for m in user.get("pokemon", []) if m["name"].lower() == name.lower()]
        if not matches:
            await ctx.send(f"You don't have a {name}.")
            return

        matches.sort(key=lambda m: m.get("level", 1), reverse=True)
        lines = []
        for i, mon in enumerate(matches, 1):
            lv = mon.get("level", 1)
            fav = " ⭐" if mon.get("favorite") else ""
            shiny = "✨ " if mon.get("shiny") else ""
            lines.append(f"{i}. {shiny}**{mon['name']}** — Lv.{lv}{fav}")

        embed = discord.Embed(
            title=f"Your {name.title()} ({len(matches)})",
            description="\n".join(lines),
            color=0xFF69B4,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Favorites(bot))a