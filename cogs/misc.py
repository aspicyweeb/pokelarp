import discord
from discord.ext import commands

import cogs as storage
from cogs import POKEMON, mon_level

LEFT_EMOJI = "<a:leftarrow:1545234692834332702>"
RIGHT_EMOJI = "<a:rightarrow:1545234670063591505>"


class Misc(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _paginate(self, ctx, title, lines, per_page=5):
        if not lines:
            await ctx.send("Nothing to show.")
            return
        pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
        page = 0

        def make_embed(p):
            embed = discord.Embed(
                title=f"{title} ({p + 1}/{len(pages)})",
                description="\n".join(pages[p]),
                color=0xFF69B4
            )
            return embed

        msg = await ctx.send(embed=make_embed(page))
        if len(pages) == 1:
            return
        await msg.add_reaction(LEFT_EMOJI)
        await msg.add_reaction(RIGHT_EMOJI)

        def check(reaction, user):
            return reaction.message.id == msg.id and str(reaction.emoji) in (LEFT_EMOJI, RIGHT_EMOJI) and not user.bot

        while True:
            try:
                reaction, user = await self.bot.wait_for("reaction_add", timeout=120, check=check)
            except TimeoutError:
                break
            if str(reaction.emoji) == RIGHT_EMOJI:
                if page < len(pages) - 1:
                    page += 1
            else:
                if page > 0:
                    page -= 1
            await msg.edit(embed=make_embed(page))
            try:
                await msg.remove_reaction(reaction, user)
            except discord.HTTPException:
                pass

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

        lines.sort(key=lambda x: int(x.split("×")[1].split()[0]) if "×" in x else 0, reverse=True)
        await self._paginate(ctx, f"{ctx.author.display_name}'s Duplicates", lines)

    async def _paginate_missing(self, ctx, title, missing_names):
        if not missing_names:
            await ctx.send("You have every Pokémon in this gen!")
            return
        per_page = 5
        pages = [missing_names[i:i + per_page] for i in range(0, len(missing_names), per_page)]
        page = 0

        def make_embed(p):
            desc = "\n".join(f"• {name}" for name in pages[p])
            embed = discord.Embed(
                title=f"{title} ({p + 1}/{len(pages)})",
                description=desc,
                color=0xFF69B4,
            )
            embed.set_footer(text=f"{len(missing_names)} missing")
            return embed

        msg = await ctx.send(embed=make_embed(page))
        if len(pages) == 1:
            return
        await msg.add_reaction(LEFT_EMOJI)
        await msg.add_reaction(RIGHT_EMOJI)

        def check(reaction, user):
            return reaction.message.id == msg.id and str(reaction.emoji) in (LEFT_EMOJI, RIGHT_EMOJI) and not user.bot

        while True:
            try:
                reaction, user = await self.bot.wait_for("reaction_add", timeout=120, check=check)
            except TimeoutError:
                break
            if str(reaction.emoji) == RIGHT_EMOJI:
                if page < len(pages) - 1:
                    page += 1
            else:
                if page > 0:
                    page -= 1
            await msg.edit(embed=make_embed(page))
            try:
                await msg.remove_reaction(reaction, user)
            except discord.HTTPException:
                pass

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
                    try:
                        caught.add(int(mon["dex"]))
                    except (TypeError, ValueError):
                        pass

        gen = (gen or "").lower().replace(" ", "")
        if gen in ("1", "gen1", "kanto"):
            start, end, label = 1, 151, "Gen 1"
        elif gen in ("2", "gen2", "johto"):
            start, end, label = 152, 251, "Gen 2"
        elif gen in ("3", "gen3", "hoenn"):
            start, end, label = 252, 386, "Gen 3"
        else:
            start, end, label = 1, 386, "All"

        missing = [POKEMON[i - 1] for i in range(start, end + 1) if i not in caught]
        await self._paginate_missing(ctx, f"{ctx.author.display_name}'s Missing {label}", missing)

    @commands.command(name="missing1")
    async def missing1(self, ctx):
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
                    try:
                        caught.add(int(mon["dex"]))
                    except (TypeError, ValueError):
                        pass

        missing = [POKEMON[i - 1] for i in range(1, 152) if i not in caught]
        await self._paginate_missing(ctx, f"{ctx.author.display_name}'s Missing Gen 1", missing)

    @commands.command(name="missing2")
    async def missing2(self, ctx):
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
                    try:
                        caught.add(int(mon["dex"]))
                    except (TypeError, ValueError):
                        pass

        missing = [POKEMON[i - 1] for i in range(152, 252) if i not in caught]
        await self._paginate_missing(ctx, f"{ctx.author.display_name}'s Missing Gen 2", missing)

    @commands.command(name="missing3")
    async def missing3(self, ctx):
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
                    try:
                        caught.add(int(mon["dex"]))
                    except (TypeError, ValueError):
                        pass

        missing = [POKEMON[i - 1] for i in range(252, 387) if i not in caught]
        await self._paginate_missing(ctx, f"{ctx.author.display_name}'s Missing Gen 3", missing)

    @commands.command(name="donate")
    async def donate(self, ctx, member: discord.Member = None, amount: int = None):
        if not member or amount is None:
            await ctx.send("Usage: `!donate @user <amount>`")
            return
        if member.id == ctx.author.id or member.bot:
            await ctx.send("You can't donate coins to yourself or a bot.")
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
