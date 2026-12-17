import discord
from discord.ext import commands
from datetime import datetime, timedelta, timezone

import cogs as storage
from cogs import (
    CHARM_SHINY_CHANCE,
    apply_evolution,
    apply_shiny_charm,
    find_owned,
    get_sprite,
    grant_catch,
    mon_level,
    stone_target,
)

PRICES = {
    "ball": 50,
    "greatball": 100,
    "lure": 100,
    "typelure": 200,
    "candy": 75,
    "stone": 150,
    "charm": 200,
    "masterball": 500,
    "potion": 40,
}

ITEM_NAMES = {
    "ball": "Poké Ball",
    "greatball": "Great Ball",
    "lure": "Lure",
    "typelure": "Type Lure",
    "candy": "Rare Candy",
    "stone": "Evolution Stone",
    "charm": "Shiny Charm",
    "masterball": "Master Ball",
    "potion": "Potion",
}

BALL_WINDOW = timedelta(minutes=5)
GREAT_WINDOW = timedelta(minutes=15)

LEGENDARIES = {
    "Mew", "Mewtwo", "Articuno", "Zapdos", "Moltres",
    "Raikou", "Entei", "Suicune", "Lugia", "Ho-Oh", "Celebi",
}

LURE_TYPES = {
    "normal", "fire", "water", "grass", "electric", "ice", "fighting",
    "poison", "ground", "flying", "psychic", "bug", "rock", "ghost",
    "dragon", "dark", "steel", "fairy",
}

CHARM_CATCHES = 10
CANDY_LEVELS = 5


class Shop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _charm_charges(self, user):
        raw = user.get("shiny_charm")
        if raw is True:
            return 1
        if not raw:
            return 0
        try:
            return max(int(raw), 0)
        except (TypeError, ValueError):
            return 0

    @commands.command()
    async def shop(self, ctx):
        embed = discord.Embed(title="PokéLarp Shop", description="Spend your coins!", color=0xFF69B4)
        embed.add_field(name="Poké Ball — 50", value="`!buy ball`\nlate catch, 5 min", inline=True)
        embed.add_field(name="Great Ball — 100", value="`!buy greatball`\nlate catch, 15 min", inline=True)
        embed.add_field(name="Lure — 100", value="`!buy lure`\n`!lure` spawns one now", inline=True)
        embed.add_field(name="Type Lure — 200", value="`!buy typelure`\n`!lure fire`", inline=True)
        embed.add_field(name="Rare Candy — 75", value="`!buy candy`\n`!candy <pokemon>`\n+5 levels", inline=True)
        embed.add_field(name="Evolution Stone — 150", value="`!buy stone`\n`!stone <pokemon>`", inline=True)
        embed.add_field(name="Shiny Charm — 200", value="`!buy charm`\n`!charm`\nnext 10 catches 5% shiny", inline=True)
        embed.add_field(name="Master Ball — 500", value="`!buy masterball`\nrequired for legendaries", inline=True)
        embed.add_field(name="Potion — 40", value="`!buy potion`\n`!potion <pokemon>`\nfull heal", inline=True)
        embed.set_thumbnail(url="https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/poke-ball.png")
        await ctx.send(embed=embed)

    @commands.command()
    async def buy(self, ctx, item: str = None):
        if not item or item.lower() not in PRICES:
            items = "|".join(PRICES.keys())
            await ctx.send(f"Usage: `!buy {items}`")
            return
        item = item.lower()
        user = storage.ensure_user(ctx.author.id)
        cost = PRICES[item]
        if user["coins"] < cost:
            await ctx.send(f"Need {cost} coins. You have {user['coins']}.")
            return
        user["coins"] -= cost
        user["inventory"][item] = user["inventory"].get(item, 0) + 1
        storage.save()
        await ctx.send(f"Bought **{ITEM_NAMES[item]}** for {cost} coins. You have **{user['coins']}** left.")

    def _take_item(self, user, item):
        have = user.get("inventory", {}).get(item, 0)
        if have < 1:
            return False
        user["inventory"][item] = have - 1
        if user["inventory"][item] <= 0:
            user["inventory"].pop(item, None)
        return True

    def _refund(self, user, item):
        user.setdefault("inventory", {})[item] = user["inventory"].get(item, 0) + 1

    @commands.command()
    async def potion(self, ctx, *, name: str = None):
        """Fully heal a Pokémon."""
        if not name:
            await ctx.send("Usage: `!potion <pokemon>`")
            return
        user = storage.ensure_user(ctx.author.id)
        mon = find_owned(user, name)
        if not mon:
            await ctx.send(f"You don't have a {name}.")
            return
        if not self._take_item(user, "potion"):
            await ctx.send("You don't have a Potion. `!buy potion`")
            return

        # Clear any heal timer and mark as full HP
        mon.pop("heal_until", None)
        mon["current_hp"] = None  # None = full HP (calculated on the fly)
        storage.save()
        await ctx.send(f"**{mon['name']}** was fully healed!")

    # ------------------------------------------------------------------
    # Existing commands (unchanged)
    # ------------------------------------------------------------------
    @commands.command()
    async def candy(self, ctx, *, name: str = None):
        if not name:
            await ctx.send("Usage: `!candy <pokemon>`")
            return
        user = storage.data.get("users", {}).get(str(ctx.author.id))
        if not user or not user.get("pokemon"):
            await ctx.send("You don't have any Pokémon.")
            return
        mon = find_owned(user, name)
        if mon is None:
            await ctx.send(f"You don't have a {name}.")
            return
        if storage.mon_offered(mon):
            await ctx.send("That Pokémon is offered in a trade. `!cancel` the trade first.")
            return
        if not self._take_item(user, "candy"):
            await ctx.send("You don't have a Rare Candy. `!buy candy`")
            return
        old_name = mon["name"]
        mon["level"] = mon_level(user, mon) + CANDY_LEVELS
        storage.remember_species_level(user, old_name, mon["level"])
        evolved = None
        if mon["level"] >= 25:
            evo = storage.EVO_MAP.get(mon["name"])
            if evo and evo != mon["name"]:
                apply_evolution(user, mon, evo)
                evolved = evo
        storage.save()
        if evolved:
            await ctx.send(f"**{old_name}** grew to level **{mon['level']}** and evolved into **{evolved}**!")
        else:
            await ctx.send(f"**{mon['name']}** grew to level **{mon['level']}**!")

    @commands.command()
    async def stone(self, ctx, *, name: str = None):
        if not name:
            await ctx.send(
                "Usage: `!stone <pokemon>`\n"
                "Forms: `!stone eevee vaporeon`, `!stone gloom bellossom`, "
                "`!stone poliwhirl politoed`, `!stone slowpoke slowking`"
            )
            return
        user = storage.data.get("users", {}).get(str(ctx.author.id))
        if not user or not user.get("pokemon"):
            await ctx.send("You don't have any Pokémon.")
            return

        mon, new_name, error = stone_target(user, name)
        if error:
            await ctx.send(error)
            return
        if storage.mon_offered(mon):
            await ctx.send("That Pokémon is offered in a trade. `!cancel` the trade first.")
            return

        if not self._take_item(user, "stone"):
            await ctx.send("You don't have an Evolution Stone. `!buy stone`")
            return
        old = apply_evolution(user, mon, new_name)
        storage.save()
        await ctx.send(f"**{old}** evolved into **{new_name}**!")

    @commands.command()
    async def charm(self, ctx):
        user = storage.ensure_user(ctx.author.id)
        left = self._charm_charges(user)
        if left:
            word = "catch" if left == 1 else "catches"
            await ctx.send(f"Shiny Charm is already on. {left} {word} left.")
            return
        if not self._take_item(user, "charm"):
            await ctx.send("You don't have a Shiny Charm. `!buy charm`")
            return
        user["shiny_charm"] = CHARM_CATCHES
        storage.save()
        await ctx.send(
            f"Shiny Charm is on for your next **{CHARM_CATCHES}** catches that aren't already shiny. "
            f"Each one is {int(CHARM_SHINY_CHANCE * 100)}% to turn shiny. A natural shiny won't use a charge."
        )

    @commands.command()
    async def lure(self, ctx, element: str = None):
        if not hasattr(self.bot, "force_spawn"):
            await ctx.send("Lures aren't hooked up. The bot.py spawn hook is missing.")
            return
        element = element.lower() if element else None
        if element and element not in LURE_TYPES:
            await ctx.send("That's not a type. Example: `!lure fire`")
            return
        channel_id = ctx.channel.id
        if channel_id not in storage.spawn_channel_map():
            await ctx.send("Lures only work in a spawn channel.")
            return
        current = storage.data.get("spawns", {}).get(str(channel_id))
        if current and not current.get("caught"):
            await ctx.send("There's already a Pokémon in this channel.")
            return
        user = storage.ensure_user(ctx.author.id)
        item = "typelure" if element else "lure"
        if not self._take_item(user, item):
            if element:
                await ctx.send("You don't have a Type Lure. `!buy typelure`")
            else:
                await ctx.send("You don't have a Lure. `!buy lure`")
            return
        error = await self.bot.force_spawn(ctx.channel, element)
        if error:
            self._refund(user, item)
            storage.save()
            await ctx.send(error)
            return

    async def _late(self, ctx, window, item, label):
        user = storage.ensure_user(ctx.author.id)
        if not user.get("has_starter", False) and user.get("catches_without_starter", 0) >= 2:
            await ctx.send("Pick a starter with `!starter` before you can catch more.")
            return
        found = storage.get_late_catch(ctx.channel.id)
        if not found:
            parent_id = getattr(ctx.channel, "parent_id", None)
            if parent_id:
                found = storage.get_late_catch(parent_id)
        if not found:
            await ctx.send(f"No recent catch in this channel to use a {label} on.")
            return
        pokemon, at = found
        if pokemon["name"] in LEGENDARIES:
            await ctx.send("A legendary can only be caught once, with a Master Ball.")
            return
        if datetime.now(timezone.utc) - at > window:
            await ctx.send(f"Too late for a {label}.")
            return
        if not self._take_item(user, item):
            await ctx.send(f"You don't have a {label}. Buy one with `!buy {item}`.")
            return

        shiny = apply_shiny_charm(user, bool(pokemon.get("shiny", False)))

        mon, coins = grant_catch(user, pokemon["name"], pokemon["dex"], shiny)
        storage.save()

        shiny_text = "✨ **SHINY** " if shiny else ""
        embed = discord.Embed(
            description=(
                f"**{ctx.author.display_name}** used a {label} and caught {shiny_text}**{pokemon['name']}**!\n"
                f"+{coins} coins"
            ),
            color=0xFFD700 if shiny else 0xFF69B4,
        )
        embed.set_thumbnail(url=get_sprite(pokemon["dex"], shiny))
        await ctx.send(embed=embed)

    @commands.command()
    async def ball(self, ctx):
        await self._late(ctx, BALL_WINDOW, "ball", "Poké Ball")

    @commands.command()
    async def greatball(self, ctx):
        await self._late(ctx, GREAT_WINDOW, "greatball", "Great Ball")


async def setup(bot):
    await bot.add_cog(Shop(bot))