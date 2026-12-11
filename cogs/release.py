import discord
from discord.ext import commands

import cogs as storage
from cogs import find_owned, mon_level


class Release(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _confirm(self, ctx, prompt):
        await ctx.send(prompt)
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel and m.content.lower() in ("yes", "y")
        try:
            await self.bot.wait_for("message", check=check, timeout=30)
            return True
        except TimeoutError:
            await ctx.send("Canceled.")
            return False

    @commands.command()
    async def release(self, ctx, *, args: str = None):
        if not args:
            await ctx.send("Usage: `!release <pokemon>` | `!release <amount> <pokemon>` | `!release all <pokemon>` | `!release all`")
            return

        user = storage.ensure_user(ctx.author.id)
        pokemon = user.get("pokemon", [])
        if not pokemon:
            await ctx.send("You don't have any Pokémon.")
            return

        args = args.strip()
        if args.lower() == "all":
            if not await self._confirm(ctx, f"Release **all {len(pokemon)}** Pokémon for **{len(pokemon) * 2}** coins? Reply `yes` to confirm."):
                return
            count = len(pokemon)
            user["pokemon"] = []
            user["coins"] = user.get("coins", 0) + (count * 2)
            storage.save()
            await ctx.send(f"Released **{count}** Pokémon. +**{count * 2}** coins.")
            return

        if args.lower().startswith("all "):
            name = args[4:].strip()
            matches = [mon for mon in pokemon if mon["name"].lower() == name.lower() or (mon.get("nickname") and mon["nickname"].lower() == name.lower())]
            if not matches:
                await ctx.send(f"You don't have any **{name}**.")
                return
            if not await self._confirm(ctx, f"Release all **{len(matches)}** **{matches[0]['name']}** for **{len(matches) * 2}** coins? Reply `yes`."):
                return
            for mon in matches:
                pokemon.remove(mon)
            user["coins"] = user.get("coins", 0) + (len(matches) * 2)
            storage.save()
            await ctx.send(f"Released **{len(matches)}** **{matches[0]['name']}**. +**{len(matches) * 2}** coins.")
            return

        # amount + name  e.g. "5 pikachu" or "3 shiny pikachu"
        parts = args.split()
        if parts[0].isdigit():
            amount = int(parts[0])
            name = " ".join(parts[1:]).strip()
            if amount < 1:
                await ctx.send("Amount has to be at least 1.")
                return
            matches = [mon for mon in pokemon if mon["name"].lower() == name.lower() or (mon.get("nickname") and mon["nickname"].lower() == name.lower())]
            if not matches:
                await ctx.send(f"You don't have any **{name}**.")
                return
            if amount > len(matches):
                await ctx.send(f"You only have **{len(matches)}** of that Pokémon.")
                return
            if not await self._confirm(ctx, f"Release **{amount}** **{matches[0]['name']}** for **{amount * 2}** coins? Reply `yes`."):
                return
            for mon in matches[:amount]:
                pokemon.remove(mon)
            user["coins"] = user.get("coins", 0) + (amount * 2)
            storage.save()
            await ctx.send(f"Released **{amount}** **{matches[0]['name']}**. +**{amount * 2}** coins.")
            return

        # single
        mon = find_owned(user, args)
        if not mon:
            await ctx.send(f"You don't have a **{args}**.")
            return
        if storage.mon_offered(mon):
            await ctx.send("That Pokémon is in a trade. Cancel the trade first.")
            return
        pokemon.remove(mon)
        user["coins"] = user.get("coins", 0) + 2
        storage.save()
        await ctx.send(f"Released **{mon['name']}**. +2 coins.")


async def setup(bot):
    await bot.add_cog(Release(bot))