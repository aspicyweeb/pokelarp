"""
Pokelarp battle cog – teams, auto-switch, HP persistence.

Commands:
  !battle bot
  !battle bot <pokemon>
  !battle @user
  !battle @user <pokemon>
  !pick <pokemon>
  !pick fav <pokemon>
  !team / !team add / !team remove / !team clear
  !hp <pokemon>
  !fainted
"""

import math
import random
import discord
from discord.ext import commands

import cogs as storage
from cogs import (
    find_owned, TYPES, BASE_STATS,
    POKEMON, NAME_TO_DEX, add_xp,
)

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

MOVE_DATA = {
    "tackle": ("physical", 40), "scratch": ("physical", 40),
    "quick attack": ("physical", 40), "headbutt": ("physical", 70),
    "slam": ("physical", 80), "body slam": ("physical", 85),
    "slash": ("physical", 70), "ember": ("special", 40),
    "water gun": ("special", 40), "vine whip": ("physical", 45),
    "thunder shock": ("special", 40), "growl": ("status", 0),
    "tail whip": ("status", 0), "leer": ("status", 0),
}

def calc_damage(level: int, power: int, atk: int, defense: int) -> int:
    if power <= 0:
        return 0
    damage = (((2 * level / 5 + 2) * power * (atk / max(defense, 1))) / 35) + 2
    return max(1, int(damage * random.uniform(0.85, 1.0)))

def get_attack_stat(mon, category: str) -> int:
    stats = mon.get("stats", {})
    return stats.get("spa", 50) if category == "special" else stats.get("atk", 50)

def get_defense_stat(mon, category: str) -> int:
    stats = mon.get("stats", {})
    return stats.get("spd", 50) if category == "special" else stats.get("def", 50)

def is_fainted(mon) -> bool:
    hp = mon.get("current_hp")
    return hp is not None and hp <= 0

def hp_bar(current: int, maximum: int) -> str:
    current = max(0, current)
    if current <= 0:
        return f"Fainted ({current}/{maximum})"
    return f"{current}/{maximum}"

def try_learn_move(mon) -> str | None:
    all_moves = mon.get("moves") or []
    if len(all_moves) <= 4:
        return None
    current = set(get_moves(mon))
    available = [m for m in all_moves if m not in current]
    if not available or random.random() > 0.35:
        return None
    return random.choice(available)

def find_real_mon(user, mon):
    for m in user.get("pokemon", []):
        if m.get("id") == mon.get("id"):
            return m
    return mon

def get_next_healthy_team_mon(user, exclude_id=None):
    """Return the next healthy team mon, skipping the excluded one."""
    team_ids = user.get("team", [])
    mons = {m.get("id"): m for m in user.get("pokemon", []) if m.get("id")}
    for mid in team_ids:
        if mid == exclude_id:
            continue
        mon = mons.get(mid)
        if mon and not is_fainted(mon):
            return mon
    return None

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
            f"`!pick <pokemon>` or `!pick fav <pokemon>`"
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

class BattleView(discord.ui.View):
    def __init__(self, battle: dict, timeout=180):
        super().__init__(timeout=timeout)
        self.battle = battle
        self.message = None
        self.current_turn = battle["player_id"]

    async def on_timeout(self):
        if self.message:
            await self.message.edit(content="Battle timed out.", view=None)

    def make_buttons(self):
        self.clear_items()
        is_player = self.current_turn == self.battle["player_id"]
        mon = self.battle["player_mon"] if is_player else self.battle["opponent_mon"]
        prefix = "p" if is_player else "o"
        moves = get_moves(mon)
        style = discord.ButtonStyle.success if is_player else discord.ButtonStyle.secondary
        for i, move in enumerate(moves):
            btn = discord.ui.Button(label=move, style=style, custom_id=f"{prefix}_{i}")
            btn.callback = self.move_callback
            self.add_item(btn)
        flee = discord.ui.Button(label="Flee", style=discord.ButtonStyle.danger, custom_id="flee")
        flee.callback = self.flee_callback
        self.add_item(flee)

    async def move_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.current_turn:
            await interaction.response.send_message("Not your turn.", ephemeral=True)
            return
        custom_id = interaction.data["custom_id"]
        if custom_id == "flee":
            return
        side, idx_str = custom_id.split("_")
        idx = int(idx_str)
        mon = self.battle["player_mon"] if side == "p" else self.battle["opponent_mon"]
        moves = get_moves(mon)
        move = moves[idx] if idx < len(moves) else "Tackle"
        await self.do_turn(interaction, move, side)

    async def flee_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.current_turn:
            await interaction.response.send_message("Not your turn.", ephemeral=True)
            return
        await interaction.response.edit_message(content="You fled!", view=None, embed=None)
        self.stop()

    async def _try_switch(self, user_id: int, fainted_mon: dict) -> dict | None:
        """Try to switch to the next healthy team mon. Returns the new mon or None."""
        user = storage.data["users"].get(str(user_id))
        if not user:
            return None
        return get_next_healthy_team_mon(user, exclude_id=fainted_mon.get("id"))

    async def do_turn(self, interaction: discord.Interaction, move: str, side: str):
        b = self.battle
        is_player = side == "p"
        attacker = b["player_mon"] if is_player else b["opponent_mon"]
        defender = b["opponent_mon"] if is_player else b["player_mon"]
        def_hp_key = "opponent_hp" if is_player else "player_hp"

        if (is_player and b["player_hp"] <= 0) or (not is_player and b["opponent_hp"] <= 0):
            await interaction.response.send_message("That Pokémon is fainted!", ephemeral=True)
            return

        category, power = MOVE_DATA.get(move.lower(), ("physical", 40))
        atk = get_attack_stat(attacker, category)
        defense = get_defense_stat(defender, category)
        dmg = calc_damage(attacker.get("level", 1), power, atk, defense)

        b[def_hp_key] = max(0, b[def_hp_key] - dmg)
        log = f"**{attacker['name']}** used **{move}**! ({dmg} damage)\n"

        if b[def_hp_key] <= 0:
            # Save the fainted mon
            if is_player:
                self._save_hp(b["player_id"], b["player_mon"], b["player_hp"])
                if b.get("opponent_id"):
                    self._save_hp(b["opponent_id"], b["opponent_mon"], b["opponent_hp"])
                reward = await self.give_rewards(b)
                log += f"**{defender['name']}** fainted! You win!\n{reward}"
                await interaction.response.edit_message(content=log, view=None, embed=None)
                self.stop()
                return
            else:
                # Player's mon fainted — try team switch
                self._save_hp(b["player_id"], b["player_mon"], 0)
                next_mon = await self._try_switch(b["player_id"], b["player_mon"])
                if next_mon:
                    b["player_mon"] = next_mon
                    b["player_hp"] = next_mon.get("current_hp") if next_mon.get("current_hp") is not None else max_hp(next_mon)
                    log += f"**{attacker['name']}** fainted! Switched to **{next_mon['name']}**!\n"
                    self.make_buttons()
                    embed = self.make_embed()
                    await interaction.response.edit_message(content=log + "**Your turn** — pick a move", embed=embed, view=self)
                    return
                log += f"**{defender['name']}** fainted! You lose."
                await interaction.response.edit_message(content=log, view=None, embed=None)
                self.stop()
                return

        # Bot auto-attack
        if not b.get("opponent_id") and is_player:
            o_mon = b["opponent_mon"]
            o_moves = get_moves(o_mon)
            o_move = random.choice(o_moves)
            o_cat, o_power = MOVE_DATA.get(o_move.lower(), ("physical", 40))
            o_atk = get_attack_stat(o_mon, o_cat)
            p_def = get_defense_stat(b["player_mon"], o_cat)
            o_dmg = calc_damage(o_mon.get("level", 1), o_power, o_atk, p_def)
            b["player_hp"] = max(0, b["player_hp"] - o_dmg)
            log += f"**{o_mon['name']}** used **{o_move}**! ({o_dmg} damage)\n"

            if b["player_hp"] <= 0:
                self._save_hp(b["player_id"], b["player_mon"], 0)
                next_mon = await self._try_switch(b["player_id"], b["player_mon"])
                if next_mon:
                    b["player_mon"] = next_mon
                    b["player_hp"] = next_mon.get("current_hp") if next_mon.get("current_hp") is not None else max_hp(next_mon)
                    log += f"**{b['player_mon']['name']}** fainted! Switched to **{next_mon['name']}**!\n"
                    self.make_buttons()
                    embed = self.make_embed()
                    await interaction.response.edit_message(content=log + "**Your turn** — pick a move", embed=embed, view=self)
                    return
                log += f"**{b['player_mon']['name']}** fainted! You lose."
                await interaction.response.edit_message(content=log, view=None, embed=None)
                self.stop()
                return

        if b.get("opponent_id"):
            self.current_turn = b["opponent_id"] if is_player else b["player_id"]

        self.make_buttons()
        embed = self.make_embed()
        turn_msg = "**Your turn** — pick a move" if self.current_turn == interaction.user.id else "**Opponent's turn**"
        await interaction.response.edit_message(content=log + turn_msg, embed=embed, view=self)

    def _save_hp(self, user_id, mon, hp):
        if not mon.get("id"):
            return
        user = storage.data["users"].get(str(user_id))
        if not user:
            return
        for m in user.get("pokemon", []):
            if m.get("id") == mon.get("id"):
                m["current_hp"] = hp
                break
        storage.save()

    async def give_rewards(self, battle: dict) -> str:
        user = storage.data["users"].get(str(battle["player_id"]))
        if not user:
            return ""
        real_mon = find_real_mon(user, battle["player_mon"])
        xp_gain = 25 + (battle["opponent_mon"].get("level", 1) * 6)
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
            value=f"HP: {hp_bar(b['player_hp'], max_hp(p))}",
            inline=True,
        )
        embed.add_field(
            name=f"{o['name']} (Lv.{o.get('level', 1)})",
            value=f"HP: {hp_bar(b['opponent_hp'], max_hp(o))}",
            inline=True,
        )
        return embed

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

    async def start_battle(self, channel, player_id, player_mon, opp_mon, opp_name, opponent_id=None):
        battle = {
            "player_id": player_id,
            "player_mon": player_mon,
            "player_hp": player_mon.get("current_hp") if player_mon.get("current_hp") is not None else max_hp(player_mon),
            "opponent_mon": opp_mon,
            "opponent_hp": opp_mon.get("current_hp") if opp_mon.get("current_hp") is not None else max_hp(opp_mon),
            "opponent_name": opp_name,
            "opponent_id": opponent_id,
        }
        view = BattleView(battle)
        view.make_buttons()
        embed = view.make_embed()
        msg = await channel.send(
            f"**{player_mon['name']}** vs **{opp_name}'s {opp_mon['name']}**\n**Your turn** — pick a move",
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

        if not ctx.message.mentions:
            pokemon_name = None
            if args:
                parts = args.split(maxsplit=1)
                if parts[0].lower() == "bot":
                    pokemon_name = parts[1] if len(parts) > 1 else None
                else:
                    await ctx.send("Usage: `!battle bot` or `!battle bot <pokemon>`")
                    return
            mon = find_owned(user, pokemon_name) if pokemon_name else get_next_healthy_team_mon(user)
            if not mon:
                await ctx.send("No healthy Pokémon available. Name one or set a team with `!team add`.")
                return
            if is_fainted(mon):
                await ctx.send(f"**{mon['name']}** is fainted! Heal it with `!potion {mon['name']}`.")
                return
            opp = self._make_bot_mon(mon.get("level", 5))
            await self.start_battle(ctx.channel, ctx.author.id, mon, opp, "Bot")
            return

        opponent = ctx.message.mentions[0]
        if opponent.id == ctx.author.id or opponent.bot:
            await ctx.send("Use `!battle bot` for bot fights.")
            return

        content = ctx.message.content
        after = content.split(">", 1)
        pokemon_name = after[1].strip() if len(after) > 1 else None

        mon = find_owned(user, pokemon_name) if pokemon_name else get_next_healthy_team_mon(user)
        if not mon:
            await ctx.send("You must pick a Pokémon or set a team.\nUsage: `!battle @user <pokemon>`")
            return
        if is_fainted(mon):
            await ctx.send(f"**{mon['name']}** is fainted! Heal it first.")
            return

        view = ChallengeView(ctx.author.id, opponent, mon)
        msg = await ctx.send(
            f"{opponent.mention}, **{ctx.author.display_name}** challenges you with **{mon['name']}**!",
            view=view,
        )
        view.message = msg

    @commands.command()
    async def pick(self, ctx, *, args: str = None):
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
        name = parts[1] if use_fav and len(parts) > 1 else args

        mon = None
        if use_fav:
            for m in user.get("pokemon", []):
                if m.get("favorite") and m["name"].lower() == name.lower():
                    mon = m
                    break
            if not mon:
                await ctx.send(f"You don't have a favorite **{name}**.")
                return
        else:
            mon = find_owned(user, name)
            if not mon:
                await ctx.send(f"You don't have a **{name}**.")
                return

        if is_fainted(mon):
            await ctx.send(f"**{mon['name']}** is fainted! Pick a different one.")
            return

        self.pending.pop(ctx.author.id, None)
        await self.start_battle(
            data["channel"],
            data["challenger_id"],
            data["challenger_mon"],
            mon,
            ctx.author.display_name,
            opponent_id=ctx.author.id,
        )

    @commands.command()
    async def team(self, ctx, action: str = None, *, name: str = None):
        user = storage.ensure_user(ctx.author.id)
        team = user.setdefault("team", [])

        if not action:
            if not team:
                await ctx.send("No team set. Use `!team add <pokemon>`")
                return
            mons = {m.get("id"): m for m in user.get("pokemon", []) if m.get("id")}
            lines = []
            for i, mid in enumerate(team, 1):
                mon = mons.get(mid)
                if not mon:
                    continue
                cur = mon.get("current_hp")
                mx = max_hp(mon)
                hp = "Fainted" if cur is not None and cur <= 0 else f"{cur or mx}/{mx}"
                lines.append(f"{i}. **{mon['name']}** — {hp}")
            embed = discord.Embed(title="Your Team", description="\n".join(lines) or "Empty", color=0xFF69B4)
            await ctx.send(embed=embed)
            return

        action = action.lower()
        if action == "clear":
            user["team"] = []
            storage.save()
            await ctx.send("Team cleared.")
            return

        if action in ("add", "remove") and not name:
            await ctx.send("Usage: `!team add <pokemon>` or `!team remove <pokemon>`")
            return

        mon = find_owned(user, name) if name else None
        if not mon or not mon.get("id"):
            await ctx.send(f"You don't have a {name}." if name else "Usage error.")
            return

        mid = mon["id"]
        if action == "add":
            if mid in team:
                await ctx.send("Already on your team.")
                return
            if len(team) >= 6:
                await ctx.send("Team is full (max 6).")
                return
            team.append(mid)
            storage.save()
            await ctx.send(f"Added **{mon['name']}** to your team.")
        elif action == "remove":
            if mid not in team:
                await ctx.send("Not on your team.")
                return
            team.remove(mid)
            storage.save()
            await ctx.send(f"Removed **{mon['name']}** from your team.")
        else:
            await ctx.send("Usage: `!team` · `!team add <pokemon>` · `!team remove <pokemon>` · `!team clear`")

    @commands.command()
    async def hp(self, ctx, *, name: str = None):
        if not name:
            await ctx.send("Usage: `!hp <pokemon>`")
            return
        user = storage.ensure_user(ctx.author.id)
        mon = find_owned(user, name)
        if not mon:
            await ctx.send(f"You don't have a {name}.")
            return
        mx = max_hp(mon)
        cur = mon.get("current_hp")
        if cur is None:
            cur = mx
        await ctx.send(f"**{mon['name']}** — HP: **{hp_bar(cur, mx)}**")

    @commands.command()
    async def fainted(self, ctx):
        user = storage.ensure_user(ctx.author.id)
        fainted = []
        for mon in user.get("pokemon", []):
            if is_fainted(mon):
                mx = max_hp(mon)
                fainted.append(f"**{mon['name']}** — Fainted ({mon.get('current_hp', 0)}/{mx})")
        if not fainted:
            await ctx.send("None of your Pokémon are fainted.")
            return
        embed = discord.Embed(
            title=f"{ctx.author.display_name}'s Fainted Pokémon",
            description="\n".join(fainted[:25]),
            color=0xFF0000,
        )
        if len(fainted) > 25:
            embed.set_footer(text=f"Showing 25 of {len(fainted)}")
        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Battle(bot))