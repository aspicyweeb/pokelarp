"""
Pokelarp battle cog.

  !battle @user          team vs team. Both need a team. Buttons, not !pick.
  !battle bot            grind one bot for XP. Your team fights it.
  !battle bot <pokemon>  send that Pokémon first.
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
    calc_battle_stat, roll_ivs, blank_evs, grant_evs, ensure_spread,
)


def max_hp(mon) -> int:
    return calc_battle_stat(mon, "hp")


def speed_stat(mon, stages=None, status=None) -> float:
    stages = stages or {}
    val = calc_battle_stat(mon, "spe") * stage_mult(stages.get("spe", 0))
    if status and status.get("name") == "paralysis":
        val *= 0.5
    return val


def blank_stages() -> dict:
    return {"atk": 0, "def": 0, "spa": 0, "spd": 0, "spe": 0, "acc": 0, "eva": 0}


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


TYPE_CHART = {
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

STAT_LABEL = {
    "atk": "Attack",
    "def": "Defense",
    "spa": "Sp. Atk",
    "spd": "Sp. Def",
    "spe": "Speed",
    "acc": "accuracy",
    "eva": "evasion",
}

HEAL_HALF = {"recover", "soft-boiled", "milk-drink", "moonlight", "morning-sun", "synthesis"}
MAJOR_STATUS = {"paralysis", "poison", "burn", "sleep", "freeze"}


def type_effectiveness(move_type, defender_types) -> float:
    chart = TYPE_CHART.get(move_type, {})
    mult = 1.0
    for typing in defender_types or ["Normal"]:
        mult *= chart.get(typing, 1.0)
    return mult


def can_status(ailment, move_type, defender_types) -> bool:
    types = set(defender_types or [])
    if ailment == "paralysis" and move_type == "Electric" and "Ground" in types:
        return False
    if ailment == "poison" and ("Poison" in types or "Steel" in types):
        return False
    if ailment == "burn" and "Fire" in types:
        return False
    if ailment == "freeze" and "Ice" in types:
        return False
    return True


MOVES = {
    "absorb": ("special", 20, "Grass", 100, (), "", 0, 0),
    "acid": ("special", 40, "Poison", 100, (('spd', -1),), "", 0, 10),
    "acid armor": ("status", 0, "Poison", 100, (('def', 2),), "", 0, 0),
    "aeroblast": ("special", 100, "Flying", 95, (), "", 0, 0),
    "agility": ("status", 0, "Psychic", 100, (('spe', 2),), "", 0, 0),
    "amnesia": ("status", 0, "Psychic", 100, (('spd', 2),), "", 0, 0),
    "ancient power": ("special", 60, "Rock", 100, (('atk', 1), ('def', 1), ('spa', 1), ('spd', 1), ('spe', 1)), "", 0, 10),
    "attract": ("status", 0, "Normal", 100, (), "infatuation", 0, 0),
    "aurora beam": ("special", 65, "Ice", 100, (('atk', -1),), "", 0, 10),
    "barrage": ("physical", 15, "Normal", 85, (), "", 0, 0),
    "barrier": ("status", 0, "Psychic", 100, (('def', 2),), "", 0, 0),
    "baton pass": ("status", 0, "Normal", 100, (), "", 0, 0),
    "beat up": ("physical", 0, "Dark", 100, (), "", 0, 0),
    "belly drum": ("status", 0, "Normal", 100, (), "", 0, 0),
    "bide": ("physical", 0, "Normal", 100, (), "", 0, 0),
    "bind": ("physical", 15, "Normal", 85, (), "trap", 100, 0),
    "bite": ("physical", 60, "Dark", 100, (), "", 0, 0),
    "blizzard": ("special", 110, "Ice", 70, (), "freeze", 10, 0),
    "body slam": ("physical", 85, "Normal", 100, (), "paralysis", 30, 0),
    "bone club": ("physical", 65, "Ground", 85, (), "", 0, 0),
    "bone rush": ("physical", 25, "Ground", 90, (), "", 0, 0),
    "bonemerang": ("physical", 50, "Ground", 90, (), "", 0, 0),
    "bubble": ("special", 40, "Water", 100, (('spe', -1),), "", 0, 10),
    "bubble beam": ("special", 65, "Water", 100, (('spe', -1),), "", 0, 10),
    "charm": ("status", 0, "Fairy", 100, (('atk', -2),), "", 0, 0),
    "clamp": ("physical", 35, "Water", 85, (), "trap", 100, 0),
    "comet punch": ("physical", 18, "Normal", 85, (), "", 0, 0),
    "confuse ray": ("status", 0, "Ghost", 100, (), "confusion", 0, 0),
    "confusion": ("special", 50, "Psychic", 100, (), "confusion", 10, 0),
    "constrict": ("physical", 10, "Normal", 100, (('spe', -1),), "", 0, 10),
    "conversion": ("status", 0, "Normal", 100, (), "", 0, 0),
    "conversion 2": ("status", 0, "Normal", 100, (), "", 0, 0),
    "cotton spore": ("status", 0, "Grass", 100, (('spe', -2),), "", 0, 0),
    "counter": ("physical", 0, "Fighting", 100, (), "", 0, 0),
    "crabhammer": ("physical", 100, "Water", 90, (), "", 0, 0),
    "cross chop": ("physical", 100, "Fighting", 80, (), "", 0, 0),
    "crunch": ("physical", 80, "Dark", 100, (('def', -1),), "", 0, 20),
    "curse": ("status", 0, "Ghost", 100, (), "", 0, 0),
    "cut": ("physical", 50, "Normal", 95, (), "", 0, 0),
    "defense curl": ("status", 0, "Normal", 100, (('def', 1),), "", 0, 0),
    "destiny bond": ("status", 0, "Ghost", 100, (), "", 0, 0),
    "detect": ("status", 0, "Fighting", 100, (), "protect", 0, 0),
    "dig": ("physical", 80, "Ground", 100, (), "", 0, 0),
    "disable": ("status", 0, "Normal", 100, (), "disable", 0, 0),
    "dizzy punch": ("physical", 70, "Normal", 100, (), "confusion", 20, 0),
    "double edge": ("physical", 120, "Normal", 100, (), "", 0, 0),
    "double kick": ("physical", 30, "Fighting", 100, (), "", 0, 0),
    "double slap": ("physical", 15, "Normal", 85, (), "", 0, 0),
    "double team": ("status", 0, "Normal", 100, (('eva', 1),), "", 0, 0),
    "dragon breath": ("special", 60, "Dragon", 100, (), "paralysis", 30, 0),
    "dragon rage": ("special", 0, "Dragon", 100, (), "", 0, 0),
    "dream eater": ("special", 100, "Psychic", 100, (), "", 0, 0),
    "drill peck": ("physical", 80, "Flying", 100, (), "", 0, 0),
    "dynamic punch": ("physical", 100, "Fighting", 50, (), "confusion", 100, 0),
    "earthquake": ("physical", 100, "Ground", 100, (), "", 0, 0),
    "egg bomb": ("physical", 100, "Normal", 75, (), "", 0, 0),
    "ember": ("special", 40, "Fire", 100, (), "burn", 10, 0),
    "encore": ("status", 0, "Normal", 100, (), "", 0, 0),
    "endure": ("status", 0, "Normal", 100, (), "", 0, 0),
    "explosion": ("physical", 250, "Normal", 100, (), "", 0, 0),
    "extreme speed": ("physical", 80, "Normal", 100, (), "", 0, 0),
    "false swipe": ("physical", 40, "Normal", 100, (), "", 0, 0),
    "feint attack": ("physical", 60, "Dark", 100, (), "", 0, 0),
    "fire blast": ("special", 110, "Fire", 85, (), "burn", 10, 0),
    "fire punch": ("physical", 75, "Fire", 100, (), "burn", 10, 0),
    "fire spin": ("special", 35, "Fire", 85, (), "trap", 100, 0),
    "fissure": ("physical", 0, "Ground", 30, (), "", 0, 0),
    "flail": ("physical", 0, "Normal", 100, (), "", 0, 0),
    "flame wheel": ("physical", 60, "Fire", 100, (), "burn", 10, 0),
    "flamethrower": ("special", 90, "Fire", 100, (), "burn", 10, 0),
    "flash": ("status", 0, "Normal", 100, (('acc', -1),), "", 0, 0),
    "fly": ("physical", 90, "Flying", 95, (), "", 0, 0),
    "focus energy": ("status", 0, "Normal", 100, (), "", 0, 0),
    "foresight": ("status", 0, "Normal", 100, (), "no-type-immunity", 0, 0),
    "frustration": ("physical", 0, "Normal", 100, (), "", 0, 0),
    "fury attack": ("physical", 15, "Normal", 85, (), "", 0, 0),
    "fury cutter": ("physical", 40, "Bug", 95, (), "", 0, 0),
    "fury swipes": ("physical", 18, "Normal", 80, (), "", 0, 0),
    "future sight": ("special", 120, "Psychic", 100, (), "", 0, 0),
    "giga drain": ("special", 75, "Grass", 100, (), "", 0, 0),
    "glare": ("status", 0, "Normal", 100, (), "paralysis", 0, 0),
    "growl": ("status", 0, "Normal", 100, (('atk', -1),), "", 0, 0),
    "growth": ("status", 0, "Normal", 100, (('atk', 1), ('spa', 1)), "", 0, 0),
    "guillotine": ("physical", 0, "Normal", 30, (), "", 0, 0),
    "gust": ("special", 40, "Flying", 100, (), "", 0, 0),
    "harden": ("status", 0, "Normal", 100, (('def', 1),), "", 0, 0),
    "haze": ("status", 0, "Ice", 100, (), "", 0, 0),
    "headbutt": ("physical", 70, "Normal", 100, (), "", 0, 0),
    "heal bell": ("status", 0, "Normal", 100, (), "", 0, 0),
    "hidden power": ("special", 60, "Normal", 100, (), "", 0, 0),
    "high jump kick": ("physical", 130, "Fighting", 90, (), "", 0, 0),
    "horn attack": ("physical", 65, "Normal", 100, (), "", 0, 0),
    "horn drill": ("physical", 0, "Normal", 30, (), "", 0, 0),
    "hydro pump": ("special", 110, "Water", 80, (), "", 0, 0),
    "hyper beam": ("special", 150, "Normal", 90, (), "", 0, 0),
    "hyper fang": ("physical", 80, "Normal", 90, (), "", 0, 0),
    "hypnosis": ("status", 0, "Psychic", 60, (), "sleep", 0, 0),
    "ice beam": ("special", 90, "Ice", 100, (), "freeze", 10, 0),
    "ice punch": ("physical", 75, "Ice", 100, (), "freeze", 10, 0),
    "icy wind": ("special", 55, "Ice", 95, (('spe', -1),), "", 0, 100),
    "iron tail": ("physical", 100, "Steel", 75, (('def', -1),), "", 0, 30),
    "jump kick": ("physical", 100, "Fighting", 95, (), "", 0, 0),
    "karate chop": ("physical", 50, "Fighting", 100, (), "", 0, 0),
    "kinesis": ("status", 0, "Psychic", 80, (('acc', -1),), "", 0, 0),
    "leech life": ("physical", 80, "Bug", 100, (), "", 0, 0),
    "leech seed": ("status", 0, "Grass", 90, (), "leech-seed", 0, 0),
    "leer": ("status", 0, "Normal", 100, (('def', -1),), "", 0, 100),
    "lick": ("physical", 30, "Ghost", 100, (), "paralysis", 30, 0),
    "light screen": ("status", 0, "Psychic", 100, (), "", 0, 0),
    "lock on": ("status", 0, "Normal", 100, (), "", 0, 0),
    "lovely kiss": ("status", 0, "Normal", 75, (), "sleep", 0, 0),
    "low kick": ("physical", 0, "Fighting", 100, (), "", 0, 0),
    "mach punch": ("physical", 40, "Fighting", 100, (), "", 0, 0),
    "magnitude": ("physical", 0, "Ground", 100, (), "", 0, 0),
    "mean look": ("status", 0, "Normal", 100, (), "", 0, 0),
    "meditate": ("status", 0, "Psychic", 100, (('atk', 1),), "", 0, 0),
    "mega drain": ("special", 40, "Grass", 100, (), "", 0, 0),
    "mega kick": ("physical", 120, "Normal", 75, (), "", 0, 0),
    "mega punch": ("physical", 80, "Normal", 85, (), "", 0, 0),
    "megahorn": ("physical", 120, "Bug", 85, (), "", 0, 0),
    "metal claw": ("physical", 50, "Steel", 95, (('atk', 1),), "", 0, 10),
    "metronome": ("status", 0, "Normal", 100, (), "", 0, 0),
    "milk drink": ("status", 0, "Normal", 100, (), "", 0, 0),
    "mimic": ("status", 0, "Normal", 100, (), "", 0, 0),
    "mind reader": ("status", 0, "Normal", 100, (), "", 0, 0),
    "minimize": ("status", 0, "Normal", 100, (('eva', 2),), "", 0, 0),
    "mirror coat": ("special", 0, "Psychic", 100, (), "", 0, 0),
    "mirror move": ("status", 0, "Flying", 100, (), "", 0, 0),
    "mist": ("status", 0, "Ice", 100, (), "", 0, 0),
    "moonlight": ("status", 0, "Fairy", 100, (), "", 0, 0),
    "morning sun": ("status", 0, "Normal", 100, (), "", 0, 0),
    "mud slap": ("special", 20, "Ground", 100, (('acc', -1),), "", 0, 100),
    "night shade": ("special", 0, "Ghost", 100, (), "", 0, 0),
    "nightmare": ("status", 0, "Ghost", 100, (), "nightmare", 0, 0),
    "octazooka": ("special", 65, "Water", 85, (('acc', -1),), "", 0, 50),
    "outrage": ("physical", 120, "Dragon", 100, (), "", 0, 0),
    "pain split": ("status", 0, "Normal", 100, (), "", 0, 0),
    "pay day": ("physical", 40, "Normal", 100, (), "", 0, 0),
    "peck": ("physical", 35, "Flying", 100, (), "", 0, 0),
    "perish song": ("status", 0, "Normal", 100, (), "perish-song", 0, 0),
    "petal dance": ("special", 120, "Grass", 100, (), "", 0, 0),
    "pin missile": ("physical", 25, "Bug", 95, (), "", 0, 0),
    "poison gas": ("status", 0, "Poison", 90, (), "poison", 0, 0),
    "poison powder": ("status", 0, "Poison", 75, (), "poison", 0, 0),
    "poison sting": ("physical", 15, "Poison", 100, (), "poison", 30, 0),
    "pound": ("physical", 40, "Normal", 100, (), "", 0, 0),
    "powder snow": ("special", 40, "Ice", 100, (), "freeze", 10, 0),
    "present": ("physical", 0, "Normal", 90, (), "", 0, 0),
    "protect": ("status", 0, "Normal", 100, (), "protect", 0, 0),
    "psybeam": ("special", 65, "Psychic", 100, (), "confusion", 10, 0),
    "psych up": ("status", 0, "Normal", 100, (), "", 0, 0),
    "psychic": ("special", 90, "Psychic", 100, (('spd', -1),), "", 0, 10),
    "psywave": ("special", 0, "Psychic", 100, (), "", 0, 0),
    "pursuit": ("physical", 40, "Dark", 100, (), "", 0, 0),
    "quick attack": ("physical", 40, "Normal", 100, (), "", 0, 0),
    "rage": ("physical", 20, "Normal", 100, (), "", 0, 0),
    "rain dance": ("status", 0, "Water", 100, (), "", 0, 0),
    "rapid spin": ("physical", 50, "Normal", 100, (('spe', 1),), "", 0, 100),
    "razor leaf": ("physical", 55, "Grass", 95, (), "", 0, 0),
    "razor wind": ("special", 80, "Normal", 100, (), "", 0, 0),
    "recover": ("status", 0, "Normal", 100, (), "", 0, 0),
    "reflect": ("status", 0, "Psychic", 100, (), "", 0, 0),
    "rest": ("status", 0, "Psychic", 100, (), "", 0, 0),
    "return": ("physical", 0, "Normal", 100, (), "", 0, 0),
    "reversal": ("physical", 0, "Fighting", 100, (), "", 0, 0),
    "roar": ("status", 0, "Normal", 100, (), "", 0, 0),
    "rock slide": ("physical", 75, "Rock", 90, (), "", 0, 0),
    "rock smash": ("physical", 40, "Fighting", 100, (('def', -1),), "", 0, 50),
    "rock throw": ("physical", 50, "Rock", 90, (), "", 0, 0),
    "rolling kick": ("physical", 60, "Fighting", 85, (), "", 0, 0),
    "rollout": ("physical", 30, "Rock", 90, (), "", 0, 0),
    "sacred fire": ("physical", 100, "Fire", 95, (), "burn", 50, 0),
    "safeguard": ("status", 0, "Normal", 100, (), "", 0, 0),
    "sand attack": ("status", 0, "Ground", 100, (('acc', -1),), "", 0, 0),
    "sandstorm": ("status", 0, "Rock", 100, (), "", 0, 0),
    "scary face": ("status", 0, "Normal", 100, (('spe', -2),), "", 0, 0),
    "scratch": ("physical", 40, "Normal", 100, (), "", 0, 0),
    "screech": ("status", 0, "Normal", 85, (('def', -2),), "", 0, 0),
    "seismic toss": ("physical", 0, "Fighting", 100, (), "", 0, 0),
    "self destruct": ("physical", 200, "Normal", 100, (), "", 0, 0),
    "shadow ball": ("special", 80, "Ghost", 100, (('spd', -1),), "", 0, 20),
    "sharpen": ("status", 0, "Normal", 100, (('atk', 1),), "", 0, 0),
    "sing": ("status", 0, "Normal", 55, (), "sleep", 0, 0),
    "sketch": ("status", 0, "Normal", 100, (), "", 0, 0),
    "skull bash": ("physical", 130, "Normal", 100, (), "", 100, 0),
    "sky attack": ("physical", 140, "Flying", 90, (), "", 0, 0),
    "slam": ("physical", 80, "Normal", 75, (), "", 0, 0),
    "slash": ("physical", 70, "Normal", 100, (), "", 0, 0),
    "sleep powder": ("status", 0, "Grass", 75, (), "sleep", 0, 0),
    "sleep talk": ("status", 0, "Normal", 100, (), "", 0, 0),
    "sludge": ("special", 65, "Poison", 100, (), "poison", 30, 0),
    "sludge bomb": ("special", 90, "Poison", 100, (), "poison", 30, 0),
    "smog": ("special", 30, "Poison", 70, (), "poison", 40, 0),
    "smokescreen": ("status", 0, "Normal", 100, (('acc', -1),), "", 0, 0),
    "snore": ("special", 50, "Normal", 100, (), "", 0, 0),
    "soft boiled": ("status", 0, "Normal", 100, (), "", 0, 0),
    "solar beam": ("special", 120, "Grass", 100, (), "", 0, 0),
    "sonic boom": ("special", 0, "Normal", 90, (), "", 0, 0),
    "spark": ("physical", 65, "Electric", 100, (), "paralysis", 30, 0),
    "spider web": ("status", 0, "Bug", 100, (), "", 0, 0),
    "spike cannon": ("physical", 20, "Normal", 100, (), "", 0, 0),
    "spikes": ("status", 0, "Ground", 100, (), "", 0, 0),
    "spite": ("status", 0, "Ghost", 100, (), "", 0, 0),
    "splash": ("status", 0, "Normal", 100, (), "", 0, 0),
    "spore": ("status", 0, "Grass", 100, (), "sleep", 0, 0),
    "steel wing": ("physical", 70, "Steel", 90, (('def', 1),), "", 0, 10),
    "stomp": ("physical", 65, "Normal", 100, (), "", 0, 0),
    "strength": ("physical", 80, "Normal", 100, (), "", 0, 0),
    "string shot": ("status", 0, "Bug", 95, (('spe', -2),), "", 0, 0),
    "struggle": ("physical", 50, "Normal", 100, (), "", 0, 0),
    "stun spore": ("status", 0, "Grass", 75, (), "paralysis", 0, 0),
    "submission": ("physical", 80, "Fighting", 80, (), "", 0, 0),
    "substitute": ("status", 0, "Normal", 100, (), "", 0, 0),
    "sunny day": ("status", 0, "Fire", 100, (), "", 0, 0),
    "super fang": ("physical", 0, "Normal", 90, (), "", 0, 0),
    "supersonic": ("status", 0, "Normal", 55, (), "confusion", 0, 0),
    "surf": ("special", 90, "Water", 100, (), "", 0, 0),
    "swagger": ("status", 0, "Normal", 85, (('atk', 2),), "confusion", 0, 0),
    "sweet kiss": ("status", 0, "Fairy", 75, (), "confusion", 0, 0),
    "sweet scent": ("status", 0, "Normal", 100, (('eva', -2),), "", 0, 0),
    "swift": ("special", 60, "Normal", 100, (), "", 0, 0),
    "swords dance": ("status", 0, "Normal", 100, (('atk', 2),), "", 0, 0),
    "synthesis": ("status", 0, "Grass", 100, (), "", 0, 0),
    "tackle": ("physical", 40, "Normal", 100, (), "", 0, 0),
    "tail whip": ("status", 0, "Normal", 100, (('def', -1),), "", 0, 0),
    "take down": ("physical", 90, "Normal", 85, (), "", 0, 0),
    "teleport": ("status", 0, "Psychic", 100, (), "", 0, 0),
    "thief": ("physical", 60, "Dark", 100, (), "", 0, 0),
    "thrash": ("physical", 120, "Normal", 100, (), "", 0, 0),
    "thunder": ("special", 110, "Electric", 70, (), "paralysis", 30, 0),
    "thunder punch": ("physical", 75, "Electric", 100, (), "paralysis", 10, 0),
    "thunder shock": ("special", 40, "Electric", 100, (), "paralysis", 10, 0),
    "thunder wave": ("status", 0, "Electric", 90, (), "paralysis", 0, 0),
    "thunderbolt": ("special", 90, "Electric", 100, (), "paralysis", 10, 0),
    "toxic": ("status", 0, "Poison", 90, (), "poison", 0, 0),
    "transform": ("status", 0, "Normal", 100, (), "", 0, 0),
    "tri attack": ("special", 80, "Normal", 100, (), "unknown", 20, 0),
    "triple kick": ("physical", 10, "Fighting", 90, (), "", 0, 0),
    "twineedle": ("physical", 25, "Bug", 100, (), "poison", 20, 0),
    "twister": ("special", 40, "Dragon", 100, (), "", 0, 0),
    "vice grip": ("physical", 55, "Normal", 100, (), "", 0, 0),
    "vine whip": ("physical", 45, "Grass", 100, (), "", 0, 0),
    "vital throw": ("physical", 70, "Fighting", 100, (), "", 0, 0),
    "water gun": ("special", 40, "Water", 100, (), "", 0, 0),
    "waterfall": ("physical", 80, "Water", 100, (), "", 0, 0),
    "whirlpool": ("special", 35, "Water", 85, (), "trap", 100, 0),
    "whirlwind": ("status", 0, "Normal", 100, (), "", 0, 0),
    "wing attack": ("physical", 60, "Flying", 100, (), "", 0, 0),
    "withdraw": ("status", 0, "Water", 100, (('def', 1),), "", 0, 0),
    "wrap": ("physical", 15, "Normal", 90, (), "trap", 100, 0),
    "zap cannon": ("special", 120, "Electric", 50, (), "paralysis", 100, 0),
}


def calc_damage(level: int, power: int, atk: int, defense: int, mult: float = 1.0) -> int:
    if power <= 0:
        return 0
    damage = (((2 * level / 5 + 2) * power * (atk / max(defense, 1))) / 35) + 2
    return max(1, int(damage * mult * random.uniform(0.85, 1.0)))


def get_attack_stat(mon, category: str, stages: dict, status=None) -> int:
    key = "spa" if category == "special" else "atk"
    val = calc_battle_stat(mon, key) * stage_mult(stages.get(key, 0))
    if category == "physical" and status and status.get("name") == "burn":
        val *= 0.5
    return max(1, int(val))


def get_defense_stat(mon, category: str, stages: dict) -> int:
    key = "spd" if category == "special" else "def"
    val = calc_battle_stat(mon, key) * stage_mult(stages.get(key, 0))
    return max(1, int(val))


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
        key = (move or "tackle").lower()
        row = MOVES.get(key)
        if row:
            category, power, mtype, acc, stat_changes, ailment, ailment_chance, stat_chance = row
        else:
            category, power, mtype, acc = "physical", 40, "Normal", 100
            stat_changes, ailment, ailment_chance, stat_chance = (), "", 0, 0
        aname = attacker["name"]
        dname = defender["name"]

        if key == "rest" or key in HEAL_HALF:
            atk_hp = "player_hp" if attacker_is_player else "opponent_hp"
            mx = max_hp(attacker)
            if key == "rest":
                b[atk_hp] = mx
                self._set_major(attacker_is_player, "sleep")
                return f"**{aname}** used **{move}** and fell asleep!\n", False
            gained = min(mx - b[atk_hp], max(1, mx // 2))
            b[atk_hp] += max(0, gained)
            return f"**{aname}** used **{move}**! (+{max(0, gained)} HP)\n", False

        if key == "haze":
            b["player_stages"] = blank_stages()
            b["opponent_stages"] = blank_stages()
            return f"**{aname}** used **Haze**! Stat changes were wiped!\n", False

        self_boost = (
            category == "status"
            and not ailment
            and stat_changes
            and all(delta >= 0 for _, delta in stat_changes)
        )
        if category == "status" and not ailment and not stat_changes:
            return f"**{aname}** used **{move}**! Nothing happened.\n", False

        if not self_boost and random.uniform(0, 100) > self._hit_chance(acc, attacker_is_player):
            return f"**{aname}** used **{move}**! It missed!\n", False

        log = f"**{aname}** used **{move}**!\n"
        if power > 0:
            dtypes = TYPES.get(defender["name"], ["Normal"])
            eff = type_effectiveness(mtype, dtypes)
            if eff == 0:
                return log + f"It doesn't affect **{dname}**...\n", False
            status = b.get("player_status" if attacker_is_player else "opponent_status")
            atk = get_attack_stat(attacker, category, self._stages_for(attacker_is_player), status)
            defense = get_defense_stat(defender, category, self._stages_for(not attacker_is_player))
            mult = eff * (1.5 if mtype in TYPES.get(attacker["name"], []) else 1.0)
            dmg = calc_damage(attacker.get("level", 1), power, atk, defense, mult)
            b[hp_key] = max(0, b[hp_key] - dmg)
            log += f"({dmg} damage)\n"
            if eff > 1:
                log += "It's super effective!\n"
            elif eff < 1:
                log += "It's not very effective...\n"
            if b[hp_key] <= 0:
                return log, True

        if stat_changes:
            apply_stats = category == "status" or (stat_chance > 0 and random.randint(1, 100) <= stat_chance)
            if apply_stats:
                on_self = all(delta >= 0 for _, delta in stat_changes)
                log += self._change_stats(attacker_is_player if on_self else not attacker_is_player, stat_changes)

        if ailment and (category == "status" or (ailment_chance > 0 and random.randint(1, 100) <= ailment_chance)):
            log += self._inflict(not attacker_is_player, ailment, mtype)
        return log, False

    def _hit_chance(self, acc, attacker_is_player) -> float:
        atk_stages = self._stages_for(attacker_is_player)
        def_stages = self._stages_for(not attacker_is_player)
        ratio = stage_mult(atk_stages.get("acc", 0)) / stage_mult(def_stages.get("eva", 0))
        return max(1, min(100, acc * ratio))

    def _change_stats(self, target_is_player, changes) -> str:
        stages = self._stages_for(target_is_player)
        mon = self.battle["player_mon"] if target_is_player else self.battle["opponent_mon"]
        lines = ""
        for stat, delta in changes:
            cur = stages.get(stat, 0)
            label = STAT_LABEL.get(stat, stat)
            if (delta < 0 and cur <= -6) or (delta > 0 and cur >= 6):
                way = "lower" if delta < 0 else "higher"
                lines += f"**{mon['name']}**'s {label} won't go any {way}!\n"
                continue
            stages[stat] = max(-6, min(6, cur + delta))
            word = "rose" if delta > 0 else "fell"
            sharp = " sharply" if abs(delta) >= 2 else ""
            lines += f"**{mon['name']}**'s {label} {word}{sharp}!\n"
        return lines

    def _set_major(self, target_is_player, ailment):
        key = "player_status" if target_is_player else "opponent_status"
        turns = random.randint(2, 4) if ailment == "sleep" else 0
        self.battle[key] = {"name": ailment, "turns": turns}

    def _inflict(self, target_is_player, ailment, move_type) -> str:
        b = self.battle
        mon = b["player_mon"] if target_is_player else b["opponent_mon"]
        dname = mon["name"]
        if ailment == "leech-seed":
            key = "player_seeded" if target_is_player else "opponent_seeded"
            if b.get(key):
                return f"**{dname}** is already seeded!\n"
            b[key] = True
            return f"**{dname}** was seeded!\n"
        if ailment == "confusion":
            key = "player_confusion" if target_is_player else "opponent_confusion"
            if b.get(key):
                return f"**{dname}** is already confused!\n"
            b[key] = random.randint(2, 4)
            return f"**{dname}** became confused!\n"
        if ailment not in MAJOR_STATUS:
            return ""
        if not can_status(ailment, move_type, TYPES.get(dname, [])):
            return f"It doesn't affect **{dname}**...\n"
        skey = "player_status" if target_is_player else "opponent_status"
        if b.get(skey):
            return f"**{dname}** already has a status!\n"
        self._set_major(target_is_player, ailment)
        words = {
            "paralysis": "paralyzed",
            "poison": "poisoned",
            "burn": "burned",
            "sleep": "put to sleep",
            "freeze": "frozen",
        }
        return f"**{dname}** was {words[ailment]}!\n"

    def _start_status(self, is_player):
        b = self.battle
        mon = b["player_mon"] if is_player else b["opponent_mon"]
        name = mon["name"]
        skey = "player_status" if is_player else "opponent_status"
        ckey = "player_confusion" if is_player else "opponent_confusion"
        hp_key = "player_hp" if is_player else "opponent_hp"
        status = b.get(skey)
        text = ""
        if status and status.get("name") == "sleep":
            status["turns"] -= 1
            if status["turns"] <= 0:
                b[skey] = None
                text += f"**{name}** woke up!\n"
            else:
                return text + f"**{name}** is fast asleep!\n", True, False
        elif status and status.get("name") == "freeze":
            if random.random() < 0.2:
                b[skey] = None
                text += f"**{name}** thawed out!\n"
            else:
                return text + f"**{name}** is frozen solid!\n", True, False
        elif status and status.get("name") == "paralysis" and random.random() < 0.25:
            return text + f"**{name}** is fully paralyzed!\n", True, False

        confusion = b.get(ckey) or 0
        if confusion:
            confusion -= 1
            b[ckey] = confusion
            if confusion <= 0:
                text += f"**{name}** snapped out of confusion!\n"
            elif random.random() < 0.33:
                dmg = calc_damage(
                    mon.get("level", 1),
                    40,
                    get_attack_stat(mon, "physical", self._stages_for(is_player), b.get(skey)),
                    get_defense_stat(mon, "physical", self._stages_for(is_player)),
                )
                b[hp_key] = max(0, b[hp_key] - dmg)
                text += f"**{name}** hurt itself in its confusion! ({dmg})\n"
                return text, True, b[hp_key] <= 0
        return text, False, False

    def _chip(self, is_player):
        b = self.battle
        mon = b["player_mon"] if is_player else b["opponent_mon"]
        hp_key = "player_hp" if is_player else "opponent_hp"
        skey = "player_status" if is_player else "opponent_status"
        seed_key = "player_seeded" if is_player else "opponent_seeded"
        if b[hp_key] <= 0:
            return "", False
        text = ""
        status = b.get(skey)
        if status and status.get("name") in ("poison", "burn"):
            dmg = max(1, max_hp(mon) // 8)
            b[hp_key] = max(0, b[hp_key] - dmg)
            why = "hurt by its burn" if status["name"] == "burn" else "hurt by poison"
            text += f"**{mon['name']}** is {why}! ({dmg})\n"
            if b[hp_key] <= 0:
                return text, True
        if b.get(seed_key):
            dmg = max(1, max_hp(mon) // 8)
            b[hp_key] = max(0, b[hp_key] - dmg)
            other_hp = "opponent_hp" if is_player else "player_hp"
            other_mon = b["opponent_mon"] if is_player else b["player_mon"]
            b[other_hp] = min(max_hp(other_mon), b[other_hp] + dmg)
            text += f"Leech Seed sapped **{mon['name']}**! ({dmg})\n"
            if b[hp_key] <= 0:
                return text, True
        return text, False

    async def _run_side(self, is_player, move):
        log, skip, self_fainted = self._start_status(is_player)
        if self_fainted:
            extra, ended = await self._resolve_faint(is_player)
            return log + extra, ended
        if not skip:
            hit, defender_fainted = self._apply_move(is_player, move)
            log += hit
            if defender_fainted:
                extra, ended = await self._resolve_faint(not is_player)
                return log + extra, ended
        b = self.battle
        if b["player_hp"] <= 0 or b["opponent_hp"] <= 0:
            return log, False
        chip, self_fainted = self._chip(is_player)
        log += chip
        if self_fainted:
            extra, ended = await self._resolve_faint(is_player)
            return log + extra, ended
        return log, False

    async def do_turn(self, interaction: discord.Interaction, move: str, side: str):
        b = self.battle
        is_player = side == "p"

        if (is_player and b["player_hp"] <= 0) or (not is_player and b["opponent_hp"] <= 0):
            await interaction.response.send_message("That Pokémon is fainted!", ephemeral=True)
            return

        log, ended = await self._run_side(is_player, move)
        if ended:
            self._persist()
            await interaction.response.edit_message(content=log, view=None, embed=None)
            self.stop()
            return
        if not b.get("opponent_id") and is_player and b["opponent_hp"] > 0 and b["player_hp"] > 0:
            blog, ended = await self._run_side(False, random.choice(get_moves(b["opponent_mon"])))
            log += blog
            if ended:
                self._persist()
                await interaction.response.edit_message(content=log, view=None, embed=None)
                self.stop()
                return
        elif b.get("opponent_id"):
            self.current_turn = b["opponent_id"] if is_player else b["player_id"]

        self._persist()
        self.make_buttons()
        embed = self.make_embed()
        if self.current_turn == b["player_id"]:
            turn_msg = f"**{b.get('player_name') or 'Challenger'}'s turn** — hit a move"
        else:
            turn_msg = f"**{b['opponent_name']}'s turn** — hit a move"
        await interaction.response.edit_message(content=log + turn_msg, embed=embed, view=self)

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
            self.battle["player_status"] = None
            self.battle["player_confusion"] = 0
            self.battle["player_seeded"] = False
        else:
            self.battle["opponent_mon"] = nxt
            self.battle["opponent_hp"] = hp
            self.battle["opponent_stages"] = blank_stages()
            self.battle["opponent_status"] = None
            self.battle["opponent_confusion"] = 0
            self.battle["opponent_seeded"] = False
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
        gained = grant_evs(real_mon, loser_mon.get("stats") or {})
        if gained:
            pretty = {"hp": "HP", "atk": "Atk", "def": "Def", "spa": "SpA", "spd": "SpD", "spe": "Spe"}
            lines.append(", ".join(f"+{amt} {pretty[key]}" for key, amt in gained) + " EVs")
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

    def _status_tag(self, is_player) -> str:
        status = self.battle.get("player_status" if is_player else "opponent_status")
        if not status:
            return ""
        return {
            "paralysis": " PAR",
            "poison": " PSN",
            "burn": " BRN",
            "sleep": " SLP",
            "freeze": " FRZ",
        }.get(status.get("name"), "")