"""
Pokelarp battle cog.

Commands:
  !battle            — fight the bot
  !battle @user      — challenge another player
"""

import math
import random
import discord
from discord.ext import commands
from datetime import datetime, timezone

import cogs as storage
from cogs import find_owned, mon_level, get_sprite, TYPES, BASE_STATS


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def max_hp(mon) -> int:
    """Calculate max HP from base stats + level (Gen 3+ formula, 0 IV/EV)."""
    base = mon.get("stats", {}).get("hp") or 50
    level = mon.get("level") or 1
    return math.floor((2 * base * level) / 100) + level + 10


def get_moves(mon) -> list[str]:
    """Return up to 4 moves. Prefer backfilled real moves."""
    moves = mon.get("moves") or []
    if moves:
        return moves[:4]
    # fallback by type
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
    """Simple Gen 3+ style damage (no STAB/crit/random yet)."""
    if move_power <= 0:
        return 0
    damage = (((2 * attacker_level / 5 + 2) * move_power * atk / defense) / 50) + 2
    return max(1, int(damage))


# Rough power for common moves (extend as needed)
MOVE_POWER = {
    "tackle": 40, "scratch": 40, "ember": 40, "water gun": 40,
    "vine whip": 45, "thunder shock": 40, "quick attack": 40,
    "growl": 0, "tail whip": 0,
}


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

        # Player attacks
        power = MOVE_POWER.get(player_move.lower(), 40)
        p_atk = p_mon.get("stats", {}).get("atk", 50)
        o_def = o_mon.get("stats", {}).get("def", 50)
        dmg = calc_damage(p_mon.get("level", 1), power, p_atk, o_def)
        b["opponent_hp"] = max(0, b["opponent_hp"] - dmg)
        log = f"**{p_mon['name']}** used **{player_move}**! ({dmg} damage)\n"

        if b["opponent_hp"] <= 0:
            log += f"**{o_mon['name']}** fainted! You win!"
            await interaction.response.edit_message(content=log, view=None, embed=None)
            self.stop()
            return

        # Opponent attacks (random move)
        o_moves = get_moves(o_mon)
        o_move = random.choice(o_moves)
        o_power = MOVE_POWER.get(o_move.lower(), 40)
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

        # Update embed
        embed = self.make_embed()
        await interaction.response.edit_message(content=log, embed=embed, view=self)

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
        self.active = {}  # user_id -> battle dict

    @commands.command()
    async def battle(self, ctx, opponent: discord.Member = None):
        """Start a battle. !battle or !battle @user"""
        user = storage.ensure_user(ctx.author.id)
        if not user.get("pokemon"):
            await ctx.send("You don't have any Pokémon.")
            return

        # Pick first non-fainted mon (or first mon)
        player_mon = None
        for mon in user["pokemon"]:
            if mon.get("current_hp", max_hp(mon)) > 0:
                player_mon = mon
                break
        if not player_mon:
            player_mon = user["pokemon"][0]

        # Opponent
        if opponent and opponent.id != ctx.author.id and not opponent.bot:
            opp_user = storage.ensure_user(opponent.id)
            if not opp_user.get("pokemon"):
                await ctx.send("That user has no Pokémon.")
                return
            opp_mon = opp_user["pokemon"][0]
            opp_name = opponent.display_name
        else:
            # vs bot — random mon from the list
            from cogs import POKEMON
            name = random.choice(POKEMON)
            dex = storage.NAME_TO_DEX.get(name, 1)
            opp_mon = {
                "name": name,
                "dex": dex,
                "level": player_mon.get("level", 5),
                "stats": dict(zip(["hp", "atk", "def", "spa", "spd", "spe"], BASE_STATS.get(name, (50,)*6))),
            }
            opp_name = "Bot"

        battle = {
            "player_id": ctx.author.id,
            "player_mon": player_mon,
            "player_hp": player_mon.get("current_hp") or max_hp(player_mon),
            "opponent_mon": opp_mon,
            "opponent_hp": max_hp(opp_mon),
            "opponent_name": opp_name,
        }

        view = BattleView(battle)
        view.make_buttons()
        embed = view.make_embed()
        msg = await ctx.send(
            f"**{ctx.author.display_name}** vs **{opp_name}**\nChoose a move:",
            embed=embed,
            view=view,
        )
        view.message = msg


async def setup(bot):
    await bot.add_cog(Battle(bot))