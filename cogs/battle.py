"""
Pokelarp battle cog.

Commands:
  !battle bot <pokemon>          — fight a random bot Pokémon
  !battle @user <pokemon>        — challenge another player
  !pick <pokemon>                — accept a challenge with a Pokémon
  !pick fav <pokemon>            — accept with a favorite of that species
"""

import math
import random
import discord
from discord.ext import commands

import cogs as storage
from cogs import (
    find_owned, mon_level, get_sprite, TYPES, BASE_STATS,
    POKEMON, NAME_TO_DEX, add_xp,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def max_hp(mon) -> int:
    base = mon.get("stats", {}).get("hp") or 50
    level = mon.get("level") or 1
    return math.floor((2 * base * level) / 100) + level + 10


def get_moves(mon) -> list[str]:
    moves = mon.get("moves") or []
    if moves:
        return moves[:4]
    types = TYPES.get(mon["name"], ["Normal"])
    t = types[0].lower()
    fallback = {
        "fire": ["Ember", "Tackle", "Growl", "Scratch"],
        "water": ["Water Gun", "Tackle", "Tail Whip", "Scratch"],
        "grass": ["Vine Whip", "Tackle", "Growl", "Scratch"],
        "electric": ["Thunder Shock", "Tackle", "Growl", "Quick Attack"],
        "normal": ["Tackle", "Scratch", "Growl", "Quick Attack"],
    }
    return fallback.get(t, ["Tackle", "Scratch", "Growl", "Quick Attack"])


def calc_damage(attacker_level: int, move_power: int, atk: int, defense: int) -> int:
    if move_power <= 0:
        return 0
    damage = (((2 * attacker_level / 5 + 2) * move_power * (atk / max(defense, 1))) / 35) + 2
    return max(1, int(damage * random.uniform(0.85, 1.0)))


MOVE_POWER = {
    "tackle": 40, "scratch": 40, "ember": 40, "water gun": 40,
    "vine whip": 45, "thunder shock": 40, "quick attack": 40,
    "headbutt": 70, "slam": 80, "body slam": 85, "slash": 70,
    "growl": 0, "tail whip": 0, "leer": 0,
}


def try_learn_move(mon) -> str | None:
    all_moves = mon.get("moves") or []
    if len(all_moves) <= 4:
        return None
    current = set(get_moves(mon))
    available = [m for m in all_moves if m not in current]
    if not available or random.random() > 0.4:
        return None
    return random.choice(available)


def find_real_mon(user, mon):
    """Find the actual mon object in the user's list by id."""
    for m in user.get("pokemon", []):
        if m.get("id") == mon.get("id"):
            return m
    return mon


# ---------------------------------------------------------------------------
# Challenge View
# ---------------------------------------------------------------------------

class ChallengeView(discord.ui.View):
    def __init__(self, challenger_id: int, opponent: discord.Member, challenger_mon: dict, timeout=60):
        super().__init__(timeout=timeout)
        self.challenger_id = challenger_id
        self.opponent = opponent
        self.challenger_mon = challenger_mon
        self.message = None
        self.accepted = False

    async def on_timeout(self):
        if self.message and not self.accepted:
            await self.message.edit(content="Challenge timed out.", view=None)

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.green)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            await interaction.response.send_message("This challenge isn't for you.", ephemeral=True)
            return
        self.accepted = True
        await interaction.response.send_message(
            f"{self.opponent.mention}, which Pokémon do you want to use?\n"
            f"`!pick <pokemon>` or `!pick fav <pokemon>`",
        )
        cog = interaction.client.get_cog("Battle")
        if cog:
            cog.pending[self.opponent.id] = {
                "challenger_id": self.challenger_id,
                "challenger_mon": self.challenger_mon,
                "channel": interaction.channel,
            }
        await self.message.edit(view=None)
        self.stop()

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.red)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            await interaction.response.send_message("This challenge isn't for you.", ephemeral=True)
            return
        await interaction.response.edit_message(content="Challenge declined.", view=None)
        self.stop()


# ---------------------------------------------------------------------------
# Battle View
# ---------------------------------------------------------------------------

class BattleView(discord.ui.View):
    def __init__(self, battle: dict, timeout=180):
        super().__init__(timeout=timeout)
        self.battle = battle
        self.message = None

    async def on_timeout(self):
        if self.message:
            await self.message.edit(content="Battle timed out.", view=None)

    def make_buttons(self):
        self.clear_items()
        moves = get_moves(self.battle["player_mon"])
        for i, move in enumerate(moves):
            btn = discord.ui.Button(label=move, style=discord.ButtonStyle.primary, custom_id=f"move_{i}")
            btn.callback = self.move_callback
            self.add_item(btn)
        flee = discord.ui.Button(label="Flee", style=discord.ButtonStyle.danger, custom_id="flee")
        flee.callback = self.flee_callback
        self.add_item(flee)

    async def move_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.battle["player_id"]:
            await interaction.response.send_message("Not your battle.", ephemeral=True)
            return
        idx = int(interaction.data["custom_id"].split("_")[1])
        moves = get_moves(self.battle["player_mon"])
        move = moves[idx] if idx < len(moves) else "Tackle"
        await self.do_turn(interaction, move)

    async def flee_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.battle["player_id"]:
            await interaction.response.send_message("Not your battle.", ephemeral=True)
            return
        await interaction.response.edit_message(content="You fled!", view=None, embed=None)
        self.stop()

    async def do_turn(self, interaction: discord.Interaction, player_move: str):
        b = self.battle
        p_mon = b["player_mon"]
        o_mon = b["opponent_mon"]

        power = MOVE_POWER.get(player_move.lower(), 45)
        p_atk = p_mon.get("stats", {}).get("atk", 50)
        o_def = o_mon.get("stats", {}).get("def", 50)
        dmg = calc_damage(p_mon.get("level", 1), power, p_atk, o_def)
        b["opponent_hp"] = max(0, b["opponent_hp"] - dmg)
        log = f"**{p_mon['name']}** used **{player_move}**! ({dmg} damage)\n"

        if b["opponent_hp"] <= 0:
            reward = await self.give_rewards(b)
            log += f"**{o_mon['name']}** fainted! You win!\n{reward}"
            await interaction.response.edit_message(content=log, view=None, embed=None)
            self.stop()
            return

        o_moves = get_moves(o_mon)
        o_move = random.choice(o_moves)
        o_power = MOVE_POWER.get(o_move.lower(), 45)
        o_atk = o_mon.get("stats", {}).get("atk", 50)
        p_def = p_mon.get("stats", {}).get("def", 50)
        o_dmg = calc_damage(o_mon.get("level", 1), o_power, o_atk, p_def)
        b["player_hp"] = max(0, b["player_hp"] - o_dmg)
        log += f"**{o_mon['name']}** used **{o_move}**! ({o_dmg} damage)"

        if b["player_hp"] <= 0:
            log += f"\n**{p_mon['name']}** fainted! You lose."
            await interaction.response.edit_message(content=log, view=None, embed=None)
            self.stop()
            return

        embed = self.make_embed()
        await interaction.response.edit_message(content=log, embed=embed, view=self)

    async def give_rewards(self, battle: dict) -> str:
        user = storage.data["users"].get(str(battle["player_id"]))
        if not user:
            return ""

        real_mon = find_real_mon(user, battle["player_mon"])
        xp_gain = 20 + (battle["opponent_mon"].get("level", 1) * 5)
        leveled, evolved = add_xp(user, real_mon, xp_gain)

        lines = [f"+{xp_gain} XP"]
        if leveled:
            lines.append(f"**{real_mon['name']}** grew to level **{real_mon.get('level')}**!")
            new_move = try_learn_move(real_mon)
            if new_move:
                current = get_moves(real_mon)
                if len(current) >= 4:
                    old = random.choice(current)
                    real_mon["moves"] = [new_move if m == old else m for m in real_mon.get("moves", [])]
                    lines.append(f"It forgot **{old}** and learned **{new_move}**!")
                else:
                    real_mon.setdefault("moves", []).append(new_move)
                    lines.append(f"It learned **{new_move}**!")
        if evolved:
            lines.append(f"It evolved into **{evolved}**!")

        storage.save()
        return "\n".join(lines)

    def make_embed(self):
        b = self.battle
        p = b["player_mon"]
        o = b["opponent_mon"]
        embed = discord.Embed(title="Battle", color=0xFF69B4)
        embed.add_field(
            name=f"{p['name']} (Lv.{p.get('level', 1)})",
            value=f"HP: {b['player_hp']}/{max_hp(p)}",
            inline=True,
        )
        embed.add_field(
            name=f"{o['name']} (Lv.{o.get('level', 1)})",
            value=f"HP: {b['opponent_hp']}/{max_hp(o)}",
            inline=True,
        )
        return embed


# ---------------------------------------------------------------------------
# Cog
# ---------------------------------------------------------------------------

class Battle(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending = {}

    def _make_bot_mon(self, level: int):
        name = random.choice(POKEMON)
        stats_tup = BASE_STATS.get(name, (50, 50, 50, 50, 50, 50))
        return {
            "name": name,
            "dex": NAME_TO_DEX.get(name, 1),
            "level": max(1, level),
            "stats": {
                "hp": stats_tup[0], "atk": stats_tup[1], "def": stats_tup[2],
                "spa": stats_tup[3], "spd": stats_tup[4], "spe": stats_tup[5],
            },
        }

    async def start_battle(self, channel, player_id, player_mon, opp_mon, opp_name):
        battle = {
            "player_id": player_id,
            "player_mon": player_mon,
            "player_hp": player_mon.get("current_hp") or max_hp(player_mon),
            "opponent_mon": opp_mon,
            "opponent_hp": max_hp(opp_mon),
            "opponent_name": opp_name,
        }
        view = BattleView(battle)
        view.make_buttons()
        embed = view.make_embed()
        msg = await channel.send(
            f"**{player_mon['name']}** vs **{opp_name}'s {opp_mon['name']}**\nChoose a move:",
            embed=embed,
            view=view,
        )
        view.message = msg

    @commands.command()
    async def battle(self, ctx, *, args: str = None):
        user = storage.ensure_user(ctx.author.id)
        if not user.get("pokemon"):
            await ctx.send("You don't have any Pokémon.")
            return

        if not args:
            await ctx.send("Usage: `!battle bot <pokemon>` or `!battle @user <pokemon>`")
            return

        # Bot fight
        if not ctx.message.mentions:
            parts = args.split(maxsplit=1)
            if parts[0].lower() != "bot" or len(parts) < 2:
                await ctx.send("Usage: `!battle bot <pokemon>`")
                return
            pokemon_name = parts[1]
            player_mon = find_owned(user, pokemon_name)
            if not player_mon:
                await ctx.send(f"You don't have a **{pokemon_name}**.")
                return
            opp_mon = self._make_bot_mon(player_mon.get("level", 5))
            await self.start_battle(ctx.channel, ctx.author.id, player_mon, opp_mon, "Bot")
            return

        # PvP
        opponent = ctx.message.mentions[0]
        if opponent.id == ctx.author.id or opponent.bot:
            await ctx.send("Use `!battle bot <pokemon>` for a bot fight.")
            return

        content = ctx.message.content
        after = content.split(">", 1)
        pokemon_name = after[1].strip() if len(after) > 1 else None
        if not pokemon_name:
            await ctx.send("You must pick a Pokémon.\nUsage: `!battle @user pikachu`")
            return

        player_mon = find_owned(user, pokemon_name)
        if not player_mon:
            await ctx.send(f"You don't have a **{pokemon_name}**.")
            return

        opp_user = storage.ensure_user(opponent.id)
        if not opp_user.get("pokemon"):
            await ctx.send("That user has no Pokémon.")
            return

        view = ChallengeView(ctx.author.id, opponent, player_mon)
        msg = await ctx.send(
            f"{opponent.mention}, **{ctx.author.display_name}** challenges you to a battle with their **{player_mon['name']}**!\n"
            f"Do you accept?",
            view=view,
        )
        view.message = msg

    @commands.command()
    async def pick(self, ctx, *, args: str = None):
        """!pick <pokemon>  or  !pick fav <pokemon>"""
        if ctx.author.id not in self.pending:
            await ctx.send("You don't have a pending challenge.")
            return
        if not args:
            await ctx.send("Usage: `!pick <pokemon>` or `!pick fav <pokemon>`")
            return

        data = self.pending[ctx.author.id]
        user = storage.ensure_user(ctx.author.id)

        parts = args.split(maxsplit=1)
        use_fav = parts[0].lower() in ("fav", "favorite", "favs")
        pokemon_name = parts[1] if use_fav and len(parts) > 1 else args

        mon = None
        if use_fav:
            for m in user.get("pokemon", []):
                if m.get("favorite") and m["name"].lower() == pokemon_name.lower():
                    mon = m
                    break
            if not mon:
                await ctx.send(f"You don't have a favorite **{pokemon_name}**.")
                return
        else:
            mon = find_owned(user, pokemon_name)
            if not mon:
                await ctx.send(f"You don't have a **{pokemon_name}**.")
                return

        self.pending.pop(ctx.author.id, None)

        await self.start_battle(
            data["channel"],
            data["challenger_id"],
            data["challenger_mon"],
            mon,
            ctx.author.display_name,
        )


async def setup(bot):
    await bot.add_cog(Battle(bot))