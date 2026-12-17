"""Turn battles. Gen 3+ stats, type chart, status, teams of 6.

HP stays on the Pokémon after the fight. Winning gives XP and EVs.
"""
import random
import discord
from discord.ext import commands

import cogs as storage
from cogs import (
    find_owned, TYPES, BASE_STATS,
    POKEMON, NAME_TO_DEX, add_xp,
    calc_battle_stat, grant_evs, ensure_spread,
)

# defender type -> attacker type -> multiplier
CHART = {
    "Normal": {"Rock": 0.5, "Ghost": 0, "Steel": 0.5},
    "Fire": {"Fire": 0.5, "Water": 0.5, "Grass": 2, "Ice": 2, "Bug": 2, "Rock": 0.5, "Dragon": 0.5, "Steel": 2},
    "Water": {"Fire": 2, "Water": 0.5, "Grass": 0.5, "Ground": 2, "Rock": 2, "Dragon": 0.5},
    "Electric": {"Water": 2, "Electric": 0.5, "Grass": 0.5, "Ground": 0, "Flying": 2, "Dragon": 0.5},
    "Grass": {"Fire": 0.5, "Water": 2, "Grass": 0.5, "Poison": 0.5, "Ground": 2, "Flying": 0.5, "Bug": 0.5, "Rock": 2, "Dragon": 0.5, "Steel": 0.5},
    "Ice": {"Fire": 0.5, "Water": 0.5, "Grass": 2, "Ice": 0.5, "Ground": 2, "Flying": 2, "Dragon": 2, "Steel": 0.5},
    "Fighting": {"Normal": 2, "Ice": 2, "Poison": 0.5, "Flying": 0.5, "Psychic": 0.5, "Bug": 0.5, "Rock": 2, "Ghost": 0, "Dark": 2, "Steel": 2, "Fairy": 0.5},
    "Poison": {"Grass": 2, "Poison": 0.5, "Ground": 0.5, "Rock": 0.5, "Ghost": 0.5, "Steel": 0, "Fairy": 2},
    "Ground": {"Fire": 2, "Electric": 2, "Grass": 0.5, "Poison": 2, "Flying": 0, "Bug": 0.5, "Rock": 2, "Steel": 2},
    "Flying": {"Electric": 0.5, "Grass": 2, "Fighting": 2, "Bug": 2, "Rock": 0.5, "Steel": 0.5},
    "Psychic": {"Fighting": 2, "Poison": 2, "Psychic": 0.5, "Dark": 0, "Steel": 0.5},
    "Bug": {"Fire": 0.5, "Grass": 2, "Fighting": 0.5, "Poison": 0.5, "Flying": 0.5, "Psychic": 2, "Ghost": 0.5, "Dark": 2, "Steel": 0.5, "Fairy": 0.5},
    "Rock": {"Fire": 2, "Ice": 2, "Fighting": 0.5, "Ground": 0.5, "Flying": 2, "Bug": 2, "Steel": 0.5},
    "Ghost": {"Normal": 0, "Psychic": 2, "Ghost": 2, "Dark": 0.5},
    "Dragon": {"Dragon": 2, "Steel": 0.5, "Fairy": 0},
    "Dark": {"Fighting": 0.5, "Psychic": 2, "Ghost": 2, "Dark": 0.5, "Fairy": 0.5},
    "Steel": {"Fire": 0.5, "Water": 0.5, "Electric": 0.5, "Ice": 2, "Rock": 2, "Steel": 0.5, "Fairy": 2},
    "Fairy": {"Fire": 0.5, "Fighting": 2, "Poison": 0.5, "Dragon": 2, "Dark": 2, "Steel": 0.5},
}

PHYSICAL = {"Normal", "Fighting", "Flying", "Poison", "Ground", "Rock", "Bug", "Ghost", "Steel"}

MOVES = {
    "Tackle": {"type": "Normal", "power": 40, "acc": 100, "category": "Physical"},
    "Scratch": {"type": "Normal", "power": 40, "acc": 100, "category": "Physical"},
    "Pound": {"type": "Normal", "power": 40, "acc": 100, "category": "Physical"},
    "Quick Attack": {"type": "Normal", "power": 40, "acc": 100, "category": "Physical", "priority": 1},
    "Body Slam": {"type": "Normal", "power": 85, "acc": 100, "category": "Physical", "status": "paralysis", "status_chance": 30},
    "Slash": {"type": "Normal", "power": 70, "acc": 100, "category": "Physical", "crit": 2},
    "Hyper Beam": {"type": "Normal", "power": 150, "acc": 90, "category": "Special", "recharge": True},
    "Ember": {"type": "Fire", "power": 40, "acc": 100, "category": "Special", "status": "burn", "status_chance": 10},
    "Flamethrower": {"type": "Fire", "power": 90, "acc": 100, "category": "Special", "status": "burn", "status_chance": 10},
    "Fire Blast": {"type": "Fire", "power": 110, "acc": 85, "category": "Special", "status": "burn", "status_chance": 10},
    "Water Gun": {"type": "Water", "power": 40, "acc": 100, "category": "Special"},
    "Bubble": {"type": "Water", "power": 40, "acc": 100, "category": "Special", "drop": "spe"},
    "Surf": {"type": "Water", "power": 90, "acc": 100, "category": "Special"},
    "Hydro Pump": {"type": "Water", "power": 110, "acc": 80, "category": "Special"},
    "Vine Whip": {"type": "Grass", "power": 45, "acc": 100, "category": "Physical"},
    "Razor Leaf": {"type": "Grass", "power": 55, "acc": 95, "category": "Physical", "crit": 2},
    "Absorb": {"type": "Grass", "power": 20, "acc": 100, "category": "Special", "drain": 0.5},
    "Mega Drain": {"type": "Grass", "power": 40, "acc": 100, "category": "Special", "drain": 0.5},
    "Solar Beam": {"type": "Grass", "power": 120, "acc": 100, "category": "Special", "charge": True},
    "Thunder Shock": {"type": "Electric", "power": 40, "acc": 100, "category": "Special", "status": "paralysis", "status_chance": 10},
    "Thunderbolt": {"type": "Electric", "power": 90, "acc": 100, "category": "Special", "status": "paralysis", "status_chance": 10},
    "Thunder": {"type": "Electric", "power": 110, "acc": 70, "category": "Special", "status": "paralysis", "status_chance": 30},
    "Ice Beam": {"type": "Ice", "power": 90, "acc": 100, "category": "Special", "status": "freeze", "status_chance": 10},
    "Blizzard": {"type": "Ice", "power": 110, "acc": 70, "category": "Special", "status": "freeze", "status_chance": 10},
    "Confusion": {"type": "Psychic", "power": 50, "acc": 100, "category": "Special", "status": "confusion", "status_chance": 10},
    "Psybeam": {"type": "Psychic", "power": 65, "acc": 100, "category": "Special", "status": "confusion", "status_chance": 10},
    "Psychic": {"type": "Psychic", "power": 90, "acc": 100, "category": "Special", "drop": "spd"},
    "Rock Throw": {"type": "Rock", "power": 50, "acc": 90, "category": "Physical"},
    "Rock Slide": {"type": "Rock", "power": 75, "acc": 90, "category": "Physical"},
    "Earthquake": {"type": "Ground", "power": 100, "acc": 100, "category": "Physical"},
    "Wing Attack": {"type": "Flying", "power": 60, "acc": 100, "category": "Physical"},
    "Bite": {"type": "Dark", "power": 60, "acc": 100, "category": "Physical"},
    "Lick": {"type": "Ghost", "power": 30, "acc": 100, "category": "Physical", "status": "paralysis", "status_chance": 30},
    "Acid": {"type": "Poison", "power": 40, "acc": 100, "category": "Special", "drop": "spd"},
    "Sludge": {"type": "Poison", "power": 65, "acc": 100, "category": "Special", "status": "poison", "status_chance": 30},
    "Poison Sting": {"type": "Poison", "power": 15, "acc": 100, "category": "Physical", "status": "poison", "status_chance": 30},
    "Karate Chop": {"type": "Fighting", "power": 50, "acc": 100, "category": "Physical", "crit": 2},
    "Low Kick": {"type": "Fighting", "power": 50, "acc": 100, "category": "Physical"},
    "Dragon Rage": {"type": "Dragon", "power": 0, "acc": 100, "category": "Special", "fixed": 40},
    "Growl": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "drop": "atk"},
    "Leer": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "drop": "def"},
    "Tail Whip": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "drop": "def"},
    "Withdraw": {"type": "Water", "power": 0, "acc": 100, "category": "Status", "boost": "def"},
    "Harden": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "boost": "def"},
    "Defense Curl": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "boost": "def"},
    "Growth": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "boost": "spa"},
    "Swords Dance": {"type": "Normal", "power": 0, "acc": 100, "category": "Status", "boost": "atk", "stages": 2},
    "Agility": {"type": "Psychic", "power": 0, "acc": 100, "category": "Status", "boost": "spe", "stages": 2},
    "Sleep Powder": {"type": "Grass", "power": 0, "acc": 75, "category": "Status", "status": "sleep"},
    "Poison Powder": {"type": "Poison", "power": 0, "acc": 75, "category": "Status", "status": "poison"},
    "Stun Spore": {"type": "Grass", "power": 0, "acc": 75, "category": "Status", "status": "paralysis"},
    "Thunder Wave": {"type": "Electric", "power": 0, "acc": 90, "category": "Status", "status": "paralysis"},
    "Confuse Ray": {"type": "Ghost", "power": 0, "acc": 100, "category": "Status", "status": "confusion"},
    "Leech Seed": {"type": "Grass", "power": 0, "acc": 90, "category": "Status", "seed": True},
}

STAGE_NAMES = {
    "atk": "Attack", "def": "Defense", "spa": "Sp. Atk",
    "spd": "Sp. Def", "spe": "Speed",
}

DEFAULT_MOVES = ["Tackle", "Scratch", "Pound", "Quick Attack"]


def type_multiplier(move_type, defender_types):
    mult = 1.0
    row = CHART.get(move_type, {})
    for dtype in defender_types or ["Normal"]:
        mult *= row.get(dtype, 1.0)
    return mult


def stage_mod(stage):
    stage = max(-6, min(6, stage))
    if stage >= 0:
        return (2 + stage) / 2
    return 2 / (2 - stage)


def mon_types(name):
    return TYPES.get(name, ["Normal"])


def mon_moves(mon):
    names = mon.get("moves") or []
    picked = [n for n in names if n in MOVES]
    if picked:
        return picked[:4]
    return DEFAULT_MOVES[:]


def base_block(mon):
    stats = mon.get("stats")
    if isinstance(stats, dict) and stats.get("hp"):
        return stats
    tup = BASE_STATS.get(mon.get("name"), (50, 50, 50, 50, 50, 50))
    return {"hp": tup[0], "atk": tup[1], "def": tup[2], "spa": tup[3], "spd": tup[4], "spe": tup[5]}


def max_hp(mon):
    return max(1, calc_battle_stat(mon, "hp"))


def battle_stat(mon, key, stages):
    return max(1, int(calc_battle_stat(mon, key) * stage_mod(stages.get(key, 0))))


def fresh_fighter(mon, owner_id, name):
    ensure_spread(mon)
    hp = mon.get("current_hp")
    full = max_hp(mon)
    if hp is None:
        hp = full
    return {
        "mon": mon,
        "owner": owner_id,
        "name": name,
        "hp": max(0, int(hp)),
        "max_hp": full,
        "status": None,
        "status_turns": 0,
        "confused": 0,
        "seeded": False,
        "recharge": False,
        "charging": None,
        "stages": {"atk": 0, "def": 0, "spa": 0, "spd": 0, "spe": 0},
        "moves": mon_moves(mon),
    }


def commit_hp(fighter):
    fighter["mon"]["current_hp"] = max(0, int(fighter["hp"]))


def is_fainted(mon):
    cur = mon.get("current_hp")
    return cur is not None and cur <= 0


def wild_mon():
    weights = [1 if n in {"Mew", "Mewtwo", "Articuno", "Zapdos", "Moltres", "Lugia", "Ho-Oh", "Celebi"} else 8 for n in POKEMON]
    name = random.choices(POKEMON, weights=weights, k=1)[0]
    level = random.randint(5, 25)
    tup = BASE_STATS.get(name, (50, 50, 50, 50, 50, 50))
    mon = {
        "id": "wild",
        "name": name,
        "dex": NAME_TO_DEX.get(name, 1),
        "level": level,
        "shiny": False,
        "stats": {"hp": tup[0], "atk": tup[1], "def": tup[2], "spa": tup[3], "spd": tup[4], "spe": tup[5]},
        "ivs": {k: random.randint(0, 31) for k in ("hp", "atk", "def", "spa", "spd", "spe")},
        "evs": {k: 0 for k in ("hp", "atk", "def", "spa", "spd", "spe")},
        "moves": DEFAULT_MOVES[:],
    }
    return mon


def pick_ai_move(fighter, foe):
    best = None
    best_score = -1
    for name in fighter["moves"]:
        move = MOVES[name]
        if move.get("power", 0) <= 0 and not move.get("fixed"):
            score = 5
        else:
            score = move.get("power", 0) * type_multiplier(move["type"], mon_types(foe["mon"]["name"]))
        if score > best_score:
            best_score = score
            best = name
    return best or random.choice(fighter["moves"])


def accuracy_hit(move, attacker, defender):
    acc = move.get("acc", 100)
    stage = attacker["stages"].get("spe", 0)  # unused; accuracy stages not tracked
    roll = random.randint(1, 100)
    return roll <= acc


def deal(attacker, defender, move_name):
    move = MOVES[move_name]
    lines = []
    if attacker["recharge"]:
        attacker["recharge"] = False
        lines.append(f"**{attacker['name']}** must recharge!")
        return lines
    if attacker["charging"]:
        move_name = attacker["charging"]
        move = MOVES[move_name]
        attacker["charging"] = None
    elif move.get("charge"):
        attacker["charging"] = move_name
        lines.append(f"**{attacker['name']}** is charging **{move_name}**!")
        return lines

    if attacker["status"] == "sleep":
        attacker["status_turns"] -= 1
        if attacker["status_turns"] <= 0:
            attacker["status"] = None
            lines.append(f"**{attacker['name']}** woke up!")
        else:
            lines.append(f"**{attacker['name']}** is fast asleep.")
            return lines
    if attacker["status"] == "freeze":
        if random.random() < 0.2:
            attacker["status"] = None
            lines.append(f"**{attacker['name']}** thawed out!")
        else:
            lines.append(f"**{attacker['name']}** is frozen solid.")
            return lines
    if attacker["status"] == "paralysis" and random.random() < 0.25:
        lines.append(f"**{attacker['name']}** is fully paralyzed!")
        return lines
    if attacker["confused"]:
        attacker["confused"] -= 1
        if random.random() < 0.33:
            hurt = max(1, attacker["max_hp"] // 8)
            attacker["hp"] = max(0, attacker["hp"] - hurt)
            lines.append(f"**{attacker['name']}** hurt itself in confusion! ({hurt})")
            return lines
        if attacker["confused"] <= 0:
            lines.append(f"**{attacker['name']}** snapped out of confusion.")

    lines.append(f"**{attacker['name']}** used **{move_name}**!")
    if not accuracy_hit(move, attacker, defender):
        lines.append("It missed!")
        return lines

    if move.get("status") and move.get("power", 0) <= 0 and not move.get("fixed"):
        _apply_status(defender, move["status"], lines)
    if move.get("boost"):
        stages = move.get("stages", 1)
        key = move["boost"]
        attacker["stages"][key] = min(6, attacker["stages"][key] + stages)
        lines.append(f"**{attacker['name']}**'s {STAGE_NAMES[key]} rose!")
    if move.get("drop"):
        key = move["drop"]
        defender["stages"][key] = max(-6, defender["stages"][key] - 1)
        lines.append(f"**{defender['name']}**'s {STAGE_NAMES[key]} fell!")
    if move.get("seed") and not defender["seeded"]:
        defender["seeded"] = True
        lines.append(f"**{defender['name']}** was seeded!")

    power = move.get("fixed")
    if power:
        dmg = power
    elif move.get("power", 0) <= 0:
        return lines
    else:
        category = move.get("category", "Physical")
        if category == "Special":
            atk = battle_stat(attacker["mon"], "spa", attacker["stages"])
            de = battle_stat(defender["mon"], "spd", defender["stages"])
        else:
            atk = battle_stat(attacker["mon"], "atk", attacker["stages"])
            de = battle_stat(defender["mon"], "def", defender["stages"])
            if attacker["status"] == "burn":
                atk = max(1, atk // 2)
        level = int(attacker["mon"].get("level") or 1)
        mult = type_multiplier(move["type"], mon_types(defender["mon"]["name"]))
        if mult == 0:
            lines.append("It doesn't affect the target...")
            return lines
        crit = 1.5 if random.random() < (move.get("crit", 1) / 16) else 1
        stab = 1.5 if move["type"] in mon_types(attacker["mon"]["name"]) else 1
        roll = random.randint(85, 100) / 100
        dmg = int((((2 * level / 5 + 2) * move["power"] * atk / max(1, de)) / 50 + 2) * stab * mult * crit * roll)
        dmg = max(1, dmg)
        if crit > 1:
            lines.append("A critical hit!")
        if mult > 1:
            lines.append("It's super effective!")
        elif mult < 1:
            lines.append("It's not very effective...")

    defender["hp"] = max(0, defender["hp"] - dmg)
    lines.append(f"({dmg} damage)")
    if move.get("drain"):
        heal = max(1, int(dmg * move["drain"]))
        attacker["hp"] = min(attacker["max_hp"], attacker["hp"] + heal)
        lines.append(f"**{attacker['name']}** drained {heal} HP.")
    if move.get("status") and move.get("power", 0) > 0:
        chance = move.get("status_chance", 100) / 100
        if random.random() < chance:
            _apply_status(defender, move["status"], lines)
    if move.get("recharge"):
        attacker["recharge"] = True
    return lines


def _apply_status(fighter, status, lines):
    if fighter["status"] and status in ("burn", "poison", "paralysis", "sleep", "freeze"):
        return
    if status == "confusion":
        if fighter["confused"]:
            return
        fighter["confused"] = random.randint(2, 5)
        lines.append(f"**{fighter['name']}** became confused!")
        return
    if status == "paralysis" and "Electric" in mon_types(fighter["mon"]["name"]):
        return
    if status == "burn" and "Fire" in mon_types(fighter["mon"]["name"]):
        return
    if status == "poison" and ("Poison" in mon_types(fighter["mon"]["name"]) or "Steel" in mon_types(fighter["mon"]["name"])):
        return
    if status == "freeze" and "Ice" in mon_types(fighter["mon"]["name"]):
        return
    fighter["status"] = status
    if status == "sleep":
        fighter["status_turns"] = random.randint(1, 3)
        lines.append(f"**{fighter['name']}** fell asleep!")
    elif status == "burn":
        lines.append(f"**{fighter['name']}** was burned!")
    elif status == "poison":
        lines.append(f"**{fighter['name']}** was poisoned!")
    elif status == "paralysis":
        lines.append(f"**{fighter['name']}** is paralyzed!")
    elif status == "freeze":
        lines.append(f"**{fighter['name']}** was frozen!")


def end_of_turn(fighter, foe, lines):
    if fighter["hp"] <= 0:
        return
    if fighter["status"] == "burn":
        hurt = max(1, fighter["max_hp"] // 16)
        fighter["hp"] = max(0, fighter["hp"] - hurt)
        lines.append(f"**{fighter['name']}** is hurt by its burn! ({hurt})")
    elif fighter["status"] == "poison":
        hurt = max(1, fighter["max_hp"] // 8)
        fighter["hp"] = max(0, fighter["hp"] - hurt)
        lines.append(f"**{fighter['name']}** is hurt by poison! ({hurt})")
    if fighter["seeded"] and foe["hp"] > 0 and fighter["hp"] > 0:
        hurt = max(1, fighter["max_hp"] // 8)
        fighter["hp"] = max(0, fighter["hp"] - hurt)
        foe["hp"] = min(foe["max_hp"], foe["hp"] + hurt)
        lines.append(f"Leech Seed sapped **{fighter['name']}**! ({hurt})")


def speed_of(fighter):
    spe = battle_stat(fighter["mon"], "spe", fighter["stages"])
    if fighter["status"] == "paralysis":
        spe = max(1, spe // 2)
    return spe


def hp_bar(cur, full):
    full = max(1, full)
    cur = max(0, cur)
    slots = 10
    filled = round(slots * cur / full)
    return "█" * filled + "░" * (slots - filled) + f" {cur}/{full}"


class Battle(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.active = {}

    def _finals(self, mon):
        if ensure_spread(mon):
            storage.save()
        return {key: calc_battle_stat(mon, key) for key in ("hp", "atk", "def", "spa", "spd", "spe")}

    def _team_mons(self, user):
        mons = {m.get("id"): m for m in user.get("pokemon", []) if m.get("id")}
        out = []
        for mid in user.get("team") or []:
            mon = mons.get(mid)
            if mon:
                out.append(mon)
        return out

    def _first_healthy(self, user):
        for mon in self._team_mons(user):
            if not is_fainted(mon):
                return mon
        bag = [m for m in user.get("pokemon", []) if not is_fainted(m)]
        return bag[0] if bag else None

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
                mx = max_hp(mon)
                cur = mon.get("current_hp")
                if cur is None:
                    cur = mx
                hp = "Fainted" if cur <= 0 else f"{cur}/{mx}"
                finals = self._finals(mon)
                lines.append(
                    f"{i}. **{mon['name']}** Lv.{mon.get('level', 1)}\n"
                    f"HP **{hp}** · Atk {finals['atk']} · Def {finals['def']} · "
                    f"SpA {finals['spa']} · SpD {finals['spd']} · Spe {finals['spe']}"
                )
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
        finals = self._finals(mon)
        mx = finals["hp"]
        cur = mon.get("current_hp")
        if cur is None:
            cur = mx
        base = mon.get("stats") or {}
        ivs = mon.get("ivs") or {}
        evs = mon.get("evs") or {}
        rows = [("HP", "hp"), ("Atk", "atk"), ("Def", "def"), ("SpA", "spa"), ("SpD", "spd"), ("Spe", "spe")]
        lines = ["```", "Stat  Base   IV   EV  Final", "─────────────────────────"]
        for label, key in rows:
            lines.append(
                f"{label:<4} {int(base.get(key, 0)):>4}  {int(ivs.get(key, 0)):>3}  "
                f"{int(evs.get(key, 0)):>3}  {finals[key]:>5}"
            )
        lines.append("```")
        hp = "Fainted" if cur <= 0 else f"{cur}/{mx}"
        embed = discord.Embed(
            title=f"{mon['name']} Lv.{mon.get('level', 1)}",
            description=f"HP **{hp}**\n" + "\n".join(lines),
            color=0xFF69B4,
        )
        await ctx.send(embed=embed)

    @commands.command()
    async def fainted(self, ctx):
        user = storage.ensure_user(ctx.author.id)
        down = [m["name"] for m in user.get("pokemon", []) if is_fainted(m)]
        if not down:
            await ctx.send("Nobody is fainted.")
            return
        await ctx.send("Fainted: " + ", ".join(f"**{n}**" for n in down[:30]))

    @commands.command()
    async def battle(self, ctx, opponent: discord.Member = None):
        if ctx.author.id in self.active:
            await ctx.send("You're already in a battle.")
            return
        user = storage.ensure_user(ctx.author.id)
        lead = self._first_healthy(user)
        if not lead:
            await ctx.send("All your Pokémon are fainted.")
            return

        if opponent is None:
            foe_mon = wild_mon()
            foe = fresh_fighter(foe_mon, None, foe_mon["name"])
            kind = "wild"
            title = f"A wild **{foe_mon['name']}** (Lv.{foe_mon['level']}) appeared!"
        else:
            if opponent.bot or opponent.id == ctx.author.id:
                await ctx.send("Pick another person, or use `!battle bot`.")
                return
            other = storage.ensure_user(opponent.id)
            their = self._first_healthy(other)
            if not their:
                await ctx.send(f"**{opponent.display_name}** has no Pokémon that can fight.")
                return
            foe = fresh_fighter(their, opponent.id, their["name"])
            kind = "user"
            title = f"**{opponent.display_name}** sent out **{their['name']}**!"

        you = fresh_fighter(lead, ctx.author.id, lead["name"])
        fight = {
            "channel": ctx.channel.id,
            "you": you,
            "foe": foe,
            "kind": kind,
            "user_id": ctx.author.id,
            "bench": [m for m in self._team_mons(user) if m.get("id") != lead.get("id")],
        }
        self.active[ctx.author.id] = fight
        moves = " · ".join(f"`{i}. {n}`" for i, n in enumerate(you["moves"], 1))
        await ctx.send(
            f"{title}\n"
            f"Go **{you['name']}**!\n"
            f"{hp_bar(you['hp'], you['max_hp'])}\n"
            f"Foe {hp_bar(foe['hp'], foe['max_hp'])}\n"
            f"Moves: {moves}\n"
            f"`!pick <number>` or `!flee`"
        )

    @commands.command()
    async def flee(self, ctx):
        fight = self.active.get(ctx.author.id)
        if not fight:
            await ctx.send("You're not in a battle.")
            return
        commit_hp(fight["you"])
        if fight["kind"] == "user":
            commit_hp(fight["foe"])
        storage.save()
        self.active.pop(ctx.author.id, None)
        await ctx.send("You fled. HP was saved.")

    @commands.command()
    async def pick(self, ctx, number: int = None):
        fight = self.active.get(ctx.author.id)
        if not fight:
            await ctx.send("You're not in a battle. Use `!battle bot` or `!battle @user`.")
            return
        you = fight["you"]
        foe = fight["foe"]
        if number is None or number < 1 or number > len(you["moves"]):
            moves = " · ".join(f"`{i}. {n}`" for i, n in enumerate(you["moves"], 1))
            await ctx.send(f"Pick a move: {moves}")
            return

        your_move = you["moves"][number - 1]
        their_move = pick_ai_move(foe, you)
        you_first = True
        yp = MOVES[your_move].get("priority", 0)
        tp = MOVES[their_move].get("priority", 0)
        if tp > yp:
            you_first = False
        elif tp == yp and speed_of(foe) > speed_of(you):
            you_first = False

        lines = []
        order = [(you, foe, your_move), (foe, you, their_move)] if you_first else [(foe, you, their_move), (you, foe, your_move)]
        for attacker, defender, move_name in order:
            if attacker["hp"] <= 0 or defender["hp"] <= 0:
                continue
            lines.extend(deal(attacker, defender, move_name))
            if defender["hp"] <= 0 or attacker["hp"] <= 0:
                break

        if you["hp"] > 0 and foe["hp"] > 0:
            end_of_turn(you, foe, lines)
            end_of_turn(foe, you, lines)

        if foe["hp"] <= 0:
            lines.append(f"**{foe['name']}** fainted!")
            if fight["kind"] == "user":
                commit_hp(foe)
                owner = storage.ensure_user(foe["owner"])
                nxt = None
                for mon in owner.get("pokemon", []):
                    if mon.get("id") != foe["mon"].get("id") and not is_fainted(mon):
                        team_ids = set(owner.get("team") or [])
                        if not team_ids or mon.get("id") in team_ids:
                            nxt = mon
                            break
                if nxt:
                    fight["foe"] = fresh_fighter(nxt, foe["owner"], nxt["name"])
                    lines.append(f"Opponent sent out **{nxt['name']}**!")
                    self._save_you(fight)
                    await ctx.send("\n".join(lines) + f"\n\n{self._status_block(fight)}")
                    return
            else:
                xp = 20 + int(foe["mon"].get("level") or 1) * 3
                user = storage.ensure_user(ctx.author.id)
                add_xp(user, you["mon"], xp)
                gained = grant_evs(you["mon"], base_block(foe["mon"]))
                ev_txt = ", ".join(f"+{n} {STAGE_NAMES.get(k, k)}" for k, n in gained) or "none"
                lines.append(f"You win! +{xp} XP")
                lines.append(f"EVs: {ev_txt}")
            self._finish(fight)
            await ctx.send("\n".join(lines))
            return

        if you["hp"] <= 0:
            lines.append(f"**{you['name']}** fainted!")
            commit_hp(you)
            user = storage.ensure_user(ctx.author.id)
            nxt = None
            for mon in fight["bench"]:
                if not is_fainted(mon) and mon.get("id") != you["mon"].get("id"):
                    nxt = mon
                    break
            if nxt:
                fight["bench"] = [m for m in fight["bench"] if m.get("id") != nxt.get("id")]
                fight["you"] = fresh_fighter(nxt, ctx.author.id, nxt["name"])
                lines.append(f"Go **{nxt['name']}**!")
                storage.save()
                await ctx.send("\n".join(lines) + f"\n\n{self._status_block(fight)}")
                return
            if fight["kind"] == "user":
                commit_hp(foe)
            self._finish(fight)
            lines.append("You blacked out.")
            await ctx.send("\n".join(lines))
            return

        self._save_you(fight)
        await ctx.send("\n".join(lines) + f"\n\n{self._status_block(fight)}")

    def _save_you(self, fight):
        commit_hp(fight["you"])
        if fight["kind"] == "user":
            commit_hp(fight["foe"])
        storage.save()

    def _finish(self, fight):
        commit_hp(fight["you"])
        if fight["kind"] == "user":
            commit_hp(fight["foe"])
        storage.save()
        self.active.pop(fight["user_id"], None)

    def _status_block(self, fight):
        you = fight["you"]
        foe = fight["foe"]
        moves = " · ".join(f"`{i}. {n}`" for i, n in enumerate(you["moves"], 1))
        return (
            f"**{you['name']}** {hp_bar(you['hp'], you['max_hp'])}\n"
            f"**{foe['name']}** {hp_bar(foe['hp'], foe['max_hp'])}\n"
            f"{moves}\n`!pick <number>` or `!flee`"
        )


async def setup(bot):
    await bot.add_cog(Battle(bot))