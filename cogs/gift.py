import discord
from discord.ext import commands

import cogs as storage
from cogs import find_owned


def remember_mon(user, mon):
    if not isinstance(mon, dict):
        return
    name = mon.get("name")
    canon = storage.canonical_species(name) if name else None
    if canon:
        storage.note_dex(user, storage.NAME_TO_DEX.get(canon))
        storage.remember_species_level(user, canon, mon.get("level") or 1)
    storage.note_dex(user, mon.get("dex"))


class Gift(commands.Cog):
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
    async def drain(self, ctx, member: discord.Member = None):
        if not member:
            await ctx.send("Usage: `!drain @user`")
            return
        if member.id == ctx.author.id or member.bot:
            await ctx.send("You can't drain to yourself or a bot.")
            return

        user = storage.ensure_user(ctx.author.id)
        pokemon = user.get("pokemon", [])
        if not pokemon:
            await ctx.send("You don't have any Pokémon.")
            return

        if not await self._confirm(ctx, f"Give **all {len(pokemon)}** Pokémon to **{member.display_name}**? Reply `yes`."):
            return

        target = storage.ensure_user(member.id)
        for mon in pokemon:
            remember_mon(user, mon)
            remember_mon(target, mon)
        target.setdefault("pokemon", []).extend(pokemon)
        user["pokemon"] = []
        storage.save()
        await ctx.send(f"Gave all **{len(pokemon)}** Pokémon to **{member.display_name}**.")

    @commands.command()
    async def gift(self, ctx, member: discord.Member = None, *, args: str = None):
        if not member or not args:
            await ctx.send("Usage: `!gift @user <pokemon>` | `!gift @user all <pokemon>`")
            return
        if member.id == ctx.author.id or member.bot:
            await ctx.send("You can't gift to yourself or a bot.")
            return

        user = storage.ensure_user(ctx.author.id)
        pokemon = user.get("pokemon", [])
        if not pokemon:
            await ctx.send("You don't have any Pokémon.")
            return

        args = args.strip()
        if args.lower().startswith("all "):
            name = args[4:].strip()
            matches = [mon for mon in pokemon if mon["name"].lower() == name.lower() or (mon.get("nickname") and mon["nickname"].lower() == name.lower())]
            if not matches:
                await ctx.send(f"You don't have any **{name}**.")
                return
            if not await self._confirm(ctx, f"Gift all **{len(matches)}** **{matches[0]['name']}** to **{member.display_name}**? Reply `yes`."):
                return
            target = storage.ensure_user(member.id)
            for mon in matches:
                if storage.mon_offered(mon):
                    await ctx.send("One of them is in a trade. Cancel it first.")
                    return
            for mon in matches:
                remember_mon(user, mon)
                remember_mon(target, mon)
            target.setdefault("pokemon", []).extend(matches)
            for mon in matches:
                pokemon.remove(mon)
            storage.save()
            await ctx.send(f"Gifted **{len(matches)}** **{matches[0]['name']}** to **{member.display_name}**.")
            return

        mon = find_owned(user, args)
        if not mon:
            await ctx.send(f"You don't have a **{args}**.")
            return
        if storage.mon_offered(mon):
            await ctx.send("That Pokémon is in a trade. Cancel the trade first.")
            return

        target = storage.ensure_user(member.id)
        remember_mon(user, mon)
        remember_mon(target, mon)
        target.setdefault("pokemon", []).append(mon)
        pokemon.remove(mon)
        storage.save()
        await ctx.send(f"Gifted **{mon['name']}** to **{member.display_name}**.")


async def setup(bot):
    await bot.add_cog(Gift(bot))