import discord
from discord.ext import commands

import cogs as storage
from cogs import TYPES, find_owned, get_sprite, mon_level

LEFT_EMOJI = "<a:leftarrow:1545234692834332702>"
RIGHT_EMOJI = "<a:rightarrow:1545234670063591505>"


class Bag(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _group(self, user, pokemon):
        groups = {}
        for mon in pokemon:
            key = (mon["name"], bool(mon.get("shiny")))
            if key not in groups:
                groups[key] = {"count": 0, "levels": [], "nick": None}
            group = groups[key]
            group["count"] += 1
            group["levels"].append(mon_level(user, mon))
            if mon.get("nickname") and not group["nick"]:
                group["nick"] = mon["nickname"]
        order = sorted(groups.keys(), key=lambda k: groups[k]["count"], reverse=True)
        return groups, order

    def _format(self, key, group):
        name, shiny_flag = key
        shiny = "✨ " if shiny_flag else ""
        nick = f" ({group['nick']})" if group["nick"] else ""
        count = f" ×{group['count']}" if group["count"] > 1 else ""
        levels = group["levels"] or [1]
        lo, hi = min(levels), max(levels)
        level = f"Lv.{lo}" if lo == hi else f"Lv.{lo}–{hi}"
        return f"{shiny}**{name}**{nick}{count} — {level}"

    async def _paginate(self, ctx, title, lines, footer=None, per_page=5):
        if not lines:
            await ctx.send("Nothing to show.")
            return
        pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
        page = 0

        def make_embed(p):
            desc = "\n".join(pages[p])
            if footer and p == len(pages) - 1:
                desc += footer
            embed = discord.Embed(
                title=f"{title} ({p + 1}/{len(pages)})",
                description=desc or "None",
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
    async def bag(self, ctx, filter: str = None):
        user = storage.data.get("users", {}).get(str(ctx.author.id))
        if not user or not user.get("pokemon"):
            await ctx.send("You haven't caught any Pokémon yet!")
            return

        pokemon = user.get("pokemon", [])
        coins = user.get("coins", 0)
        balls = user.get("inventory", {}).get("ball", 0)
        footer = f"\n\n**Coins:** {coins}\n**Poké Balls:** {balls}"

        if not filter or filter.lower() in ["all", "pokemon", "pkmn"]:
            groups, order = self._group(user, pokemon)
            lines = [self._format(key, groups[key]) for key in order]
            title = f"{ctx.author.display_name}'s Pokémon"
            await self._paginate(ctx, title, lines, footer)
            return

        elif filter.lower() in ["shiny", "shinies", "sparkle"]:
            lines = []
            for mon in pokemon:
                if not mon.get("shiny"):
                    continue
                level = mon_level(user, mon)
                nick = f" ({mon['nickname']})" if mon.get("nickname") else ""
                lines.append(f"✨ **{mon['name']}**{nick} — Lv.{level}")
            title = f"{ctx.author.display_name}'s Shinies"
            await self._paginate(ctx, title, lines or ["No shinies yet!"])
            return

        elif filter.lower() in ["items", "shop", "inv", "inventory"]:
            inventory = user.get("inventory", {})
            title = f"{ctx.author.display_name}'s Items"
            if inventory:
                lines = [f"**{name}** ×{qty}" for name, qty in sorted(inventory.items()) if qty]
                body = "\n".join(lines) if lines else "No items."
            else:
                body = "No items."
            embed = discord.Embed(title=title, description=f"{body}\n\n**Coins:** {coins}", color=0xFF69B4)
            await ctx.send(embed=embed)
            return

        else:
            type_names = {t.lower() for types in TYPES.values() for t in types}
            if filter.lower() not in type_names:
                await ctx.send("Usage: `!bag` | `!bag shinies` | `!bag items` | `!bag fire`")
                return
            target_type = filter.capitalize()
            groups, order = self._group(user, pokemon)
            lines = []
            for key in order:
                if target_type in TYPES.get(key[0], []):
                    lines.append(self._format(key, groups[key]))
            title = f"{ctx.author.display_name}'s {target_type} Types"
            await self._paginate(ctx, title, lines or [f"No {target_type} types yet!"])
            return

    @commands.command()
    async def info(self, ctx, *, name: str = None):
        if not name:
            await ctx.send("Usage: `!info <pokemon>`")
            return
        user = storage.data.get("users", {}).get(str(ctx.author.id))
        if not user:
            await ctx.send("You don't have any Pokémon yet.")
            return
        found = find_owned(user, name)
        if found is None:
            await ctx.send(f"You don't have a {name}.")
            return

        level = mon_level(user, found)
        shiny = found.get("shiny", False)
        same = [mon for mon in user.get("pokemon", []) if mon.get("name") == found["name"]]
        regulars = [mon for mon in same if not mon.get("shiny")]
        shinies = [mon for mon in same if mon.get("shiny")]
        if regulars and shiny:
            found = regulars[0]
            level = mon_level(user, found)
            shiny = False
        nick = found.get("nickname")
        display = nick if nick else found["name"]
        types = ", ".join(TYPES.get(found["name"], ["???"]))
        parts = []
        if regulars:
            parts.append(f"{len(regulars)} regular")
        if shinies:
            parts.append(f"{len(shinies)} shiny")
        owned = ", ".join(parts) if parts else "0"

        embed = discord.Embed(
            title=f"{'✨ ' if shiny else ''}{display}",
            description=(
                f"**{found['name']}** — Level {level}\n"
                f"Dex #{found.get('dex', '?')}\n"
                f"Type: {types}\n"
                f"You own {owned}"
            ),
            color=0xFFD700 if shiny else 0xFF69B4,
        )
        if found.get("dex"):
            embed.set_image(url=get_sprite(found["dex"], shiny))
        await ctx.send(embed=embed)

    @commands.command()
    async def nickname(self, ctx, *, args: str = None):
        if not args:
            await ctx.send("Usage: `!nickname <pokemon> <name>` or `!nickname <pokemon> clear`")
            return
        user = storage.ensure_user(ctx.author.id)
        parts = args.split()
        mon = None
        nick_parts = None
        for size in range(len(parts) - 1, 0, -1):
            mon = find_owned(user, " ".join(parts[:size]))
            if mon:
                nick_parts = parts[size:]
                break
        if not mon or not nick_parts:
            await ctx.send("Usage: `!nickname <pokemon> <name>` or `!nickname <pokemon> clear`")
            return
        if storage.mon_offered(mon):
            await ctx.send("That Pokémon is offered in a trade. `!cancel` the trade first.")
            return
        nick = " ".join(nick_parts)
        if nick.lower() == "clear":
            mon["nickname"] = None
            storage.save()
            await ctx.send(f"Cleared the nickname on **{mon['name']}**.")
            return
        if len(nick) > 32:
            await ctx.send("Nicknames can be 32 characters max.")
            return
        mon["nickname"] = nick
        storage.save()
        await ctx.send(f"**{mon['name']}** is now nicknamed **{nick}**.")


async def setup(bot):
    await bot.add_cog(Bag(bot))