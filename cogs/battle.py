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


def speed_stat(mon) -> int:
    raw = (mon.get("stats") or {}).get("spe")
    return 50 if raw is None else int(raw)


def blank_stages() -> dict:
    return {"atk": 0, "def": 0, "spa": 0, "spd": 0}


def stage_mult(stage: int) -> float:
    stage = max(-6, min(6, int(stage)))
    if stage >= 0:
        return (2 + stage) / 2
    return 2 / (2 - stage)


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

STATUS_EFFECT = {
    "growl": ("atk", -1),
    "tail whip": ("def", -1),
    "leer": ("def", -1),
}

STAT_LABEL = {
    "atk": "Attack",
    "def": "Defense",
    "spa": "Sp. Atk",
    "spd": "Sp. Def",
}


def calc_damage(level: int, power: int, atk: int, defense: int) -> int:
    if power <= 0:
        return 0
    damage = (((2 * level / 5 + 2) * power * (atk / max(defense, 1))) / 35) + 2
    return max(1, int(damage * random.uniform(0.85, 1.0)))


def get_attack_stat(mon, category: str, stages: dict) -> int:
    key = "spa" if category == "special" else "atk"
    base = (mon.get("stats") or {}).get(key, 50)
    return max(1, int(base * stage_mult(stages.get(key, 0))))


def get_defense_stat(mon, category: str, stages: dict) -> int:
    key = "spd" if category == "special" else "def"
    base = (mon.get("stats") or {}).get(key, 50)
    return max(1, int(base * stage_mult(stages.get(key, 0))))


def is_fainted(mon) -> bool:
    hp = mon.get("current_hp")
    return hp is not None and hp <= 0


def hp_bar(current: int, maximum: int) -> str:
    current = max(0, current)
    if current <= 0:
        return f"Fainted ({current}/{maximum})"
    return f"{current}/{maximum}"


def try_learn_move(mon) -> str | None:
    all_moves = list(mon.get("moves") or [])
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


def current_or_full(mon) -> int:
    hp = mon.get("current_hp")
    return max_hp(mon) if hp is None else max(0, int(hp))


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
        self._persist()
        if self.message:
            await self.message.edit(content="Battle timed out. HP was saved.", view=None)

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
        self._persist()
        await interaction.response.edit_message(
            content=f"**{interaction.user.display_name}** fled. HP was saved.",
            view=None,
            embed=None,
        )
        self.stop()

    def _stages_for(self, is_player: bool) -> dict:
        key = "player_stages" if is_player else "opponent_stages"
        return self.battle[key]

    def _apply_move(self, attacker_is_player: bool, move: str):
        b = self.battle
        attacker = b["player_mon"] if attacker_is_player else b["opponent_mon"]
        defender = b["opponent_mon"] if attacker_is_player else b["player_mon"]
        hp_key = "opponent_hp" if attacker_is_player else "player_hp"
        category, power = MOVE_DATA.get(move.lower(), ("physical", 40))
        if category == "status":
            stat, delta = STATUS_EFFECT.get(move.lower(), (None, 0))
            if not stat:
                return f"**{attacker['name']}** used **{move}**!\n", False
            stages = self._stages_for(not attacker_is_player)
            cur = stages.get(stat, 0)
            if (delta < 0 and cur <= -6) or (delta > 0 and cur >= 6):
                return f"**{attacker['name']}** used **{move}**! It didn't work.\n", False
            stages[stat] = cur + delta
            direction = "fell" if delta < 0 else "rose"
            return (
                f"**{attacker['name']}** used **{move}**! "
                f"**{defender['name']}**'s {STAT_LABEL[stat]} {direction}!\n"
            ), False
        atk = get_attack_stat(attacker, category, self._stages_for(attacker_is_player))
        defense = get_defense_stat(defender, category, self._stages_for(not attacker_is_player))
        dmg = calc_damage(attacker.get("level", 1), power, atk, defense)
        b[hp_key] = max(0, b[hp_key] - dmg)
        return f"**{attacker['name']}** used **{move}**! ({dmg} damage)\n", b[hp_key] <= 0

    async def _switch(self, user_id, fainted_mon, side: str):
        if not user_id:
            return None
        self._save_hp(user_id, fainted_mon, 0)
        user = storage.data.get("users", {}).get(str(user_id), {})
        nxt = get_next_healthy_team_mon(user, exclude_id=fainted_mon.get("id"))
        if not nxt:
            return None
        hp = current_or_full(nxt)
        if side == "player":
            self.battle["player_mon"] = nxt
            self.battle["player_hp"] = hp
            self.battle["player_stages"] = blank_stages()
        else:
            self.battle["opponent_mon"] = nxt
            self.battle["opponent_hp"] = hp
            self.battle["opponent_stages"] = blank_stages()
        self.current_turn = user_id
        return nxt

    async def _resolve_faint(self, defender_is_player: bool):
        b = self.battle
        if defender_is_player:
            fainted_mon = b["player_mon"]
            fainted_name = fainted_mon["name"]
            nxt = await self._switch(b["player_id"], fainted_mon, "player")
            if nxt:
                return f"**{fainted_name}** fainted! Switched to **{nxt['name']}**!\n", False
            if b.get("opponent_id"):
                reward = await self.give_rewards(b["opponent_id"], b["opponent_mon"], fainted_mon)
                text = f"**{fainted_name}** fainted! **{b['opponent_name']}** wins!"
                if reward:
                    text += f"\n{reward}"
                return text, True
            return f"**{fainted_name}** fainted! You lose.", True

        fainted_mon = b["opponent_mon"]
        fainted_name = fainted_mon["name"]
        if b.get("opponent_id"):
            nxt = await self._switch(b["opponent_id"], fainted_mon, "opponent")
            if nxt:
                return f"**{fainted_name}** fainted! Switched to **{nxt['name']}**!\n", False
        reward = await self.give_rewards(b["player_id"], b["player_mon"], fainted_mon)
        if b.get("opponent_id"):
            text = f"**{fainted_name}** fainted! **{b.get('player_name') or 'Challenger'}** wins!"
        else:
            text = f"**{fainted_name}** fainted! You win!"
        if reward:
            text += f"\n{reward}"
        return text, True

    async def do_turn(self, interaction: discord.Interaction, move: str, side: str):
        b = self.battle
        is_player = side == "p"

        if (is_player and b["player_hp"] <= 0) or (not is_player and b["opponent_hp"] <= 0):
            await interaction.response.send_message("That Pokémon is fainted!", ephemeral=True)
            return

        log, fainted = self._apply_move(is_player, move)
        if fainted:
            extra, ended = await self._resolve_faint(defender_is_player=not is_player)
            log += extra
            if ended:
                self._persist()
                await interaction.response.edit_message(content=log, view=None, embed=None)
                self.stop()
                return
        elif b.get("opponent_id"):
            self.current_turn = b["opponent_id"] if is_player else b["player_id"]
        elif is_player:
            o_mon = b["opponent_mon"]
            o_move = random.choice(get_moves(o_mon))
            blog, bfainted = self._apply_move(False, o_move)
            log += blog
            if bfainted:
                extra, ended = await self._resolve_faint(defender_is_player=True)
                log += extra
                if ended:
                    self._persist()
                    await interaction.response.edit_message(content=log, view=None, embed=None)
                    self.stop()
                    return

        self._persist()
        self.make_buttons()
        embed = self.make_embed()
        if self.current_turn == b["player_id"]:
            turn_msg = "**Your turn** — pick a move"
        else:
            turn_msg = f"**{b['opponent_name']}'s turn** — pick a move"
        await interaction.response.edit_message(content=log + turn_msg, embed=embed, view=self)

    def _save_hp(self, user_id, mon, hp):
        if not user_id or not mon or not mon.get("id"):
            return
        user = storage.data.get("users", {}).get(str(user_id))
        if not user:
            return
        for m in user.get("pokemon", []):
            if m.get("id") == mon.get("id"):
                m["current_hp"] = int(hp)
                break

    def _persist(self):
        b = self.battle
        self._save_hp(b["player_id"], b["player_mon"], b["player_hp"])
        if b.get("opponent_id"):
            self._save_hp(b["opponent_id"], b["opponent_mon"], b["opponent_hp"])
        storage.save()

    async def give_rewards(self, winner_id, winner_mon, loser_mon) -> str:
        user = storage.data.get("users", {}).get(str(winner_id))
        if not user or not winner_mon or not winner_mon.get("id"):
            return ""
        real_mon = find_real_mon(user, winner_mon)
        xp_gain = 25 + (loser_mon.get("level", 1) * 6)
        leveled, evolved = add_xp(user, real_mon, xp_gain)
        lines = [f"+{xp_gain} XP"]
        if leveled:
            lines.append(f"**{real_mon['name']}** grew to level **{real_mon.get('level')}**!")
            new_move = try_learn_move(real_mon)
            if new_move:
                current = get_moves(real_mon)
                if len(current) >= 4:
                    old = random.choice(current)
                    owned = list(real_mon.get("moves") or [])
                    real_mon["moves"] = [new_move if m == old else m for m in owned]
                    lines.append(f"It forgot **{old}** and learned **{new_move}**!")
                else:
                    real_mon["moves"] = list(real_mon.get("moves") or []) + [new_move]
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

    async def start_battle(self, channel, player_id, player_mon, opp_mon, opp_name, player_name="You", opponent_id=None):
        battle = {
            "player_id": player_id,
            "player_name": player_name,
            "player_mon": player_mon,
            "player_hp": current_or_full(player_mon),
            "player_stages": blank_stages(),
            "opponent_mon": opp_mon,
            "opponent_hp": current_or_full(opp_mon),
            "opponent_stages": blank_stages(),
            "opponent_name": opp_name,
            "opponent_id": opponent_id,
        }
        view = BattleView(battle)
        player_first = speed_stat(player_mon) >= speed_stat(opp_mon)
        opening = ""
        if not opponent_id and not player_first:
            opening, fainted = view._apply_move(False, random.choice(get_moves(opp_mon)))
            if fainted:
                extra, ended = await view._resolve_faint(defender_is_player=True)
                opening += extra
                if ended:
                    view._persist()
                    await channel.send(opening)
                    return
        if opponent_id and not player_first:
            view.current_turn = opponent_id
        else:
            view.current_turn = player_id
        view.make_buttons()
        embed = view.make_embed()
        if view.current_turn == player_id:
            turn_msg = "**Your turn** — pick a move"
        else:
            turn_msg = f"**{opp_name}'s turn** — pick a move"
        msg = await channel.send(
            f"{opening}**{player_name}'s {player_mon['name']}** vs **{opp_name}'s {opp_mon['name']}**\n{turn_msg}",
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
            await self.start_battle(
                ctx.channel, ctx.author.id, mon, opp, "Bot", player_name=ctx.author.display_name
            )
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

        challenger = ctx.guild.get_member(data["challenger_id"]) if ctx.guild else None
        player_name = challenger.display_name if challenger else "Challenger"
        self.pending.pop(ctx.author.id, None)
        await self.start_battle(
            data["channel"],
            data["challenger_id"],
            data["challenger_mon"],
            mon,
            ctx.author.display_name,
            player_name=player_name,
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