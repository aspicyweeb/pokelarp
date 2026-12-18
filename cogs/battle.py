"""
Pokelarp battle cog.

  !battle @user          team vs team. Both need a team. 5 coins, once per trainer per hour.
  !battle bot            grind one bot for XP. 3 coins, once every 10 minutes.
  !battle bot <pokemon>  send that Pokémon first.
  !team / !team add / !team remove / !team clear
  !moves <pokemon>       swap which 4 moves are equipped
  !hp <pokemon>
  !fainted
  !seen <pokemon>        how many times that species has spawned
"""

import math
import random
from datetime import datetime, timezone

import discord
from discord.ext import commands

import cogs as storage
from cogs import (
    find_owned, TYPES, BASE_STATS,
    POKEMON, NAME_TO_DEX, add_xp, get_sprite,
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


LEARNSET = {
    "Bulbasaur": [(1, "Tackle"), (4, "Growl"), (7, "Leech Seed"), (10, "Vine Whip"), (15, "Poison Powder"), (15, "Sleep Powder"), (20, "Razor Leaf"), (25, "Sweet Scent"), (32, "Growth"), (39, "Synthesis"), (46, "Solar Beam")],
    "Ivysaur": [(1, "Growl"), (1, "Leech Seed"), (1, "Tackle"), (10, "Vine Whip"), (15, "Poison Powder"), (15, "Sleep Powder"), (22, "Razor Leaf"), (29, "Sweet Scent"), (38, "Growth"), (47, "Synthesis"), (56, "Solar Beam")],
    "Venusaur": [(1, "Growl"), (1, "Leech Seed"), (1, "Tackle"), (1, "Vine Whip"), (15, "Poison Powder"), (15, "Sleep Powder"), (22, "Razor Leaf"), (29, "Sweet Scent"), (41, "Growth"), (53, "Synthesis"), (65, "Solar Beam")],
    "Charmander": [(1, "Growl"), (1, "Scratch"), (7, "Ember"), (13, "Smokescreen"), (15, "Leer"), (19, "Rage"), (25, "Scary Face"), (31, "Flamethrower"), (37, "Slash"), (43, "Dragon Rage"), (49, "Fire Spin")],
    "Charmeleon": [(1, "Ember"), (1, "Growl"), (1, "Scratch"), (13, "Smokescreen"), (15, "Leer"), (20, "Rage"), (27, "Scary Face"), (34, "Flamethrower"), (41, "Slash"), (48, "Dragon Rage"), (55, "Fire Spin")],
    "Charizard": [(1, "Ember"), (1, "Growl"), (1, "Leer"), (1, "Scratch"), (1, "Smokescreen"), (20, "Rage"), (27, "Scary Face"), (34, "Flamethrower"), (36, "Wing Attack"), (44, "Slash"), (54, "Dragon Rage"), (64, "Fire Spin")],
    "Squirtle": [(1, "Tackle"), (4, "Tail Whip"), (7, "Bubble"), (10, "Withdraw"), (13, "Water Gun"), (18, "Bite"), (23, "Rapid Spin"), (28, "Protect"), (33, "Rain Dance"), (40, "Skull Bash"), (47, "Hydro Pump")],
    "Wartortle": [(1, "Bubble"), (1, "Tackle"), (1, "Tail Whip"), (10, "Withdraw"), (13, "Water Gun"), (19, "Bite"), (25, "Rapid Spin"), (31, "Protect"), (37, "Rain Dance"), (45, "Skull Bash"), (53, "Hydro Pump")],
    "Blastoise": [(1, "Bubble"), (1, "Tackle"), (1, "Tail Whip"), (1, "Withdraw"), (13, "Water Gun"), (19, "Bite"), (25, "Rapid Spin"), (31, "Protect"), (42, "Rain Dance"), (55, "Skull Bash"), (68, "Hydro Pump")],
    "Caterpie": [(1, "String Shot"), (1, "Tackle")],
    "Metapod": [(1, "Harden")],
    "Butterfree": [(1, "Confusion"), (13, "Poison Powder"), (14, "Stun Spore"), (15, "Sleep Powder"), (18, "Supersonic"), (23, "Whirlwind"), (28, "Gust"), (34, "Psybeam"), (40, "Safeguard")],
    "Weedle": [(1, "Poison Sting"), (1, "String Shot")],
    "Kakuna": [(1, "Harden")],
    "Beedrill": [(1, "Fury Attack"), (15, "Focus Energy"), (20, "Twineedle"), (25, "Rage"), (30, "Pursuit"), (35, "Pin Missile"), (40, "Agility")],
    "Pidgey": [(1, "Tackle"), (5, "Sand Attack"), (9, "Gust"), (15, "Quick Attack"), (21, "Whirlwind"), (29, "Wing Attack"), (37, "Agility"), (47, "Mirror Move")],
    "Pidgeotto": [(1, "Gust"), (1, "Sand Attack"), (1, "Tackle"), (15, "Quick Attack"), (23, "Whirlwind"), (33, "Wing Attack"), (43, "Agility"), (55, "Mirror Move")],
    "Pidgeot": [(1, "Gust"), (1, "Quick Attack"), (1, "Sand Attack"), (1, "Tackle"), (23, "Whirlwind"), (33, "Wing Attack"), (46, "Agility"), (61, "Mirror Move")],
    "Rattata": [(1, "Tackle"), (1, "Tail Whip"), (7, "Quick Attack"), (13, "Hyper Fang"), (20, "Focus Energy"), (27, "Pursuit"), (34, "Super Fang")],
    "Raticate": [(1, "Quick Attack"), (1, "Tackle"), (1, "Tail Whip"), (13, "Hyper Fang"), (20, "Scary Face"), (27, "Focus Energy"), (30, "Pursuit"), (40, "Super Fang")],
    "Spearow": [(1, "Growl"), (1, "Peck"), (7, "Leer"), (13, "Fury Attack"), (25, "Pursuit"), (31, "Mirror Move"), (37, "Drill Peck"), (43, "Agility")],
    "Fearow": [(1, "Fury Attack"), (1, "Growl"), (1, "Leer"), (1, "Peck"), (26, "Pursuit"), (32, "Mirror Move"), (40, "Drill Peck"), (47, "Agility")],
    "Ekans": [(1, "Leer"), (1, "Wrap"), (9, "Poison Sting"), (15, "Bite"), (23, "Glare"), (29, "Screech"), (37, "Acid"), (43, "Haze")],
    "Arbok": [(1, "Bite"), (1, "Leer"), (1, "Poison Sting"), (1, "Wrap"), (25, "Glare"), (33, "Screech"), (43, "Acid"), (51, "Haze")],
    "Pikachu": [(1, "Growl"), (1, "Thunder Shock"), (6, "Tail Whip"), (8, "Thunder Wave"), (11, "Quick Attack"), (15, "Double Team"), (20, "Slam"), (26, "Swift"), (26, "Thunderbolt"), (33, "Agility"), (41, "Thunder"), (50, "Light Screen")],
    "Raichu": [(1, "Growl"), (1, "Quick Attack"), (1, "Tail Whip"), (1, "Thunder Shock"), (1, "Thunder Wave"), (1, "Thunderbolt")],
    "Sandshrew": [(1, "Scratch"), (6, "Defense Curl"), (11, "Sand Attack"), (17, "Poison Sting"), (23, "Slash"), (30, "Swift"), (37, "Fury Swipes"), (45, "Sandstorm")],
    "Sandslash": [(1, "Defense Curl"), (1, "Sand Attack"), (1, "Scratch"), (17, "Poison Sting"), (24, "Slash"), (33, "Swift"), (42, "Fury Swipes"), (52, "Sandstorm")],
    "Nidoran\u2640": [(1, "Growl"), (1, "Tackle"), (8, "Scratch"), (12, "Double Kick"), (17, "Poison Sting"), (23, "Tail Whip"), (30, "Bite"), (38, "Fury Swipes")],
    "Nidorina": [(1, "Growl"), (1, "Tackle"), (8, "Scratch"), (12, "Double Kick"), (19, "Poison Sting"), (27, "Tail Whip"), (36, "Bite"), (46, "Fury Swipes")],
    "Nidoqueen": [(1, "Double Kick"), (1, "Scratch"), (1, "Tackle"), (1, "Tail Whip"), (14, "Poison Sting"), (23, "Body Slam")],
    "Nidoran\u2642": [(1, "Leer"), (1, "Tackle"), (8, "Horn Attack"), (12, "Double Kick"), (17, "Poison Sting"), (23, "Focus Energy"), (30, "Fury Attack"), (38, "Horn Drill")],
    "Nidorino": [(1, "Leer"), (1, "Tackle"), (8, "Horn Attack"), (12, "Double Kick"), (19, "Poison Sting"), (27, "Focus Energy"), (36, "Fury Attack"), (46, "Horn Drill")],
    "Nidoking": [(1, "Double Kick"), (1, "Horn Attack"), (1, "Poison Sting"), (1, "Tackle"), (23, "Thrash")],
    "Clefairy": [(1, "Growl"), (1, "Pound"), (4, "Encore"), (8, "Sing"), (13, "Double Slap"), (19, "Minimize"), (26, "Defense Curl"), (34, "Metronome"), (43, "Moonlight"), (53, "Light Screen")],
    "Clefable": [(1, "Double Slap"), (1, "Metronome"), (1, "Minimize"), (1, "Moonlight"), (1, "Sing")],
    "Vulpix": [(1, "Ember"), (1, "Tail Whip"), (7, "Quick Attack"), (13, "Roar"), (19, "Confuse Ray"), (25, "Safeguard"), (31, "Flamethrower"), (37, "Fire Spin")],
    "Ninetales": [(1, "Confuse Ray"), (1, "Ember"), (1, "Quick Attack"), (1, "Roar"), (1, "Safeguard"), (1, "Tail Whip"), (43, "Fire Spin")],
    "Jigglypuff": [(1, "Sing"), (4, "Defense Curl"), (9, "Pound"), (14, "Disable"), (19, "Rollout"), (24, "Double Slap"), (29, "Rest"), (34, "Body Slam"), (39, "Double Edge")],
    "Wigglytuff": [(1, "Defense Curl"), (1, "Disable"), (1, "Double Slap"), (1, "Sing")],
    "Zubat": [(1, "Leech Life"), (6, "Supersonic"), (12, "Bite"), (19, "Confuse Ray"), (27, "Wing Attack"), (36, "Mean Look"), (46, "Haze")],
    "Golbat": [(1, "Leech Life"), (1, "Screech"), (1, "Supersonic"), (12, "Bite"), (19, "Confuse Ray"), (30, "Wing Attack"), (42, "Mean Look"), (55, "Haze")],
    "Oddish": [(1, "Absorb"), (7, "Sweet Scent"), (14, "Poison Powder"), (16, "Stun Spore"), (18, "Sleep Powder"), (23, "Acid"), (32, "Moonlight"), (39, "Petal Dance"), (46, "Solar Beam")],
    "Gloom": [(1, "Absorb"), (1, "Poison Powder"), (1, "Sweet Scent"), (16, "Stun Spore"), (18, "Sleep Powder"), (24, "Acid"), (35, "Moonlight"), (44, "Petal Dance"), (52, "Solar Beam")],
    "Vileplume": [(1, "Absorb"), (1, "Acid"), (1, "Petal Dance"), (1, "Sleep Powder"), (1, "Stun Spore"), (1, "Sweet Scent"), (15, "Poison Powder")],
    "Paras": [(1, "Scratch"), (7, "Stun Spore"), (13, "Poison Powder"), (19, "Leech Life"), (25, "Spore"), (31, "Slash"), (37, "Growth"), (43, "Giga Drain")],
    "Parasect": [(1, "Poison Powder"), (1, "Scratch"), (1, "Stun Spore"), (19, "Leech Life"), (28, "Spore"), (37, "Slash"), (46, "Growth"), (55, "Giga Drain")],
    "Venonat": [(1, "Disable"), (1, "Foresight"), (1, "Tackle"), (9, "Supersonic"), (17, "Confusion"), (20, "Poison Powder"), (25, "Leech Life"), (28, "Stun Spore"), (33, "Psybeam"), (36, "Sleep Powder"), (41, "Psychic")],
    "Venomoth": [(1, "Disable"), (1, "Foresight"), (1, "Supersonic"), (1, "Tackle"), (17, "Confusion"), (20, "Poison Powder"), (25, "Leech Life"), (28, "Stun Spore"), (31, "Gust"), (36, "Psybeam"), (42, "Sleep Powder"), (52, "Psychic")],
    "Diglett": [(1, "Scratch"), (5, "Growl"), (9, "Magnitude"), (17, "Dig"), (25, "Sand Attack"), (33, "Slash"), (41, "Earthquake"), (49, "Fissure")],
    "Dugtrio": [(1, "Growl"), (1, "Magnitude"), (1, "Scratch"), (1, "Tri Attack"), (17, "Dig"), (25, "Sand Attack"), (37, "Slash"), (49, "Earthquake"), (61, "Fissure")],
    "Meowth": [(1, "Growl"), (1, "Scratch"), (11, "Bite"), (20, "Pay Day"), (28, "Feint Attack"), (35, "Screech"), (41, "Fury Swipes"), (46, "Slash")],
    "Persian": [(1, "Bite"), (1, "Growl"), (1, "Scratch"), (20, "Pay Day"), (29, "Feint Attack"), (38, "Screech"), (46, "Fury Swipes"), (53, "Slash")],
    "Psyduck": [(1, "Scratch"), (5, "Tail Whip"), (10, "Disable"), (16, "Confusion"), (23, "Screech"), (31, "Psych Up"), (40, "Fury Swipes"), (50, "Hydro Pump")],
    "Golduck": [(1, "Confusion"), (1, "Disable"), (1, "Scratch"), (1, "Tail Whip"), (23, "Screech"), (31, "Psych Up"), (44, "Fury Swipes"), (58, "Hydro Pump")],
    "Mankey": [(1, "Leer"), (1, "Scratch"), (9, "Low Kick"), (15, "Karate Chop"), (21, "Fury Swipes"), (27, "Focus Energy"), (33, "Seismic Toss"), (39, "Cross Chop"), (45, "Screech"), (51, "Thrash")],
    "Primeape": [(1, "Leer"), (1, "Low Kick"), (1, "Rage"), (1, "Scratch"), (15, "Karate Chop"), (21, "Fury Swipes"), (27, "Focus Energy"), (36, "Seismic Toss"), (45, "Cross Chop"), (54, "Screech"), (63, "Thrash")],
    "Growlithe": [(1, "Bite"), (1, "Roar"), (9, "Ember"), (18, "Leer"), (26, "Take Down"), (34, "Flame Wheel"), (42, "Agility"), (50, "Flamethrower")],
    "Arcanine": [(1, "Ember"), (1, "Flame Wheel"), (1, "Leer"), (1, "Roar"), (1, "Take Down"), (50, "Extreme Speed")],
    "Poliwag": [(1, "Bubble"), (7, "Hypnosis"), (13, "Water Gun"), (19, "Double Slap"), (25, "Rain Dance"), (31, "Body Slam"), (37, "Belly Drum"), (38, "Amnesia"), (43, "Hydro Pump")],
    "Poliwhirl": [(1, "Bubble"), (1, "Hypnosis"), (1, "Water Gun"), (19, "Double Slap"), (27, "Rain Dance"), (35, "Body Slam"), (41, "Amnesia"), (43, "Belly Drum"), (51, "Hydro Pump")],
    "Poliwrath": [(1, "Body Slam"), (1, "Double Slap"), (1, "Hypnosis"), (1, "Submission"), (1, "Water Gun"), (51, "Mind Reader")],
    "Abra": [(1, "Teleport")],
    "Kadabra": [(1, "Confusion"), (1, "Kinesis"), (1, "Teleport"), (18, "Disable"), (21, "Psybeam"), (26, "Recover"), (31, "Future Sight"), (38, "Psychic"), (45, "Reflect")],
    "Alakazam": [(1, "Confusion"), (1, "Kinesis"), (1, "Teleport"), (18, "Disable"), (21, "Psybeam"), (26, "Recover"), (31, "Future Sight"), (38, "Psychic"), (45, "Reflect")],
    "Machop": [(1, "Leer"), (1, "Low Kick"), (7, "Focus Energy"), (13, "Karate Chop"), (19, "Seismic Toss"), (25, "Foresight"), (31, "Vital Throw"), (37, "Cross Chop"), (43, "Scary Face"), (49, "Submission")],
    "Machoke": [(1, "Focus Energy"), (1, "Leer"), (1, "Low Kick"), (15, "Karate Chop"), (19, "Seismic Toss"), (25, "Foresight"), (34, "Vital Throw"), (43, "Cross Chop"), (52, "Scary Face"), (61, "Submission")],
    "Machamp": [(1, "Focus Energy"), (1, "Leer"), (1, "Low Kick"), (15, "Karate Chop"), (19, "Seismic Toss"), (25, "Foresight"), (34, "Vital Throw"), (43, "Cross Chop"), (52, "Scary Face"), (61, "Submission")],
    "Bellsprout": [(1, "Vine Whip"), (6, "Growth"), (11, "Wrap"), (15, "Sleep Powder"), (17, "Poison Powder"), (19, "Stun Spore"), (23, "Acid"), (30, "Sweet Scent"), (37, "Razor Leaf"), (45, "Slam")],
    "Weepinbell": [(1, "Growth"), (1, "Vine Whip"), (1, "Wrap"), (15, "Sleep Powder"), (17, "Poison Powder"), (19, "Stun Spore"), (24, "Acid"), (33, "Sweet Scent"), (42, "Razor Leaf"), (54, "Slam")],
    "Victreebel": [(1, "Acid"), (1, "Razor Leaf"), (1, "Sleep Powder"), (1, "Stun Spore"), (1, "Sweet Scent"), (1, "Vine Whip"), (13, "Wrap"), (15, "Poison Powder")],
    "Tentacool": [(1, "Poison Sting"), (6, "Supersonic"), (12, "Constrict"), (19, "Acid"), (22, "Water Gun"), (25, "Bubble Beam"), (30, "Wrap"), (36, "Barrier"), (43, "Screech"), (49, "Hydro Pump")],
    "Tentacruel": [(1, "Constrict"), (1, "Poison Sting"), (1, "Supersonic"), (19, "Acid"), (22, "Water Gun"), (25, "Bubble Beam"), (30, "Wrap"), (38, "Barrier"), (47, "Screech"), (55, "Hydro Pump")],
    "Geodude": [(1, "Tackle"), (6, "Defense Curl"), (11, "Rock Throw"), (16, "Magnitude"), (21, "Self Destruct"), (26, "Harden"), (31, "Rollout"), (36, "Earthquake"), (41, "Explosion")],
    "Graveler": [(1, "Defense Curl"), (1, "Rock Throw"), (1, "Tackle"), (16, "Magnitude"), (21, "Self Destruct"), (27, "Harden"), (34, "Rollout"), (41, "Earthquake"), (48, "Explosion")],
    "Golem": [(1, "Defense Curl"), (1, "Magnitude"), (1, "Rock Throw"), (1, "Tackle"), (21, "Self Destruct"), (27, "Harden"), (34, "Rollout"), (41, "Earthquake"), (48, "Explosion")],
    "Ponyta": [(1, "Tackle"), (4, "Growl"), (8, "Tail Whip"), (13, "Ember"), (19, "Stomp"), (26, "Fire Spin"), (34, "Take Down"), (43, "Agility"), (53, "Fire Blast")],
    "Rapidash": [(1, "Ember"), (1, "Growl"), (1, "Tackle"), (1, "Tail Whip"), (19, "Stomp"), (26, "Fire Spin"), (34, "Take Down"), (40, "Fury Attack"), (47, "Agility"), (61, "Fire Blast")],
    "Slowpoke": [(1, "Curse"), (1, "Tackle"), (6, "Growl"), (15, "Water Gun"), (20, "Confusion"), (29, "Disable"), (34, "Headbutt"), (43, "Amnesia"), (48, "Psychic")],
    "Slowbro": [(1, "Curse"), (1, "Growl"), (1, "Tackle"), (1, "Water Gun"), (20, "Confusion"), (29, "Disable"), (34, "Headbutt"), (37, "Withdraw"), (46, "Amnesia"), (54, "Psychic")],
    "Magnemite": [(1, "Tackle"), (6, "Thunder Shock"), (11, "Supersonic"), (16, "Sonic Boom"), (21, "Thunder Wave"), (27, "Lock On"), (33, "Swift"), (39, "Screech"), (45, "Zap Cannon")],
    "Magneton": [(1, "Sonic Boom"), (1, "Supersonic"), (1, "Tackle"), (1, "Thunder Shock"), (21, "Thunder Wave"), (27, "Lock On"), (35, "Swift"), (35, "Tri Attack"), (43, "Screech"), (53, "Zap Cannon")],
    "Farfetch'd": [(1, "Peck"), (7, "Sand Attack"), (13, "Leer"), (19, "Fury Attack"), (25, "Swords Dance"), (31, "Agility"), (37, "Slash"), (44, "False Swipe")],
    "Doduo": [(1, "Growl"), (1, "Peck"), (9, "Pursuit"), (13, "Fury Attack"), (21, "Tri Attack"), (25, "Rage"), (33, "Drill Peck"), (37, "Agility")],
    "Dodrio": [(1, "Fury Attack"), (1, "Growl"), (1, "Peck"), (1, "Pursuit"), (21, "Tri Attack"), (25, "Rage"), (38, "Drill Peck"), (47, "Agility")],
    "Seel": [(1, "Headbutt"), (5, "Growl"), (16, "Aurora Beam"), (21, "Rest"), (32, "Take Down"), (37, "Ice Beam"), (48, "Safeguard")],
    "Dewgong": [(1, "Aurora Beam"), (1, "Growl"), (1, "Headbutt"), (21, "Rest"), (32, "Take Down"), (43, "Ice Beam"), (60, "Safeguard")],
    "Grimer": [(1, "Poison Gas"), (1, "Pound"), (5, "Harden"), (10, "Disable"), (16, "Sludge"), (23, "Minimize"), (31, "Screech"), (40, "Acid Armor"), (50, "Sludge Bomb")],
    "Muk": [(1, "Harden"), (1, "Poison Gas"), (1, "Pound"), (23, "Minimize"), (31, "Screech"), (37, "Disable"), (45, "Acid Armor"), (45, "Sludge"), (60, "Sludge Bomb")],
    "Shellder": [(1, "Tackle"), (1, "Withdraw"), (9, "Supersonic"), (17, "Aurora Beam"), (25, "Protect"), (33, "Leer"), (41, "Clamp"), (49, "Ice Beam")],
    "Cloyster": [(1, "Aurora Beam"), (1, "Clamp"), (1, "Protect"), (1, "Supersonic"), (1, "Withdraw"), (33, "Spikes"), (41, "Spike Cannon")],
    "Gastly": [(1, "Hypnosis"), (1, "Lick"), (8, "Spite"), (13, "Mean Look"), (16, "Curse"), (21, "Night Shade"), (28, "Confuse Ray"), (33, "Dream Eater"), (36, "Destiny Bond")],
    "Haunter": [(1, "Hypnosis"), (1, "Lick"), (1, "Spite"), (13, "Mean Look"), (16, "Curse"), (21, "Night Shade"), (31, "Confuse Ray"), (39, "Dream Eater"), (48, "Destiny Bond")],
    "Gengar": [(1, "Hypnosis"), (1, "Lick"), (1, "Spite"), (13, "Mean Look"), (16, "Curse"), (21, "Night Shade"), (31, "Confuse Ray"), (39, "Dream Eater"), (48, "Destiny Bond")],
    "Onix": [(1, "Screech"), (1, "Tackle"), (10, "Bind"), (14, "Rock Throw"), (23, "Harden"), (27, "Rage"), (36, "Sandstorm"), (40, "Slam")],
    "Drowzee": [(1, "Hypnosis"), (1, "Pound"), (10, "Disable"), (18, "Confusion"), (25, "Headbutt"), (31, "Poison Gas"), (36, "Meditate"), (40, "Psychic"), (43, "Psych Up"), (45, "Future Sight")],
    "Hypno": [(1, "Confusion"), (1, "Disable"), (1, "Hypnosis"), (1, "Pound"), (25, "Headbutt"), (33, "Poison Gas"), (40, "Meditate"), (49, "Psychic"), (55, "Psych Up"), (60, "Future Sight")],
    "Krabby": [(1, "Bubble"), (5, "Leer"), (12, "Vice Grip"), (16, "Harden"), (23, "Stomp"), (27, "Guillotine"), (34, "Protect"), (41, "Crabhammer")],
    "Kingler": [(1, "Bubble"), (1, "Leer"), (1, "Vice Grip"), (16, "Harden"), (23, "Stomp"), (27, "Guillotine"), (38, "Protect"), (49, "Crabhammer")],
    "Voltorb": [(1, "Tackle"), (9, "Screech"), (17, "Sonic Boom"), (23, "Self Destruct"), (29, "Rollout"), (33, "Light Screen"), (37, "Swift"), (39, "Explosion"), (41, "Mirror Coat")],
    "Electrode": [(1, "Screech"), (1, "Self Destruct"), (1, "Sonic Boom"), (1, "Tackle"), (29, "Rollout"), (34, "Light Screen"), (40, "Swift"), (44, "Explosion"), (48, "Mirror Coat")],
    "Exeggcute": [(1, "Barrage"), (1, "Hypnosis"), (7, "Reflect"), (13, "Leech Seed"), (19, "Confusion"), (25, "Stun Spore"), (31, "Poison Powder"), (37, "Sleep Powder"), (43, "Solar Beam")],
    "Exeggutor": [(1, "Barrage"), (1, "Confusion"), (1, "Hypnosis"), (19, "Stomp"), (31, "Egg Bomb")],
    "Cubone": [(1, "Growl"), (5, "Tail Whip"), (9, "Bone Club"), (13, "Headbutt"), (17, "Leer"), (21, "Focus Energy"), (25, "Bonemerang"), (29, "Rage"), (33, "False Swipe"), (37, "Thrash"), (41, "Bone Rush")],
    "Marowak": [(1, "Bone Club"), (1, "Growl"), (1, "Headbutt"), (1, "Tail Whip"), (17, "Leer"), (21, "Focus Energy"), (25, "Bonemerang"), (32, "Rage"), (39, "False Swipe"), (46, "Thrash"), (53, "Bone Rush")],
    "Hitmonlee": [(1, "Double Kick"), (6, "Meditate"), (11, "Rolling Kick"), (16, "Jump Kick"), (21, "Focus Energy"), (26, "High Jump Kick"), (31, "Mind Reader"), (36, "Foresight"), (41, "Endure"), (46, "Mega Kick"), (51, "Reversal")],
    "Hitmonchan": [(1, "Comet Punch"), (7, "Agility"), (13, "Pursuit"), (26, "Fire Punch"), (26, "Ice Punch"), (26, "Thunder Punch"), (32, "Mach Punch"), (38, "Mega Punch"), (44, "Detect"), (50, "Counter")],
    "Lickitung": [(1, "Lick"), (7, "Supersonic"), (13, "Defense Curl"), (19, "Stomp"), (25, "Wrap"), (31, "Disable"), (37, "Slam"), (43, "Screech")],
    "Koffing": [(1, "Poison Gas"), (1, "Tackle"), (9, "Smog"), (17, "Self Destruct"), (21, "Sludge"), (25, "Smokescreen"), (33, "Haze"), (41, "Explosion"), (45, "Destiny Bond")],
    "Weezing": [(1, "Poison Gas"), (1, "Self Destruct"), (1, "Smog"), (1, "Tackle"), (21, "Sludge"), (25, "Smokescreen"), (33, "Haze"), (44, "Explosion"), (51, "Destiny Bond")],
    "Rhyhorn": [(1, "Horn Attack"), (1, "Tail Whip"), (13, "Stomp"), (19, "Fury Attack"), (31, "Scary Face"), (37, "Horn Drill"), (49, "Take Down"), (50, "Leer"), (55, "Earthquake")],
    "Rhydon": [(1, "Fury Attack"), (1, "Horn Attack"), (1, "Stomp"), (1, "Tail Whip"), (31, "Scary Face"), (37, "Horn Drill"), (54, "Take Down"), (55, "Leer"), (65, "Earthquake")],
    "Chansey": [(1, "Pound"), (5, "Growl"), (9, "Tail Whip"), (13, "Soft Boiled"), (17, "Double Slap"), (23, "Minimize"), (29, "Sing"), (35, "Egg Bomb"), (41, "Defense Curl"), (49, "Light Screen"), (57, "Double Edge")],
    "Tangela": [(1, "Constrict"), (4, "Sleep Powder"), (10, "Absorb"), (13, "Poison Powder"), (19, "Vine Whip"), (25, "Bind"), (31, "Mega Drain"), (34, "Stun Spore"), (40, "Slam"), (46, "Growth")],
    "Kangaskhan": [(1, "Comet Punch"), (7, "Leer"), (13, "Bite"), (19, "Tail Whip"), (25, "Mega Punch"), (31, "Rage"), (37, "Endure"), (43, "Dizzy Punch"), (49, "Reversal")],
    "Horsea": [(1, "Bubble"), (8, "Smokescreen"), (15, "Leer"), (22, "Water Gun"), (29, "Twister"), (36, "Agility"), (43, "Hydro Pump")],
    "Seadra": [(1, "Bubble"), (1, "Leer"), (1, "Smokescreen"), (1, "Water Gun"), (29, "Twister"), (40, "Agility"), (51, "Hydro Pump")],
    "Goldeen": [(1, "Peck"), (1, "Tail Whip"), (10, "Supersonic"), (15, "Horn Attack"), (24, "Flail"), (29, "Fury Attack"), (38, "Waterfall"), (43, "Horn Drill"), (52, "Agility")],
    "Seaking": [(1, "Peck"), (1, "Tail Whip"), (10, "Supersonic"), (15, "Horn Attack"), (24, "Flail"), (29, "Fury Attack"), (41, "Waterfall"), (49, "Horn Drill"), (61, "Agility")],
    "Staryu": [(1, "Harden"), (1, "Tackle"), (7, "Water Gun"), (13, "Rapid Spin"), (19, "Recover"), (25, "Swift"), (31, "Bubble Beam"), (37, "Minimize"), (43, "Light Screen"), (50, "Hydro Pump")],
    "Starmie": [(1, "Bubble Beam"), (1, "Harden"), (1, "Rapid Spin"), (1, "Recover"), (1, "Tackle"), (1, "Water Gun"), (37, "Confuse Ray")],
    "Mr. Mime": [(1, "Barrier"), (6, "Confusion"), (11, "Substitute"), (16, "Meditate"), (21, "Double Slap"), (26, "Light Screen"), (26, "Reflect"), (31, "Encore"), (36, "Psybeam"), (41, "Baton Pass"), (46, "Safeguard")],
    "Scyther": [(1, "Leer"), (1, "Quick Attack"), (6, "Focus Energy"), (12, "Pursuit"), (18, "False Swipe"), (24, "Agility"), (30, "Wing Attack"), (36, "Slash"), (42, "Swords Dance"), (48, "Double Team")],
    "Jynx": [(1, "Lick"), (1, "Lovely Kiss"), (1, "Pound"), (1, "Powder Snow"), (21, "Double Slap"), (25, "Ice Punch"), (35, "Mean Look"), (41, "Body Slam"), (47, "Thrash"), (51, "Perish Song"), (57, "Blizzard")],
    "Electabuzz": [(1, "Leer"), (1, "Quick Attack"), (1, "Thunder Punch"), (17, "Light Screen"), (25, "Swift"), (34, "Thunder Shock"), (36, "Screech"), (47, "Thunderbolt"), (58, "Thunder")],
    "Magmar": [(1, "Ember"), (1, "Fire Punch"), (1, "Leer"), (1, "Smog"), (25, "Smokescreen"), (33, "Sunny Day"), (41, "Flamethrower"), (49, "Confuse Ray"), (57, "Fire Blast")],
    "Pinsir": [(1, "Vice Grip"), (7, "Focus Energy"), (13, "Bind"), (19, "Seismic Toss"), (25, "Harden"), (31, "Guillotine"), (37, "Submission"), (43, "Swords Dance"), (49, "Slash")],
    "Tauros": [(1, "Tackle"), (4, "Tail Whip"), (8, "Rage"), (13, "Horn Attack"), (19, "Scary Face"), (21, "Stomp"), (26, "Pursuit"), (34, "Rest"), (35, "Leer"), (43, "Thrash"), (53, "Take Down")],
    "Magikarp": [(1, "Splash"), (15, "Tackle"), (30, "Flail")],
    "Gyarados": [(1, "Tackle"), (1, "Thrash"), (20, "Bite"), (25, "Dragon Rage"), (30, "Leer"), (35, "Twister"), (40, "Hydro Pump"), (45, "Rain Dance"), (50, "Hyper Beam")],
    "Lapras": [(1, "Growl"), (1, "Sing"), (1, "Water Gun"), (8, "Mist"), (15, "Body Slam"), (22, "Confuse Ray"), (29, "Perish Song"), (36, "Ice Beam"), (43, "Rain Dance"), (50, "Safeguard"), (57, "Hydro Pump")],
    "Ditto": [(1, "Transform")],
    "Eevee": [(1, "Tackle"), (1, "Tail Whip"), (8, "Sand Attack"), (16, "Growl"), (23, "Quick Attack"), (30, "Bite"), (36, "Baton Pass"), (36, "Focus Energy"), (42, "Take Down")],
    "Vaporeon": [(1, "Tackle"), (1, "Tail Whip"), (8, "Sand Attack"), (16, "Water Gun"), (23, "Quick Attack"), (30, "Bite"), (36, "Aurora Beam"), (42, "Haze"), (42, "Mist"), (47, "Acid Armor"), (52, "Hydro Pump")],
    "Jolteon": [(1, "Tackle"), (1, "Tail Whip"), (8, "Sand Attack"), (16, "Thunder Shock"), (23, "Quick Attack"), (30, "Double Kick"), (36, "Pin Missile"), (42, "Thunder Wave"), (47, "Agility"), (52, "Thunder")],
    "Flareon": [(1, "Tackle"), (1, "Tail Whip"), (8, "Sand Attack"), (16, "Ember"), (23, "Quick Attack"), (30, "Bite"), (36, "Fire Spin"), (42, "Smog"), (47, "Leer"), (48, "Rage"), (52, "Flamethrower")],
    "Porygon": [(1, "Conversion"), (1, "Conversion 2"), (1, "Tackle"), (9, "Agility"), (12, "Psybeam"), (20, "Recover"), (24, "Sharpen"), (32, "Lock On"), (36, "Tri Attack"), (44, "Zap Cannon")],
    "Omanyte": [(1, "Constrict"), (1, "Withdraw"), (13, "Bite"), (19, "Water Gun"), (31, "Leer"), (34, "Horn Attack"), (37, "Protect"), (46, "Spike Cannon"), (49, "Ancient Power"), (55, "Hydro Pump")],
    "Omastar": [(1, "Bite"), (1, "Constrict"), (1, "Horn Attack"), (1, "Withdraw"), (19, "Water Gun"), (31, "Leer"), (37, "Protect"), (40, "Spike Cannon"), (54, "Ancient Power"), (65, "Hydro Pump")],
    "Kabuto": [(1, "Harden"), (1, "Scratch"), (10, "Absorb"), (19, "Leer"), (28, "Sand Attack"), (37, "Endure"), (39, "Slash"), (46, "Mega Drain"), (49, "Hydro Pump"), (55, "Ancient Power")],
    "Kabutops": [(1, "Absorb"), (1, "Harden"), (1, "Scratch"), (19, "Leer"), (28, "Sand Attack"), (37, "Endure"), (40, "Slash"), (51, "Mega Drain"), (53, "Hydro Pump"), (65, "Ancient Power")],
    "Aerodactyl": [(1, "Wing Attack"), (8, "Agility"), (15, "Bite"), (22, "Supersonic"), (29, "Ancient Power"), (36, "Scary Face"), (43, "Take Down"), (50, "Hyper Beam")],
    "Snorlax": [(1, "Tackle"), (8, "Amnesia"), (15, "Defense Curl"), (22, "Belly Drum"), (29, "Headbutt"), (36, "Rest"), (36, "Snore"), (41, "Harden"), (43, "Body Slam"), (48, "Double Edge"), (50, "Rollout"), (57, "Hyper Beam")],
    "Articuno": [(1, "Gust"), (1, "Peck"), (1, "Powder Snow"), (13, "Mist"), (25, "Agility"), (37, "Mind Reader"), (49, "Ice Beam"), (61, "Reflect"), (73, "Blizzard")],
    "Zapdos": [(1, "Peck"), (1, "Thunder Shock"), (13, "Thunder Wave"), (25, "Agility"), (37, "Detect"), (49, "Drill Peck"), (61, "Light Screen"), (73, "Thunder")],
    "Moltres": [(1, "Ember"), (1, "Peck"), (1, "Wing Attack"), (13, "Fire Spin"), (25, "Agility"), (37, "Endure"), (49, "Flamethrower"), (51, "Leer"), (61, "Safeguard"), (73, "Sky Attack")],
    "Dratini": [(1, "Leer"), (1, "Wrap"), (8, "Thunder Wave"), (15, "Twister"), (22, "Dragon Rage"), (29, "Slam"), (36, "Agility"), (43, "Safeguard"), (50, "Outrage"), (57, "Hyper Beam")],
    "Dragonair": [(1, "Leer"), (1, "Thunder Wave"), (1, "Twister"), (1, "Wrap"), (22, "Dragon Rage"), (29, "Slam"), (38, "Agility"), (47, "Safeguard"), (56, "Outrage"), (65, "Hyper Beam")],
    "Dragonite": [(1, "Leer"), (1, "Thunder Wave"), (1, "Twister"), (1, "Wrap"), (22, "Dragon Rage"), (29, "Slam"), (38, "Agility"), (47, "Safeguard"), (55, "Wing Attack"), (61, "Outrage"), (75, "Hyper Beam")],
    "Mewtwo": [(1, "Confusion"), (1, "Disable"), (11, "Barrier"), (22, "Swift"), (33, "Psych Up"), (44, "Future Sight"), (55, "Mist"), (66, "Psychic"), (77, "Amnesia"), (88, "Recover"), (99, "Safeguard")],
    "Mew": [(1, "Pound"), (10, "Transform"), (20, "Mega Punch"), (30, "Metronome"), (40, "Psychic"), (50, "Ancient Power")],
    "Chikorita": [(1, "Growl"), (1, "Tackle"), (8, "Razor Leaf"), (12, "Reflect"), (15, "Poison Powder"), (22, "Synthesis"), (29, "Body Slam"), (36, "Light Screen"), (43, "Safeguard"), (50, "Solar Beam")],
    "Bayleef": [(1, "Growl"), (1, "Razor Leaf"), (1, "Reflect"), (1, "Tackle"), (15, "Poison Powder"), (23, "Synthesis"), (31, "Body Slam"), (39, "Light Screen"), (47, "Safeguard"), (55, "Solar Beam")],
    "Meganium": [(1, "Growl"), (1, "Razor Leaf"), (1, "Reflect"), (1, "Tackle"), (15, "Poison Powder"), (23, "Synthesis"), (31, "Body Slam"), (41, "Light Screen"), (51, "Safeguard"), (61, "Solar Beam")],
    "Cyndaquil": [(1, "Leer"), (1, "Tackle"), (6, "Smokescreen"), (12, "Ember"), (19, "Quick Attack"), (27, "Flame Wheel"), (36, "Swift"), (46, "Flamethrower")],
    "Quilava": [(1, "Leer"), (1, "Smokescreen"), (1, "Tackle"), (12, "Ember"), (21, "Quick Attack"), (31, "Flame Wheel"), (42, "Swift"), (54, "Flamethrower")],
    "Typhlosion": [(1, "Ember"), (1, "Leer"), (1, "Smokescreen"), (1, "Tackle"), (21, "Quick Attack"), (31, "Flame Wheel"), (45, "Swift"), (60, "Flamethrower")],
    "Totodile": [(1, "Leer"), (1, "Scratch"), (7, "Rage"), (13, "Water Gun"), (20, "Bite"), (27, "Scary Face"), (35, "Slash"), (43, "Screech"), (52, "Hydro Pump")],
    "Croconaw": [(1, "Leer"), (1, "Rage"), (1, "Scratch"), (13, "Water Gun"), (21, "Bite"), (28, "Scary Face"), (37, "Slash"), (45, "Screech"), (55, "Hydro Pump")],
    "Feraligatr": [(1, "Leer"), (1, "Rage"), (1, "Scratch"), (1, "Water Gun"), (21, "Bite"), (28, "Scary Face"), (38, "Slash"), (47, "Screech"), (58, "Hydro Pump")],
    "Sentret": [(1, "Tackle"), (5, "Defense Curl"), (11, "Quick Attack"), (17, "Fury Swipes"), (25, "Slam"), (33, "Rest"), (41, "Amnesia")],
    "Furret": [(1, "Defense Curl"), (1, "Quick Attack"), (1, "Scratch"), (18, "Fury Swipes"), (28, "Slam"), (38, "Rest"), (48, "Amnesia")],
    "Hoothoot": [(1, "Growl"), (1, "Tackle"), (6, "Foresight"), (11, "Peck"), (16, "Hypnosis"), (22, "Reflect"), (28, "Take Down"), (34, "Confusion"), (48, "Dream Eater")],
    "Noctowl": [(1, "Foresight"), (1, "Growl"), (1, "Peck"), (1, "Tackle"), (16, "Hypnosis"), (25, "Reflect"), (33, "Take Down"), (41, "Confusion"), (57, "Dream Eater")],
    "Ledyba": [(1, "Tackle"), (8, "Supersonic"), (15, "Comet Punch"), (22, "Light Screen"), (22, "Reflect"), (22, "Safeguard"), (29, "Baton Pass"), (36, "Swift"), (43, "Agility"), (50, "Double Edge")],
    "Ledian": [(1, "Supersonic"), (1, "Tackle"), (15, "Comet Punch"), (24, "Light Screen"), (24, "Reflect"), (24, "Safeguard"), (33, "Baton Pass"), (42, "Swift"), (51, "Agility"), (60, "Double Edge")],
    "Spinarak": [(1, "Poison Sting"), (1, "String Shot"), (6, "Scary Face"), (11, "Constrict"), (17, "Night Shade"), (23, "Leech Life"), (30, "Fury Swipes"), (37, "Spider Web"), (45, "Agility"), (45, "Screech"), (53, "Psychic")],
    "Ariados": [(1, "Constrict"), (1, "Poison Sting"), (1, "Scary Face"), (1, "String Shot"), (17, "Night Shade"), (25, "Leech Life"), (34, "Fury Swipes"), (43, "Spider Web"), (53, "Agility"), (53, "Screech"), (63, "Psychic")],
    "Crobat": [(1, "Leech Life"), (1, "Screech"), (1, "Supersonic"), (12, "Bite"), (19, "Confuse Ray"), (30, "Wing Attack"), (42, "Mean Look"), (55, "Haze")],
    "Chinchou": [(1, "Bubble"), (1, "Thunder Wave"), (5, "Supersonic"), (13, "Flail"), (17, "Water Gun"), (25, "Spark"), (29, "Confuse Ray"), (37, "Take Down"), (41, "Hydro Pump")],
    "Lanturn": [(1, "Bubble"), (1, "Supersonic"), (1, "Thunder Wave"), (13, "Flail"), (17, "Water Gun"), (25, "Spark"), (33, "Confuse Ray"), (45, "Take Down"), (53, "Hydro Pump")],
    "Pichu": [(1, "Charm"), (1, "Thunder Shock"), (6, "Tail Whip"), (8, "Thunder Wave"), (11, "Sweet Kiss")],
    "Cleffa": [(1, "Charm"), (1, "Pound"), (4, "Encore"), (8, "Sing"), (13, "Sweet Kiss")],
    "Igglybuff": [(1, "Charm"), (1, "Sing"), (4, "Defense Curl"), (9, "Pound"), (14, "Sweet Kiss")],
    "Togepi": [(1, "Charm"), (1, "Growl"), (7, "Metronome"), (18, "Sweet Kiss"), (25, "Encore"), (31, "Safeguard"), (38, "Double Edge")],
    "Togetic": [(1, "Charm"), (1, "Growl"), (7, "Metronome"), (18, "Sweet Kiss"), (25, "Encore"), (31, "Safeguard"), (38, "Double Edge")],
    "Natu": [(1, "Leer"), (1, "Peck"), (10, "Night Shade"), (20, "Teleport"), (30, "Future Sight"), (40, "Confuse Ray"), (50, "Psychic")],
    "Xatu": [(1, "Leer"), (1, "Night Shade"), (1, "Peck"), (20, "Teleport"), (35, "Future Sight"), (50, "Confuse Ray"), (65, "Psychic")],
    "Mareep": [(1, "Growl"), (1, "Tackle"), (9, "Thunder Shock"), (16, "Thunder Wave"), (23, "Cotton Spore"), (30, "Light Screen"), (37, "Thunder")],
    "Flaaffy": [(1, "Growl"), (1, "Tackle"), (1, "Thunder Shock"), (18, "Thunder Wave"), (27, "Cotton Spore"), (36, "Light Screen"), (45, "Thunder")],
    "Ampharos": [(1, "Growl"), (1, "Tackle"), (1, "Thunder Shock"), (1, "Thunder Wave"), (27, "Cotton Spore"), (30, "Thunder Punch"), (42, "Light Screen"), (57, "Thunder")],
    "Bellossom": [(1, "Absorb"), (1, "Petal Dance"), (1, "Stun Spore"), (1, "Sweet Scent"), (55, "Solar Beam")],
    "Marill": [(1, "Tackle"), (3, "Defense Curl"), (6, "Tail Whip"), (10, "Water Gun"), (15, "Rollout"), (21, "Bubble Beam"), (28, "Double Edge"), (36, "Rain Dance")],
    "Azumarill": [(1, "Defense Curl"), (1, "Tackle"), (1, "Tail Whip"), (1, "Water Gun"), (15, "Rollout"), (25, "Bubble Beam"), (36, "Double Edge"), (48, "Rain Dance")],
    "Sudowoodo": [(1, "Mimic"), (1, "Rock Throw"), (10, "Flail"), (19, "Low Kick"), (28, "Rock Slide"), (37, "Feint Attack"), (46, "Slam")],
    "Politoed": [(1, "Double Slap"), (1, "Hypnosis"), (1, "Perish Song"), (1, "Water Gun"), (51, "Swagger")],
    "Hoppip": [(1, "Splash"), (5, "Synthesis"), (5, "Tail Whip"), (10, "Tackle"), (13, "Poison Powder"), (15, "Stun Spore"), (17, "Sleep Powder"), (20, "Leech Seed"), (25, "Cotton Spore"), (30, "Mega Drain")],
    "Skiploom": [(1, "Splash"), (1, "Synthesis"), (1, "Tackle"), (1, "Tail Whip"), (13, "Poison Powder"), (15, "Stun Spore"), (17, "Sleep Powder"), (22, "Leech Seed"), (29, "Cotton Spore"), (36, "Mega Drain")],
    "Jumpluff": [(1, "Splash"), (1, "Synthesis"), (1, "Tackle"), (1, "Tail Whip"), (13, "Poison Powder"), (15, "Stun Spore"), (17, "Sleep Powder"), (22, "Leech Seed"), (33, "Cotton Spore"), (44, "Mega Drain")],
    "Aipom": [(1, "Scratch"), (1, "Tail Whip"), (6, "Sand Attack"), (12, "Baton Pass"), (19, "Fury Swipes"), (27, "Swift"), (36, "Screech"), (46, "Agility")],
    "Sunkern": [(1, "Absorb"), (4, "Growth"), (10, "Mega Drain"), (19, "Sunny Day"), (31, "Synthesis"), (46, "Giga Drain")],
    "Sunflora": [(1, "Absorb"), (1, "Pound"), (4, "Growth"), (10, "Razor Leaf"), (19, "Sunny Day"), (31, "Petal Dance"), (46, "Solar Beam")],
    "Yanma": [(1, "Foresight"), (1, "Tackle"), (7, "Quick Attack"), (13, "Double Team"), (19, "Sonic Boom"), (25, "Detect"), (31, "Supersonic"), (37, "Swift"), (37, "Wing Attack"), (43, "Screech")],
    "Wooper": [(1, "Tail Whip"), (1, "Water Gun"), (11, "Slam"), (21, "Amnesia"), (31, "Earthquake"), (41, "Rain Dance"), (51, "Haze"), (51, "Mist")],
    "Quagsire": [(1, "Tail Whip"), (1, "Water Gun"), (11, "Slam"), (23, "Amnesia"), (35, "Earthquake"), (47, "Rain Dance"), (59, "Haze"), (59, "Mist")],
    "Espeon": [(1, "Tackle"), (1, "Tail Whip"), (8, "Sand Attack"), (16, "Confusion"), (23, "Quick Attack"), (30, "Swift"), (36, "Psybeam"), (42, "Psych Up"), (47, "Psychic"), (52, "Morning Sun")],
    "Umbreon": [(1, "Tackle"), (1, "Tail Whip"), (8, "Sand Attack"), (16, "Pursuit"), (23, "Quick Attack"), (30, "Confuse Ray"), (36, "Feint Attack"), (42, "Mean Look"), (47, "Screech"), (52, "Moonlight")],
    "Murkrow": [(1, "Peck"), (11, "Pursuit"), (16, "Haze"), (26, "Night Shade"), (31, "Feint Attack"), (41, "Mean Look")],
    "Slowking": [(1, "Curse"), (1, "Tackle"), (6, "Growl"), (15, "Water Gun"), (20, "Confusion"), (29, "Disable"), (34, "Headbutt"), (43, "Swagger"), (48, "Psychic")],
    "Misdreavus": [(1, "Growl"), (1, "Psywave"), (6, "Spite"), (12, "Confuse Ray"), (19, "Mean Look"), (27, "Psybeam"), (36, "Pain Split"), (46, "Perish Song")],
    "Unown": [(1, "Hidden Power")],
    "Wobbuffet": [(1, "Counter"), (1, "Destiny Bond"), (1, "Mirror Coat"), (1, "Safeguard")],
    "Girafarig": [(1, "Confusion"), (1, "Growl"), (1, "Stomp"), (1, "Tackle"), (20, "Agility"), (30, "Baton Pass"), (41, "Psybeam"), (54, "Crunch")],
    "Pineco": [(1, "Protect"), (1, "Tackle"), (8, "Self Destruct"), (15, "Take Down"), (22, "Rapid Spin"), (29, "Bide"), (36, "Explosion"), (43, "Spikes"), (50, "Double Edge")],
    "Forretress": [(1, "Protect"), (1, "Self Destruct"), (1, "Tackle"), (15, "Take Down"), (22, "Rapid Spin"), (29, "Bide"), (39, "Explosion"), (49, "Spikes"), (59, "Double Edge")],
    "Dunsparce": [(1, "Rage"), (5, "Defense Curl"), (13, "Glare"), (18, "Spite"), (26, "Pursuit"), (30, "Screech"), (38, "Take Down")],
    "Gligar": [(1, "Poison Sting"), (6, "Sand Attack"), (13, "Harden"), (20, "Quick Attack"), (28, "Feint Attack"), (36, "Slash"), (44, "Screech"), (52, "Guillotine")],
    "Steelix": [(1, "Screech"), (1, "Tackle"), (10, "Bind"), (14, "Rock Throw"), (23, "Harden"), (27, "Rage"), (36, "Sandstorm"), (40, "Slam"), (49, "Crunch")],
    "Snubbull": [(1, "Scary Face"), (1, "Tackle"), (4, "Tail Whip"), (8, "Charm"), (13, "Bite"), (19, "Lick"), (26, "Roar"), (34, "Rage"), (43, "Take Down")],
    "Granbull": [(1, "Scary Face"), (1, "Tackle"), (4, "Tail Whip"), (8, "Charm"), (13, "Bite"), (19, "Lick"), (28, "Roar"), (38, "Rage"), (51, "Take Down")],
    "Qwilfish": [(1, "Poison Sting"), (1, "Spikes"), (1, "Tackle"), (10, "Harden"), (10, "Minimize"), (19, "Water Gun"), (28, "Pin Missile"), (37, "Take Down"), (46, "Hydro Pump")],
    "Scizor": [(1, "Leer"), (1, "Quick Attack"), (6, "Focus Energy"), (12, "Pursuit"), (18, "False Swipe"), (24, "Agility"), (30, "Metal Claw"), (36, "Slash"), (42, "Swords Dance"), (48, "Double Team")],
    "Shuckle": [(1, "Constrict"), (1, "Withdraw"), (9, "Wrap"), (14, "Encore"), (23, "Safeguard"), (28, "Bide"), (37, "Rest")],
    "Heracross": [(1, "Leer"), (1, "Tackle"), (6, "Horn Attack"), (12, "Endure"), (19, "Fury Attack"), (27, "Counter"), (35, "Take Down"), (44, "Reversal"), (54, "Megahorn")],
    "Sneasel": [(1, "Leer"), (1, "Scratch"), (9, "Quick Attack"), (17, "Screech"), (25, "Feint Attack"), (33, "Fury Swipes"), (41, "Agility"), (49, "Slash"), (57, "Beat Up"), (65, "Metal Claw")],
    "Teddiursa": [(1, "Leer"), (1, "Scratch"), (8, "Lick"), (15, "Fury Swipes"), (22, "Feint Attack"), (29, "Rest"), (36, "Slash"), (43, "Snore"), (50, "Thrash")],
    "Ursaring": [(1, "Fury Swipes"), (1, "Leer"), (1, "Lick"), (1, "Scratch"), (22, "Feint Attack"), (29, "Rest"), (39, "Slash"), (49, "Snore"), (59, "Thrash")],
    "Slugma": [(1, "Smog"), (8, "Ember"), (15, "Rock Throw"), (22, "Harden"), (29, "Amnesia"), (36, "Flamethrower"), (43, "Rock Slide"), (50, "Body Slam")],
    "Magcargo": [(1, "Ember"), (1, "Rock Throw"), (1, "Smog"), (22, "Harden"), (29, "Amnesia"), (36, "Flamethrower"), (48, "Rock Slide"), (60, "Body Slam")],
    "Swinub": [(1, "Tackle"), (10, "Powder Snow"), (19, "Endure"), (28, "Take Down"), (37, "Mist"), (46, "Blizzard"), (55, "Amnesia")],
    "Piloswine": [(1, "Endure"), (1, "Horn Attack"), (1, "Powder Snow"), (28, "Take Down"), (33, "Fury Attack"), (42, "Mist"), (56, "Blizzard"), (70, "Amnesia")],
    "Corsola": [(1, "Tackle"), (7, "Harden"), (13, "Bubble"), (19, "Recover"), (25, "Bubble Beam"), (31, "Spike Cannon"), (37, "Mirror Coat"), (43, "Ancient Power")],
    "Remoraid": [(1, "Water Gun"), (11, "Lock On"), (22, "Aurora Beam"), (22, "Bubble Beam"), (22, "Psybeam"), (33, "Focus Energy"), (44, "Ice Beam"), (55, "Hyper Beam")],
    "Octillery": [(1, "Water Gun"), (11, "Constrict"), (22, "Aurora Beam"), (22, "Bubble Beam"), (22, "Psybeam"), (25, "Octazooka"), (38, "Focus Energy"), (54, "Ice Beam"), (70, "Hyper Beam")],
    "Delibird": [(1, "Present")],
    "Mantine": [(1, "Bubble"), (1, "Tackle"), (10, "Supersonic"), (18, "Bubble Beam"), (25, "Take Down"), (32, "Agility"), (40, "Wing Attack"), (49, "Confuse Ray")],
    "Skarmory": [(1, "Leer"), (1, "Peck"), (13, "Sand Attack"), (19, "Swift"), (25, "Agility"), (37, "Fury Attack"), (49, "Steel Wing")],
    "Houndour": [(1, "Ember"), (1, "Leer"), (7, "Roar"), (13, "Smog"), (20, "Bite"), (27, "Feint Attack"), (35, "Flamethrower"), (43, "Crunch")],
    "Houndoom": [(1, "Ember"), (1, "Leer"), (7, "Roar"), (13, "Smog"), (20, "Bite"), (30, "Feint Attack"), (41, "Flamethrower"), (52, "Crunch")],
    "Kingdra": [(1, "Bubble"), (1, "Leer"), (1, "Smokescreen"), (1, "Water Gun"), (29, "Twister"), (40, "Agility"), (51, "Hydro Pump")],
    "Phanpy": [(1, "Growl"), (1, "Tackle"), (9, "Defense Curl"), (17, "Flail"), (25, "Take Down"), (33, "Rollout"), (41, "Endure"), (49, "Double Edge")],
    "Donphan": [(1, "Growl"), (1, "Horn Attack"), (9, "Defense Curl"), (17, "Flail"), (25, "Fury Attack"), (33, "Rollout"), (41, "Rapid Spin"), (49, "Earthquake")],
    "Porygon2": [(1, "Conversion"), (1, "Conversion 2"), (1, "Tackle"), (9, "Agility"), (12, "Psybeam"), (20, "Recover"), (24, "Defense Curl"), (32, "Lock On"), (36, "Tri Attack"), (44, "Zap Cannon")],
    "Stantler": [(1, "Tackle"), (8, "Leer"), (15, "Hypnosis"), (23, "Stomp"), (31, "Sand Attack"), (40, "Take Down"), (49, "Confuse Ray")],
    "Smeargle": [(1, "Sketch")],
    "Tyrogue": [(1, "Tackle")],
    "Hitmontop": [(1, "Rolling Kick"), (7, "Focus Energy"), (13, "Pursuit"), (19, "Quick Attack"), (25, "Rapid Spin"), (31, "Counter"), (37, "Agility"), (43, "Detect"), (49, "Triple Kick")],
    "Smoochum": [(1, "Lick"), (1, "Pound"), (9, "Sweet Kiss"), (13, "Powder Snow"), (21, "Confusion"), (25, "Sing"), (33, "Mean Look"), (37, "Psychic"), (45, "Perish Song"), (49, "Blizzard")],
    "Elekid": [(1, "Leer"), (1, "Quick Attack"), (9, "Thunder Punch"), (17, "Light Screen"), (25, "Swift"), (33, "Screech"), (41, "Thunderbolt"), (49, "Thunder")],
    "Magby": [(1, "Ember"), (7, "Leer"), (13, "Smog"), (19, "Fire Punch"), (25, "Smokescreen"), (31, "Sunny Day"), (37, "Flamethrower"), (43, "Confuse Ray"), (49, "Fire Blast")],
    "Miltank": [(1, "Tackle"), (4, "Growl"), (8, "Defense Curl"), (13, "Stomp"), (19, "Milk Drink"), (26, "Bide"), (34, "Rollout"), (43, "Body Slam"), (53, "Heal Bell")],
    "Blissey": [(1, "Pound"), (4, "Growl"), (7, "Tail Whip"), (10, "Soft Boiled"), (13, "Double Slap"), (18, "Minimize"), (23, "Sing"), (28, "Egg Bomb"), (33, "Defense Curl"), (40, "Light Screen"), (47, "Double Edge")],
    "Raikou": [(1, "Bite"), (1, "Leer"), (11, "Thunder Shock"), (21, "Roar"), (31, "Quick Attack"), (41, "Spark"), (51, "Reflect"), (61, "Crunch"), (71, "Thunder")],
    "Entei": [(1, "Bite"), (1, "Leer"), (11, "Ember"), (21, "Roar"), (31, "Fire Spin"), (41, "Stomp"), (51, "Flamethrower"), (61, "Swagger"), (71, "Fire Blast")],
    "Suicune": [(1, "Bite"), (1, "Leer"), (11, "Bubble Beam"), (11, "Water Gun"), (21, "Rain Dance"), (21, "Roar"), (31, "Gust"), (41, "Aurora Beam"), (51, "Mist"), (61, "Mirror Coat"), (71, "Hydro Pump")],
    "Larvitar": [(1, "Bite"), (1, "Leer"), (8, "Sandstorm"), (15, "Screech"), (22, "Rock Slide"), (29, "Thrash"), (36, "Scary Face"), (43, "Crunch"), (50, "Earthquake"), (57, "Hyper Beam")],
    "Pupitar": [(1, "Bite"), (1, "Leer"), (1, "Sandstorm"), (1, "Screech"), (22, "Rock Slide"), (29, "Thrash"), (38, "Scary Face"), (47, "Crunch"), (56, "Earthquake"), (65, "Hyper Beam")],
    "Tyranitar": [(1, "Bite"), (1, "Leer"), (1, "Sandstorm"), (1, "Screech"), (22, "Rock Slide"), (29, "Thrash"), (38, "Scary Face"), (47, "Crunch"), (61, "Earthquake"), (75, "Hyper Beam")],
    "Lugia": [(1, "Aeroblast"), (11, "Safeguard"), (22, "Gust"), (33, "Recover"), (44, "Hydro Pump"), (55, "Rain Dance"), (66, "Swift"), (77, "Whirlwind"), (88, "Ancient Power"), (99, "Future Sight")],
    "Ho-Oh": [(1, "Sacred Fire"), (11, "Safeguard"), (22, "Gust"), (33, "Recover"), (44, "Fire Blast"), (55, "Sunny Day"), (66, "Swift"), (77, "Whirlwind"), (88, "Ancient Power"), (99, "Future Sight")],
    "Celebi": [(1, "Confusion"), (1, "Heal Bell"), (1, "Leech Seed"), (1, "Recover"), (10, "Safeguard"), (20, "Ancient Power"), (30, "Future Sight"), (40, "Baton Pass"), (50, "Perish Song")],
}


WEATHER_NAMES = {"rain dance", "sunny day", "sandstorm"}


def moves_from_table(name, level) -> list[str]:
    table = LEARNSET.get(name) or []
    level = max(1, int(level or 1))
    return [move for lv, move in table if lv <= level]


def move_pool(mon) -> list[str]:
    raw = list(mon.get("moves") or [])
    if not raw:
        raw = moves_from_table(mon.get("name"), mon.get("level", 1))
    if not raw:
        types = TYPES.get(mon["name"], ["Normal"])
        t = types[0].lower()
        fallback = {
            "fire": ["Ember", "Tackle", "Growl", "Scratch"],
            "water": ["Water Gun", "Tackle", "Tail Whip", "Scratch"],
            "grass": ["Vine Whip", "Tackle", "Growl", "Scratch"],
            "electric": ["Thunder Shock", "Tackle", "Growl", "Quick Attack"],
            "normal": ["Tackle", "Scratch", "Growl", "Quick Attack"],
        }
        raw = list(fallback.get(t, ["Tackle", "Scratch", "Growl", "Quick Attack"]))
    seen = set()
    moves = []
    for move in raw:
        if not move:
            continue
        key = str(move).lower()
        if key in seen:
            continue
        seen.add(key)
        moves.append(str(move))
    return moves


def get_moves(mon) -> list[str]:
    pool = move_pool(mon)
    by_name = {m.lower(): m for m in pool}
    picked = []
    if mon.get("equipped"):
        for move in mon["equipped"]:
            canon = by_name.get(str(move).lower())
            if canon and canon.lower() not in {p.lower() for p in picked}:
                picked.append(canon)
    if not picked:
        if mon.get("moves"):
            picked = list(pool[:4])
        else:
            picked = list(pool[-4:])
            for move in pool:
                if move.lower() in WEATHER_NAMES and move.lower() not in {p.lower() for p in picked}:
                    picked = (picked[:3] + [move]) if len(picked) >= 4 else picked + [move]
                    break
    return picked[:4]


def set_equipped(mon, moves):
    mon["equipped"] = list(moves)[:4]


def sync_moves(mon) -> list[str]:
    """Add every level-up move this species should know by its current level."""
    table = LEARNSET.get(mon.get("name")) or []
    if not table:
        return []
    level = max(1, int(mon.get("level") or 1))
    known = []
    seen = set()
    for move in mon.get("moves") or []:
        key = str(move).lower()
        if not key or key in seen:
            continue
        seen.add(key)
        known.append(str(move))
    fresh = []
    for lv, move in table:
        if lv <= level and move.lower() not in seen:
            known.append(move)
            seen.add(move.lower())
            fresh.append(move)
    if fresh:
        mon["moves"] = known
    return fresh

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
    ratio = atk / max(defense, 1)
    typical_hp = 90 + max(1, int(level))
    damage = (power / 40) * ratio * typical_hp * 0.16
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
    if maximum <= 0:
        return "▱▱▱▱▱▱▱▱▱▱"
    filled = round(10 * current / maximum)
    filled = max(0, min(10, filled))
    return "▰" * filled + "▱" * (10 - filled)


TYPE_COLOR = {
    "Normal": 0xA8A77A, "Fire": 0xEE8130, "Water": 0x6390F0, "Electric": 0xF7D02C,
    "Grass": 0x7AC74C, "Ice": 0x96D9D6, "Fighting": 0xC22E28, "Poison": 0xA33EA1,
    "Ground": 0xE2BF65, "Flying": 0xA98FF3, "Psychic": 0xF95587, "Bug": 0xA6B91A,
    "Rock": 0xB6A136, "Ghost": 0x735797, "Dragon": 0x6F35FC, "Dark": 0x705746,
    "Steel": 0xB7B7CE, "Fairy": 0xD685AD,
}


def card_color(mon) -> int:
    if mon.get("shiny"):
        return 0xFFD700
    types = TYPES.get(mon.get("name"), ["Normal"])
    return TYPE_COLOR.get(types[0], 0xFF69B4)


def mon_card(mon, hp, *, who: str = "") -> discord.Embed:
    shiny = bool(mon.get("shiny"))
    types = " / ".join(TYPES.get(mon.get("name"), ["???"]))
    title = f"{'✨ ' if shiny else ''}{mon['name']}"
    if who:
        title = f"{who} · {title}"
    mx = max_hp(mon)
    cur = max(0, int(hp))
    state = "Fainted" if cur <= 0 else f"{cur}/{mx}"
    embed = discord.Embed(
        title=title,
        description=f"Lv.{mon.get('level', 1)} · {types}\n{hp_bar(cur, mx)}  {state}",
        color=card_color(mon),
    )
    dex = mon.get("dex") or NAME_TO_DEX.get(mon.get("name"))
    if dex:
        embed.set_thumbnail(url=get_sprite(dex, shiny))
    return embed


def art_url(mon) -> str | None:
    dex = mon.get("dex") or NAME_TO_DEX.get(mon.get("name"))
    if not dex:
        return None
    folder = "shiny/" if mon.get("shiny") else ""
    return (
        "https://raw.githubusercontent.com/PokeAPI/sprites/master/"
        f"sprites/pokemon/other/official-artwork/{folder}{dex}.png"
    )


FLEE_LINES = (
    "Got away safely!",
    "Nope.",
    "Not worth it.",
    "See ya.",
    "We're out.",
)

WEATHER_CARDS = {
    "rain": {
        "title": "It's raining",
        "line": "Water moves hit harder. Fire moves are weaker.",
        "color": 0x5B8DEF,
        "cast": "It started to rain!",
        "again": "The rain kept falling.",
        "stop": "The rain stopped.",
    },
    "sun": {
        "title": "The sunlight is harsh",
        "line": "Fire moves hit harder. Water moves are weaker.",
        "color": 0xF7C948,
        "cast": "The sunlight turned harsh!",
        "again": "The sun stayed high.",
        "stop": "The sunlight faded.",
    },
    "sand": {
        "title": "A sandstorm kicked up",
        "line": "Anything not Rock, Ground, or Steel takes a little damage.",
        "color": 0xE2BF65,
        "cast": "A sandstorm kicked up!",
        "again": "The sand kept swirling.",
        "stop": "The sandstorm died down.",
    },
}

WEATHER_BY_MOVE = {
    "rain dance": "rain",
    "sunny day": "sun",
    "sandstorm": "sand",
}

# Protect is +4 so it lands before the hit it is supposed to block.
PRIORITY = {
    "protect": 4,
    "detect": 4,
    "extreme speed": 2,
    "quick attack": 1,
    "mach punch": 1,
}
PROTECT_MOVES = {"protect", "detect"}
PHAZING_MOVES = {"roar", "whirlwind"}


def move_priority(move: str) -> int:
    return PRIORITY.get((move or "").lower(), 0)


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


class MoveSetView(discord.ui.View):
    def __init__(self, owner_id: int, mon: dict, timeout=120):
        super().__init__(timeout=timeout)
        self.owner_id = owner_id
        self.mon = mon
        self.incoming = None
        self.pool = []
        self.make_buttons()

    def render(self) -> discord.Embed:
        equipped = get_moves(self.mon)
        lines = [f"{i}. {move}" for i, move in enumerate(equipped, 1)]
        desc = "**Equipped**\n" + "\n".join(lines)
        fresh = getattr(self, "fresh", None) or []
        if fresh:
            shown = ", ".join(f"**{m}**" for m in fresh[:8])
            if len(fresh) > 8:
                shown += f" +{len(fresh) - 8}"
            desc = f"Learned {shown}.\n\n" + desc
        if self.incoming:
            desc += f"\n\nReplace which move with **{self.incoming}**?"
        elif self.pool:
            desc += "\n\nPick a move to swap in."
        else:
            desc += "\n\nThat's every move it knows."
        return discord.Embed(title=f"{self.mon['name']} moves", description=desc, color=0xFF69B4)

    def make_buttons(self):
        self.clear_items()
        equipped = get_moves(self.mon)
        if self.incoming:
            for i, move in enumerate(equipped):
                btn = discord.ui.Button(
                    label=f"Forget {move}"[:80],
                    style=discord.ButtonStyle.primary,
                    custom_id=f"slot_{i}",
                    row=0,
                )
                btn.callback = self.slot_callback
                self.add_item(btn)
            back = discord.ui.Button(label="Back", style=discord.ButtonStyle.secondary, custom_id="moveback", row=1)
            back.callback = self.back_callback
            self.add_item(back)
            return
        equipped_names = {m.lower() for m in equipped}
        self.pool = [m for m in move_pool(self.mon) if m.lower() not in equipped_names][:20]
        for i, move in enumerate(self.pool):
            btn = discord.ui.Button(
                label=move[:80],
                style=discord.ButtonStyle.secondary,
                custom_id=f"pool_{i}",
                row=i // 5,
            )
            btn.callback = self.pool_callback
            self.add_item(btn)

    async def pool_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Not your Pokémon.", ephemeral=True)
            return
        idx = int(interaction.data["custom_id"].split("_", 1)[1])
        if idx >= len(self.pool):
            await interaction.response.send_message("That move isn't there.", ephemeral=True)
            return
        self.incoming = self.pool[idx]
        self.make_buttons()
        await interaction.response.edit_message(embed=self.render(), view=self)

    async def slot_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Not your Pokémon.", ephemeral=True)
            return
        idx = int(interaction.data["custom_id"].split("_", 1)[1])
        equipped = get_moves(self.mon)
        if idx >= len(equipped) or not self.incoming:
            await interaction.response.send_message("Pick a move first.", ephemeral=True)
            return
        equipped[idx] = self.incoming
        set_equipped(self.mon, equipped)
        storage.save()
        self.incoming = None
        self.make_buttons()
        await interaction.response.edit_message(embed=self.render(), view=self)

    async def back_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Not your Pokémon.", ephemeral=True)
            return
        self.incoming = None
        self.make_buttons()
        await interaction.response.edit_message(embed=self.render(), view=self)

    async def on_timeout(self):
        if self.message:
            await self.message.edit(view=None)


class BattleView(discord.ui.View):
    def __init__(self, battle: dict, timeout=180):
        super().__init__(timeout=timeout)
        self.battle = battle
        self.message = None
        self.current_turn = battle["player_id"]

    async def on_timeout(self):
        self._persist()
        if self.message:
            await self.message.edit(content="Battle timed out. HP was saved.", view=None, embeds=[])

    def make_buttons(self, swap_pick=False):
        self.clear_items()
        is_player = self.current_turn == self.battle["player_id"]
        user_id = self.battle["player_id"] if is_player else self.battle.get("opponent_id")
        mon = self.battle["player_mon"] if is_player else self.battle["opponent_mon"]
        if swap_pick:
            self.swap_choices = self._bench(user_id, mon.get("id"))
            for i, choice in enumerate(self.swap_choices[:5]):
                btn = discord.ui.Button(
                    label=choice["name"][:80],
                    style=discord.ButtonStyle.primary,
                    custom_id=f"in_{i}",
                )
                btn.callback = self.swap_pick_callback
                self.add_item(btn)
            back = discord.ui.Button(label="Back", style=discord.ButtonStyle.secondary, custom_id="swapback")
            back.callback = self.swap_back_callback
            self.add_item(back)
            return
        prefix = "p" if is_player else "o"
        moves = get_moves(mon)
        style = discord.ButtonStyle.success if is_player else discord.ButtonStyle.secondary
        buttons = []
        for i, move in enumerate(moves):
            btn = discord.ui.Button(label=str(move)[:80], style=style, custom_id=f"{prefix}_{i}")
            btn.callback = self.move_callback
            buttons.append(btn)
        if self._bench(user_id, mon.get("id")):
            swap = discord.ui.Button(label="Swap", style=discord.ButtonStyle.primary, custom_id="swap")
            swap.callback = self.swap_callback
            buttons.append(swap)
        flee = discord.ui.Button(label="Flee", style=discord.ButtonStyle.danger, custom_id="flee")
        flee.callback = self.flee_callback
        buttons.append(flee)
        for n, btn in enumerate(buttons):
            btn.row = n // 5
            self.add_item(btn)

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
        b = self.battle
        is_player = interaction.user.id == b["player_id"]
        mon = b["player_mon"] if is_player else b["opponent_mon"]
        self._persist()
        embed = discord.Embed(
            title=random.choice(FLEE_LINES),
            description=f"**{mon['name']}** fled. HP was saved.",
            color=card_color(mon),
        )
        url = art_url(mon)
        if url:
            embed.set_image(url=url)
        embed.set_footer(text=interaction.user.display_name)
        await interaction.response.edit_message(content="", embeds=[embed], view=None)
        self.stop()

    def _bench(self, user_id, current_id):
        if not user_id:
            return []
        user = storage.data.get("users", {}).get(str(user_id), {})
        mons = {m.get("id"): m for m in user.get("pokemon", []) if m.get("id")}
        out = []
        for mid in user.get("team", []):
            if mid == current_id:
                continue
            mon = mons.get(mid)
            if mon and not is_fainted(mon):
                out.append(mon)
        return out

    def _turn_line(self) -> str:
        b = self.battle
        if self.current_turn == b["player_id"]:
            return f"**{b.get('player_name') or 'Challenger'}'s turn** — hit a move"
        return f"**{b['opponent_name']}'s turn** — hit a move"

    async def swap_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.current_turn:
            await interaction.response.send_message("Not your turn.", ephemeral=True)
            return
        self.make_buttons(swap_pick=True)
        choices = getattr(self, "swap_choices", None) or []
        if not choices:
            self.make_buttons()
            await interaction.response.send_message("Nobody else on your team is healthy.", ephemeral=True)
            return
        cards = [mon_card(mon, current_or_full(mon)) for mon in choices[:5]]
        await interaction.response.edit_message(content="Who's coming in?", embeds=cards, view=self)

    async def swap_back_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.current_turn:
            await interaction.response.send_message("Not your turn.", ephemeral=True)
            return
        self.make_buttons()
        await interaction.response.edit_message(
            content=self._turn_line(),
            embeds=self.make_embeds(),
            view=self,
        )

    def _bring_in(self, is_player: bool, new_mon) -> str:
        b = self.battle
        if is_player:
            old = b["player_mon"]
            self._save_hp(b["player_id"], old, b["player_hp"])
            b["player_mon"] = new_mon
            b["player_hp"] = current_or_full(new_mon)
            b["player_stages"] = blank_stages()
            b["player_status"] = None
            b["player_confusion"] = 0
            b["player_seeded"] = False
            b["player_protect"] = False
            b["player_last"] = ""
        else:
            old = b["opponent_mon"]
            self._save_hp(b.get("opponent_id"), old, b["opponent_hp"])
            b["opponent_mon"] = new_mon
            b["opponent_hp"] = current_or_full(new_mon)
            b["opponent_stages"] = blank_stages()
            b["opponent_status"] = None
            b["opponent_confusion"] = 0
            b["opponent_seeded"] = False
            b["opponent_protect"] = False
            b["opponent_last"] = ""
        return old["name"]

    async def swap_pick_callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.current_turn:
            await interaction.response.send_message("Not your turn.", ephemeral=True)
            return
        custom_id = interaction.data["custom_id"]
        try:
            idx = int(custom_id.split("_", 1)[1])
        except (IndexError, ValueError):
            await interaction.response.send_message("That swap broke. Hit Back.", ephemeral=True)
            return
        choices = getattr(self, "swap_choices", None) or []
        if idx < 0 or idx >= len(choices):
            await interaction.response.send_message("That Pokémon isn't available.", ephemeral=True)
            return
        b = self.battle
        b["player_move"] = None
        b["opponent_move"] = None
        is_player = interaction.user.id == b["player_id"]
        choice = choices[idx]
        old_name = self._bring_in(is_player, choice)
        log = f"**{old_name}**, come back!\nGo, **{choice['name']}**!\n"
        wlog, ended = await self._finish_round()
        log += wlog
        if ended:
            self._persist()
            await interaction.response.edit_message(**self._end_kwargs(log))
            self.stop()
            return
        ended = False
        if not b.get("opponent_id"):
            if is_player and b["opponent_hp"] > 0 and b["player_hp"] > 0:
                blog, ended = await self._run_side(False, random.choice(get_moves(b["opponent_mon"])))
                log += blog
                if not ended:
                    wlog, ended = await self._finish_round()
                    log += wlog
        else:
            self.current_turn = b["opponent_id"] if is_player else b["player_id"]
        if ended:
            self._persist()
            await interaction.response.edit_message(**self._end_kwargs(log))
            self.stop()
            return
        self._persist()
        self.make_buttons()
        await interaction.response.edit_message(
            content=log + self._turn_line(),
            embeds=self.make_embeds(),
            view=self,
        )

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

        if key == "rest" or key.replace(" ", "-") in HEAL_HALF:
            atk_hp = "player_hp" if attacker_is_player else "opponent_hp"
            mx = max_hp(attacker)
            if key == "rest":
                b[atk_hp] = mx
                self._set_major(attacker_is_player, "sleep")
                self._note_last(attacker_is_player, key)
                return f"**{aname}** used **{move}** and fell asleep!\n", False
            frac = 2
            if key.replace(" ", "-") in ("synthesis", "moonlight", "morning-sun"):
                if b.get("weather") == "sun":
                    frac = 1.5
                elif b.get("weather") == "rain":
                    frac = 4
            gained = min(mx - b[atk_hp], max(1, int(mx / frac)))
            b[atk_hp] += max(0, gained)
            self._note_last(attacker_is_player, key)
            return f"**{aname}** used **{move}**! (+{max(0, gained)} HP)\n", False

        if key in WEATHER_BY_MOVE:
            kind = WEATHER_BY_MOVE[key]
            card = WEATHER_CARDS[kind]
            line = card["again"] if b.get("weather") == kind else card["cast"]
            b["weather"] = kind
            b["weather_turns"] = 5
            self._note_last(attacker_is_player, key)
            return f"**{aname}** used **{move}**!\n{line}\n", False

        if key == "haze":
            b["player_stages"] = blank_stages()
            b["opponent_stages"] = blank_stages()
            self._note_last(attacker_is_player, key)
            return f"**{aname}** used **Haze**! Stat changes were wiped!\n", False

        if key in PROTECT_MOVES:
            last_key = "player_last" if attacker_is_player else "opponent_last"
            flag = "player_protect" if attacker_is_player else "opponent_protect"
            failed = b.get(last_key) in PROTECT_MOVES
            b[last_key] = key
            if failed:
                return f"**{aname}** used **{move}**! But it failed!\n", False
            b[flag] = True
            return f"**{aname}** used **{move}**!\n**{aname}** protected itself!\n", False

        if key in PHAZING_MOVES:
            self._note_last(attacker_is_player, key)
            return f"**{aname}** used **{move}**!\n" + self._force_switch(not attacker_is_player), False

        if self._protected(attacker_is_player, key, category, power, stat_changes, ailment):
            self._note_last(attacker_is_player, key)
            return f"**{aname}** used **{move}**!\n**{dname}** protected itself!\n", False

        self._note_last(attacker_is_player, key)

        self_boost = (
            category == "status"
            and not ailment
            and stat_changes
            and all(delta >= 0 for _, delta in stat_changes)
        )
        if category == "status" and not ailment and not stat_changes:
            return f"**{aname}** used **{move}**! Nothing happened.\n", False

        weather = b.get("weather")
        if key == "thunder":
            if weather == "rain":
                acc = 100
            elif weather == "sun":
                acc = 50
        if key == "solar beam":
            if weather == "sun":
                power = int(power * 1.5)
            elif weather == "rain":
                power = max(1, power // 2)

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
            if weather == "rain":
                if mtype == "Water":
                    mult *= 1.5
                elif mtype == "Fire":
                    mult *= 0.5
            elif weather == "sun":
                if mtype == "Fire":
                    mult *= 1.5
                elif mtype == "Water":
                    mult *= 0.5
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

    async def _sand_hit(self, is_player: bool) -> str:
        b = self.battle
        mon = b["player_mon"] if is_player else b["opponent_mon"]
        hp_key = "player_hp" if is_player else "opponent_hp"
        if b[hp_key] <= 0:
            return ""
        types = set(TYPES.get(mon["name"], ["Normal"]))
        if types & {"Rock", "Ground", "Steel"}:
            return ""
        dmg = max(1, max_hp(mon) // 16)
        b[hp_key] = max(0, b[hp_key] - dmg)
        return f"**{mon['name']}** is buffeted by the sandstorm! ({dmg})\n"

    async def _tick_weather(self):
        b = self.battle
        kind = b.get("weather")
        if not kind:
            return "", False
        log = ""
        if kind == "sand":
            for is_player in (True, False):
                hit = await self._sand_hit(is_player)
                if not hit:
                    continue
                log += hit
                hp = b["player_hp"] if is_player else b["opponent_hp"]
                if hp <= 0:
                    extra, ended = await self._resolve_faint(is_player)
                    log += extra
                    if ended:
                        return log, True
        b["weather_turns"] = int(b.get("weather_turns") or 0) - 1
        if b["weather_turns"] <= 0:
            log += WEATHER_CARDS[kind]["stop"] + "\n"
            b["weather"] = None
            b["weather_turns"] = 0
        return log, False

    async def _finish_round(self):
        b = self.battle
        b["round_phase"] = int(b.get("round_phase") or 0) + 1
        if b["round_phase"] < 2:
            return "", False
        b["round_phase"] = 0
        if b["player_hp"] <= 0 or b["opponent_hp"] <= 0:
            return "", False
        return await self._tick_weather()

    def _note_last(self, is_player: bool, key: str):
        self.battle["player_last" if is_player else "opponent_last"] = key

    def _hits_foe(self, key, category, power, stat_changes, ailment) -> bool:
        if key in PHAZING_MOVES:
            return True
        if key in PROTECT_MOVES or key in WEATHER_BY_MOVE or key == "haze":
            return False
        if key == "rest" or key.replace(" ", "-") in HEAL_HALF:
            return False
        if category == "status" and not ailment:
            if not stat_changes:
                return False
            if all(delta >= 0 for _, delta in stat_changes):
                return False
        return power > 0 or bool(ailment) or bool(stat_changes)

    def _protected(self, attacker_is_player, key, category, power, stat_changes, ailment) -> bool:
        flag = "opponent_protect" if attacker_is_player else "player_protect"
        if not self.battle.get(flag):
            return False
        return self._hits_foe(key, category, power, stat_changes, ailment)

    def _force_switch(self, target_is_player: bool) -> str:
        b = self.battle
        flag = "player_protect" if target_is_player else "opponent_protect"
        mon = b["player_mon"] if target_is_player else b["opponent_mon"]
        if b.get(flag):
            return f"**{mon['name']}** protected itself!\n"
        user_id = b["player_id"] if target_is_player else b.get("opponent_id")
        if not user_id:
            return "But it failed!\n"
        user = storage.data.get("users", {}).get(str(user_id), {})
        nxt = get_next_healthy_team_mon(user, exclude_id=mon.get("id"))
        if not nxt:
            return "But it failed!\n"
        old = self._bring_in(target_is_player, nxt)
        return f"**{old}** was blown away!\nGo, **{nxt['name']}**!\n"

    def _turn_order(self, player_move: str, foe_move: str):
        b = self.battle
        p_key = (
            move_priority(player_move),
            speed_stat(b["player_mon"], b["player_stages"], b.get("player_status")),
        )
        o_key = (
            move_priority(foe_move),
            speed_stat(b["opponent_mon"], b["opponent_stages"], b.get("opponent_status")),
        )
        if p_key >= o_key:
            return [(True, player_move), (False, foe_move)]
        return [(False, foe_move), (True, player_move)]

    async def _resolve_pair(self, player_move: str, foe_move: str):
        b = self.battle
        b["player_protect"] = False
        b["opponent_protect"] = False
        start = {True: id(b["player_mon"]), False: id(b["opponent_mon"])}
        log = ""
        for is_player, move in self._turn_order(player_move, foe_move):
            mon = b["player_mon"] if is_player else b["opponent_mon"]
            if id(mon) != start[is_player]:
                continue
            hp = b["player_hp"] if is_player else b["opponent_hp"]
            if hp <= 0:
                continue
            piece, ended = await self._run_side(is_player, move)
            log += piece
            if ended:
                return log, True
        if b["player_hp"] <= 0 or b["opponent_hp"] <= 0:
            return log, False
        wlog, ended = await self._tick_weather()
        return log + wlog, ended

    def _faster_player(self) -> bool:
        b = self.battle
        p = speed_stat(b["player_mon"], b["player_stages"], b.get("player_status"))
        o = speed_stat(b["opponent_mon"], b["opponent_stages"], b.get("opponent_status"))
        return p >= o

    async def _show(self, interaction, log: str):
        self._persist()
        self.make_buttons()
        text = ((log or "") + self._turn_line())[:2000]
        await interaction.response.edit_message(content=text, embeds=self.make_embeds(), view=self)

    async def do_turn(self, interaction: discord.Interaction, move: str, side: str):
        b = self.battle
        is_player = side == "p"

        if (is_player and b["player_hp"] <= 0) or (not is_player and b["opponent_hp"] <= 0):
            await interaction.response.send_message("That Pokémon is fainted!", ephemeral=True)
            return

        if not b.get("opponent_id"):
            foe_moves = get_moves(b["opponent_mon"]) or ["Tackle"]
            log, ended = await self._resolve_pair(move, random.choice(foe_moves))
            if ended:
                self._persist()
                await interaction.response.edit_message(**self._end_kwargs(log))
                self.stop()
                return
            self.current_turn = b["player_id"]
            await self._show(interaction, log)
            return

        b["player_move" if is_player else "opponent_move"] = move
        other = b.get("opponent_move") if is_player else b.get("player_move")
        if not other:
            self.current_turn = b["opponent_id"] if is_player else b["player_id"]
            who = b.get("player_name") if is_player else b.get("opponent_name")
            await self._show(interaction, f"**{who}** locked in a move.\n")
            return

        player_move = b.get("player_move") or "Tackle"
        foe_move = b.get("opponent_move") or "Tackle"
        b["player_move"] = None
        b["opponent_move"] = None
        log, ended = await self._resolve_pair(player_move, foe_move)
        if ended:
            self._persist()
            await interaction.response.edit_message(**self._end_kwargs(log))
            self.stop()
            return
        self.current_turn = b["player_id"] if self._faster_player() else b["opponent_id"]
        await self._show(interaction, log)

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
            self.battle["player_protect"] = False
            self.battle["player_last"] = ""
        else:
            self.battle["opponent_mon"] = nxt
            self.battle["opponent_hp"] = hp
            self.battle["opponent_stages"] = blank_stages()
            self.battle["opponent_status"] = None
            self.battle["opponent_confusion"] = 0
            self.battle["opponent_seeded"] = False
            self.battle["opponent_protect"] = False
            self.battle["opponent_last"] = ""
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
                reward = await self.give_rewards(
                    b["opponent_id"], b["opponent_mon"], fainted_mon, foe_id=b["player_id"]
                )
                text = f"**{fainted_name}** fainted! **{b['opponent_name']}** wins!"
                if reward:
                    text += f"\n{reward}"
                self._mark_result(False)
                return text, True
            self._mark_result(False)
            return f"**{fainted_name}** fainted! You lose.", True

        fainted_mon = b["opponent_mon"]
        fainted_name = fainted_mon["name"]
        if b.get("opponent_id"):
            nxt = await self._switch(b["opponent_id"], fainted_mon, "opponent")
            if nxt:
                return f"**{fainted_name}** fainted! Switched to **{nxt['name']}**!\n", False
        reward = await self.give_rewards(
            b["player_id"], b["player_mon"], fainted_mon, foe_id=b.get("opponent_id")
        )
        if b.get("opponent_id"):
            text = f"**{fainted_name}** fainted! **{b.get('player_name') or 'Challenger'}** wins!"
        else:
            text = f"**{fainted_name}** fainted! You win!"
        if reward:
            text += f"\n{reward}"
        self._mark_result(True)
        return text, True

    def _mark_result(self, winner_is_player: bool):
        b = self.battle
        mon = b["player_mon"] if winner_is_player else b["opponent_mon"]
        shiny = bool(mon.get("shiny"))
        if not b.get("opponent_id"):
            title = "You win!" if winner_is_player else "You lose"
        else:
            who = (b.get("player_name") or "Challenger") if winner_is_player else (b.get("opponent_name") or "Foe")
            title = f"{who} wins!"
        if shiny:
            title = f"✨ {title}"
        color = 0xFFD700 if shiny else (card_color(mon) if winner_is_player else 0x6D597A)
        embed = discord.Embed(title=title, color=color)
        url = art_url(mon)
        if url:
            embed.set_image(url=url)
        embed.set_footer(text=f"{mon['name']}  ·  Lv.{mon.get('level', 1)}")
        self.closing = embed

    def _end_kwargs(self, log: str) -> dict:
        embed = getattr(self, "closing", None)
        if embed is None:
            return {"content": log, "view": None, "embeds": []}
        embed.description = (log or "")[:4096]
        return {"content": "", "view": None, "embeds": [embed]}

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

    async def give_rewards(self, winner_id, winner_mon, loser_mon, foe_id=None) -> str:
        user = storage.data.get("users", {}).get(str(winner_id))
        if not user or not winner_mon or not winner_mon.get("id"):
            return ""
        real_mon = find_real_mon(user, winner_mon)
        xp_gain = 25 + (loser_mon.get("level", 1) * 6)
        leveled, evolved = add_xp(user, real_mon, xp_gain)
        lines = [f"+{xp_gain} XP"]
        coins = self._award_battle_coins(user, foe_id)
        if coins:
            lines.append(coins)
        gained = grant_evs(real_mon, loser_mon.get("stats") or {})
        if gained:
            pretty = {"hp": "HP", "atk": "Atk", "def": "Def", "spa": "SpA", "spd": "SpD", "spe": "Spe"}
            lines.append(", ".join(f"+{amt} {pretty[key]}" for key, amt in gained) + " EVs")
        if leveled:
            lines.append(f"**{real_mon['name']}** grew to level **{real_mon.get('level')}**!")
            learned = sync_moves(real_mon)
            if learned:
                if len(learned) == 1:
                    lines.append(f"It learned **{learned[0]}**!")
                else:
                    shown = ", ".join(f"**{m}**" for m in learned[:6])
                    more = len(learned) - 6
                    if more > 0:
                        shown += f", and {more} more"
                    lines.append(f"It learned {shown}!")
                equipped = {m.lower() for m in get_moves(real_mon)}
                if any(m.lower() not in equipped for m in learned):
                    lines.append("Use `!moves` to equip one.")
        if evolved:
            lines.append(f"It evolved into **{evolved}**!")
        storage.save()
        return "\n".join(lines)

    def _award_battle_coins(self, user, foe_id) -> str:
        """Bot win: 3 coins, once every 10 minutes. User win: 5, once per opponent per hour."""
        now = datetime.now(timezone.utc)
        if not foe_id:
            wait = storage.cooldown_remaining(user.get("last_bot_coin"), 10 / 60)
            if wait is not None:
                return f"No coins. Bot payout again in {storage.format_wait(wait)}."
            user["coins"] = user.get("coins", 0) + 3
            user["last_bot_coin"] = now.isoformat()
            return "+3 coins"
        paid = user.setdefault("battle_coins", {})
        key = str(foe_id)
        wait = storage.cooldown_remaining(paid.get(key), 1)
        if wait is not None:
            return f"No coins from this trainer for {storage.format_wait(wait)}."
        user["coins"] = user.get("coins", 0) + 5
        paid[key] = now.isoformat()
        return "+5 coins"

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

    def weather_card(self):
        kind = self.battle.get("weather")
        if not kind or kind not in WEATHER_CARDS:
            return None
        card = WEATHER_CARDS[kind]
        turns = int(self.battle.get("weather_turns") or 0)
        word = "turn" if turns == 1 else "turns"
        embed = discord.Embed(title=card["title"], description=card["line"], color=card["color"])
        embed.set_footer(text=f"{turns} {word} left")
        return embed

    def make_embeds(self):
        b = self.battle
        you = mon_card(b["player_mon"], b["player_hp"], who=b.get("player_name") or "You")
        them = mon_card(b["opponent_mon"], b["opponent_hp"], who=b.get("opponent_name") or "Foe")
        you.description += self._status_tag(True)
        them.description += self._status_tag(False)
        cards = [you, them]
        sky = self.weather_card()
        if sky:
            cards.insert(0, sky)
        return cards


class Battle(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pending = {}

    def _finals(self, mon):
        if ensure_spread(mon):
            storage.save()
        return {key: calc_battle_stat(mon, key) for key in ("hp", "atk", "def", "spa", "spd", "spe")}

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
            "ivs": roll_ivs(),
            "evs": blank_evs(),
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
            "player_status": None,
            "opponent_status": None,
            "player_confusion": 0,
            "opponent_confusion": 0,
            "player_seeded": False,
            "opponent_seeded": False,
            "weather": None,
            "weather_turns": 0,
            "round_phase": 0,
            "player_protect": False,
            "opponent_protect": False,
            "player_last": "",
            "opponent_last": "",
            "player_move": None,
            "opponent_move": None,
        }
        view = BattleView(battle)
        player_first = speed_stat(player_mon) >= speed_stat(opp_mon)
        if opponent_id and not player_first:
            view.current_turn = opponent_id
        else:
            view.current_turn = player_id
        view.make_buttons()
        embeds = view.make_embeds()
        if view.current_turn == player_id:
            turn_msg = f"**{player_name}'s turn** — hit a move"
        else:
            turn_msg = f"**{opp_name}'s turn** — hit a move"
        label = "Team battle" if opponent_id else "Bot grind"
        msg = await channel.send(
            f"**{label}**\n{turn_msg}",
            embeds=embeds,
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
            await ctx.send("Use `!battle bot` to grind.")
            return

        other = storage.ensure_user(opponent.id)
        if not user.get("team"):
            await ctx.send("Set your team first. `!team add <pokemon>`")
            return
        if not other.get("team"):
            await ctx.send(f"**{opponent.display_name}** has no team.")
            return
        you = get_next_healthy_team_mon(user)
        them = get_next_healthy_team_mon(other)
        if not you:
            await ctx.send("Your whole team is fainted. `!potion <pokemon>`")
            return
        if not them:
            await ctx.send(f"**{opponent.display_name}**'s whole team is fainted.")
            return

        await self.start_battle(
            ctx.channel,
            ctx.author.id,
            you,
            them,
            opponent.display_name,
            player_name=ctx.author.display_name,
            opponent_id=opponent.id,
        )

    @commands.command()
    async def pick(self, ctx, *, args: str = None):
        await ctx.send("Moves are the buttons on the battle. Your team order is who comes in next.")

    @commands.command()
    async def team(self, ctx, action: str = None, *, name: str = None):
        user = storage.ensure_user(ctx.author.id)
        team = user.setdefault("team", [])

        if not action:
            if not team:
                await ctx.send("No team set. Use `!team add <pokemon>`")
                return
            mons = {m.get("id"): m for m in user.get("pokemon", []) if m.get("id")}
            cards = []
            for mid in team:
                mon = mons.get(mid)
                if not mon:
                    continue
                mx = max_hp(mon)
                cur = mx if mon.get("current_hp") is None else mon.get("current_hp")
                cards.append(mon_card(mon, cur))
            if not cards:
                await ctx.send("No team set. Use `!team add <pokemon>`")
                return
            await ctx.send(embeds=cards[:6])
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
    async def moves(self, ctx, *, name: str = None):
        if not name:
            await ctx.send("Usage: `!moves <pokemon>`")
            return
        user = storage.ensure_user(ctx.author.id)
        mon = find_owned(user, name)
        if not mon:
            await ctx.send(f"You don't have a {name}.")
            return
        fresh = sync_moves(mon)
        if fresh:
            storage.save()
        view = MoveSetView(ctx.author.id, mon)
        view.fresh = fresh
        msg = await ctx.send(embed=view.render(), view=view if view.pool or view.incoming else None)
        view.message = msg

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
        lines = []
        for label, key in rows:
            lines.append(
                f"**{label:<3}** `{finals[key]:>3}`"
                f"   base `{int(base.get(key, 0))}`"
                f" · IV `{int(ivs.get(key, 0))}`"
                f" · EV `{int(evs.get(key, 0))}`"
            )
        hp = "Fainted" if cur <= 0 else f"{cur}/{mx}"
        types = " / ".join(TYPES.get(mon["name"], ["???"]))
        embed = mon_card(mon, cur)
        embed.description = (
            f"Lv.{mon.get('level', 1)} · {types}\n"
            f"{hp_bar(max(0, int(cur)), mx)}  **{hp}**\n\n"
            + "\n".join(lines)
        )
        await ctx.send(embed=embed)

    @commands.command()
    async def seen(self, ctx, *, name: str = None):
        stats = storage.data.get("spawn_stats") or {}
        if not name:
            if not stats:
                await ctx.send("Nothing has spawned yet.")
                return
            top = sorted(stats.items(), key=lambda kv: (-kv[1], kv[0].lower()))[:10]
            lines = [f"**{mon}** — {count}" for mon, count in top]
            total = sum(stats.values())
            embed = discord.Embed(title="Most seen", description="\n".join(lines), color=0xFF69B4)
            embed.set_footer(text=f"{total} spawns tracked")
            await ctx.send(embed=embed)
            return
        canon = next((mon for mon in POKEMON if mon.lower() == name.lower()), None)
        if not canon:
            await ctx.send("That's not a Pokémon.")
            return
        count = 0
        for key, amount in stats.items():
            if str(key).lower() == canon.lower():
                count = amount
                break
        word = "time" if count == 1 else "times"
        await ctx.send(f"**{canon}** has spawned **{count}** {word}.")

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
