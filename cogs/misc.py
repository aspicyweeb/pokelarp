import discord
from discord.ext import commands

import cogs as storage
from cogs import POKEMON, NAME_TO_DEX, mon_level


class Misc(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def dupes(self, ctx):
        user = storage.data.get("users", {}).get(str(ctx.author.id))
        if not user or not user.get("pokemon"):
            await ctx.send("You don't have any Pokémon.")
            return

        counts = {}
        for mon in user["pokemon"]:
            key = (mon["name"], bool(mon.get("shiny")))
            counts.setdefault(key, {"count": 0, "levels": []})
            counts[key]["count"] += 1
            counts[key]["levels"].append(mon_level(user, mon))

        lines = []
        for (name, shiny), data in counts.items():
            if data["count"] < 2:
                continue
            shiny_mark = "✨ " if shiny else ""
            levels = data["levels"]
            lo, hi = min(levels), max(levels)
            level = f"Lv.{lo}" if lo == hi else f"Lv.{lo}–{hi}"
            lines.append(f"{shiny_mark}**{name}** ×{data['count']} — {level}")

        if not lines:
            await ctx.send("You don't have any duplicates.")
            return

        embed = discord.Embed(
            title=f"{ctx.author.display_name}'s Duplicates",
            description="\n".join(lines[:40]),
            color=0xFF69B4
        )
        if len(lines) > 40:
            embed.set_footer(text=f"Showing 40 of {len(lines)}")
        await ctx.send(embed=embed)

    @commands.command()
    async def missing(self, ctx, gen: str = None):
        user = storage.data.get("users", {}).get(str(ctx.author.id))
        caught = set()
        if user:
            for raw in user.get("dex", []):
                try:
                    caught.add(int(raw))
                except (TypeError, ValueError):
                    continue
            for mon in user.get("pokemon", []):
                if mon.get("dex"):
                    caught.add(int(mon["dex"]))

        gen = (gen or "").lower().replace(" ", "")
        if gen in ("1", "gen1", "kanto"):
            start, end, label = 1, 151, "Gen 1"
        elif gen in ("2", "gen2", "johto"):
            start, end, label = 152, 251, "Gen 2"
        else:
            start, end, label = 1, 251, "All"
        
        missing = [i for i in range(start, end + 1) if i not in caught]
        if not missing:
            await ctx.send(f"You have every Pokémon in {label}!")
            return

        names = [POKEMON[i - 1] for i in missing[:30]]
        desc = ", ".join(names)
        if len(missing) > 30:
            desc += f"\n…and {len(missing) - 30} more"
        embed = discord.Embed(
            title=f"Missing {label} ({len(missing)})",
            description=desc,
            color=0xFF69B4
        )
        await ctx.send(embed=embed)

    @commands.command()
    async def give(self, ctx, member: discord.Member = None, amount: int = None):
        if not member or amount is None:
            await ctx.send("Usage: `!give @user <amount>`")
            return
        if member.id == ctx.author.id or member.bot:
            await ctx.send("You can't give coins to yourself or a bot.")
            return
        if amount < 1:
            await ctx.send("Amount has to be at least 1.")
            return

        user = storage.ensure_user(ctx.author.id)
        if user.get("coins", 0) < amount:
            await ctx.send(f"You only have **{user.get('coins', 0)}** coins.")
            return

        target = storage.ensure_user(member.id)
        user["coins"] -= amount
        target["coins"] = target.get("coins", 0) + amount
        storage.save()
        await ctx.send(f"Gave **{amount}** coins to **{member.display_name}**.")

    @commands.command()
    async def request(self, ctx, member: discord.Member = None, amount: int = None):
        if not member or amount is None:
            await ctx.send("Usage: `!request @user <amount>`")
            return
        if member.id == ctx.author.id or member.bot:
            await ctx.send("You can't request from yourself or a bot.")
            return
        if amount < 1:
            await ctx.send("Amount has to be at least 1.")
            return

        await ctx.send(f"**{member.mention}**, **{ctx.author.display_name}** is requesting **{amount}** coins. Reply `yes` to send them.")

        def check(m):
            return m.author == member and m.channel == ctx.channel and m.content.lower() in ("yes", "y")

        try:
            await self.bot.wait_for("message", check=check, timeout=60)
        except TimeoutError:
            await ctx.send("Request timed out.")
            return

        target = storage.ensure_user(member.id)
        if target.get("coins", 0) < amount:
            await ctx.send(f"**{member.display_name}** doesn't have enough coins.")
            return

        user = storage.ensure_user(ctx.author.id)
        target["coins"] -= amount
        user["coins"] = user.get("coins", 0) + amount
        storage.save()
        await ctx.send(f"**{member.display_name}** sent **{amount}** coins to **{ctx.author.display_name}**.")


async def setup(bot):
    await bot.add_cog(Misc(bot))