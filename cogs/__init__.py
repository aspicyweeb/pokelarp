"""Shared Pokémon data and the one save file.

This used to be split across bot.py and every cog. That is what wiped
catches, dailies, gifts, and trades. Keep this file. bot.py and the other
cogs import it.
"""
import random
import time
import json
import os
import uuid
import math
from pathlib import Path
from datetime import datetime, timedelta, timezone

POKEMON = [
    # Gen 1
    'Bulbasaur', 'Ivysaur', 'Venusaur', 'Charmander', 'Charmeleon', 'Charizard',
    'Squirtle', 'Wartortle', 'Blastoise', 'Caterpie', 'Metapod', 'Butterfree',
    'Weedle', 'Kakuna', 'Beedrill', 'Pidgey', 'Pidgeotto', 'Pidgeot',
    'Rattata', 'Raticate', 'Spearow', 'Fearow', 'Ekans', 'Arbok',
    'Pikachu', 'Raichu', 'Sandshrew', 'Sandslash', 'Nidoran♀', 'Nidorina',
    'Nidoqueen', 'Nidoran♂', 'Nidorino', 'Nidoking', 'Clefairy', 'Clefable',
    'Vulpix', 'Ninetales', 'Jigglypuff', 'Wigglytuff', 'Zubat', 'Golbat',
    'Oddish', 'Gloom', 'Vileplume', 'Paras', 'Parasect', 'Venonat',
    'Venomoth', 'Diglett', 'Dugtrio', 'Meowth', 'Persian', 'Psyduck',
    'Golduck', 'Mankey', 'Primeape', 'Growlithe', 'Arcanine', 'Poliwag',
    'Poliwhirl', 'Poliwrath', 'Abra', 'Kadabra', 'Alakazam', 'Machop',
    'Machoke', 'Machamp', 'Bellsprout', 'Weepinbell', 'Victreebel', 'Tentacool',
    'Tentacruel', 'Geodude', 'Graveler', 'Golem', 'Ponyta', 'Rapidash',
    'Slowpoke', 'Slowbro', 'Magnemite', 'Magneton', "Farfetch'd", 'Doduo',
    'Dodrio', 'Seel', 'Dewgong', 'Grimer', 'Muk', 'Shellder', 'Cloyster',
    'Gastly', 'Haunter', 'Gengar', 'Onix', 'Drowzee', 'Hypno', 'Krabby',
    'Kingler', 'Voltorb', 'Electrode', 'Exeggcute', 'Exeggutor', 'Cubone',
    'Marowak', 'Hitmonlee', 'Hitmonchan', 'Lickitung', 'Koffing', 'Weezing',
    'Rhyhorn', 'Rhydon', 'Chansey', 'Tangela', 'Kangaskhan', 'Horsea',
    'Seadra', 'Goldeen', 'Seaking', 'Staryu', 'Starmie', 'Mr. Mime',
    'Scyther', 'Jynx', 'Electabuzz', 'Magmar', 'Pinsir', 'Tauros',
    'Magikarp', 'Gyarados', 'Lapras', 'Ditto', 'Eevee', 'Vaporeon',
    'Jolteon', 'Flareon', 'Porygon', 'Omanyte', 'Omastar', 'Kabuto',
    'Kabutops', 'Aerodactyl', 'Snorlax', 'Articuno', 'Zapdos', 'Moltres',
    'Dratini', 'Dragonair', 'Dragonite', 'Mewtwo', 'Mew',
    # Gen 2
    'Chikorita', 'Bayleef', 'Meganium', 'Cyndaquil', 'Quilava', 'Typhlosion',
    'Totodile', 'Croconaw', 'Feraligatr', 'Sentret', 'Furret', 'Hoothoot',
    'Noctowl', 'Ledyba', 'Ledian', 'Spinarak', 'Ariados', 'Crobat',
    'Chinchou', 'Lanturn', 'Pichu', 'Cleffa', 'Igglybuff', 'Togepi',
    'Togetic', 'Natu', 'Xatu', 'Mareep', 'Flaaffy', 'Ampharos',
    'Bellossom', 'Marill', 'Azumarill', 'Sudowoodo', 'Politoed', 'Hoppip',
    'Skiploom', 'Jumpluff', 'Aipom', 'Sunkern', 'Sunflora', 'Yanma',
    'Wooper', 'Quagsire', 'Espeon', 'Umbreon', 'Murkrow', 'Slowking',
    'Misdreavus', 'Unown', 'Wobbuffet', 'Girafarig', 'Pineco', 'Forretress',
    'Dunsparce', 'Gligar', 'Steelix', 'Snubbull', 'Granbull', 'Qwilfish',
    'Scizor', 'Shuckle', 'Heracross', 'Sneasel', 'Teddiursa', 'Ursaring',
    'Slugma', 'Magcargo', 'Swinub', 'Piloswine', 'Corsola', 'Remoraid',
    'Octillery', 'Delibird', 'Mantine', 'Skarmory', 'Houndour', 'Houndoom',
    'Kingdra', 'Phanpy', 'Donphan', 'Porygon2', 'Stantler', 'Smeargle',
    'Tyrogue', 'Hitmontop', 'Smoochum', 'Elekid', 'Magby', 'Miltank',
    'Blissey', 'Raikou', 'Entei', 'Suicune', 'Larvitar', 'Pupitar',
    'Tyranitar', 'Lugia', 'Ho-Oh', 'Celebi',
    # Gen 3
    'Treecko', 'Grovyle', 'Sceptile', 'Torchic', 'Combusken', 'Blaziken', 'Mudkip', 'Marshtomp',
    'Swampert', 'Poochyena', 'Mightyena', 'Zigzagoon', 'Linoone', 'Wurmple', 'Silcoon', 'Beautifly',
    'Cascoon', 'Dustox', 'Lotad', 'Lombre', 'Ludicolo', 'Seedot', 'Nuzleaf', 'Shiftry',
    'Taillow', 'Swellow', 'Wingull', 'Pelipper', 'Ralts', 'Kirlia', 'Gardevoir', 'Surskit',
    'Masquerain', 'Shroomish', 'Breloom', 'Slakoth', 'Vigoroth', 'Slaking', 'Nincada', 'Ninjask',
    'Shedinja', 'Whismur', 'Loudred', 'Exploud', 'Makuhita', 'Hariyama', 'Azurill', 'Nosepass',
    'Skitty', 'Delcatty', 'Sableye', 'Mawile', 'Aron', 'Lairon', 'Aggron', 'Meditite',
    'Medicham', 'Electrike', 'Manectric', 'Plusle', 'Minun', 'Volbeat', 'Illumise', 'Roselia',
    'Gulpin', 'Swalot', 'Carvanha', 'Sharpedo', 'Wailmer', 'Wailord', 'Numel', 'Camerupt',
    'Torkoal', 'Spoink', 'Grumpig', 'Spinda', 'Trapinch', 'Vibrava', 'Flygon', 'Cacnea',
    'Cacturne', 'Swablu', 'Altaria', 'Zangoose', 'Seviper', 'Lunatone', 'Solrock', 'Barboach',
    'Whiscash', 'Corphish', 'Crawdaunt', 'Baltoy', 'Claydol', 'Lileep', 'Cradily', 'Anorith',
    'Armaldo', 'Feebas', 'Milotic', 'Castform', 'Kecleon', 'Shuppet', 'Banette', 'Duskull',
    'Dusclops', 'Tropius', 'Chimecho', 'Absol', 'Wynaut', 'Snorunt', 'Glalie', 'Spheal',
    'Sealeo', 'Walrein', 'Clamperl', 'Huntail', 'Gorebyss', 'Relicanth', 'Luvdisc', 'Bagon',
    'Shelgon', 'Salamence', 'Beldum', 'Metang', 'Metagross', 'Regirock', 'Regice', 'Registeel',
    'Latias', 'Latios', 'Kyogre', 'Groudon', 'Rayquaza', 'Jirachi', 'Deoxys'
]

RARITY = {
    'Mew': 1, 'Mewtwo': 2, 'Articuno': 3, 'Zapdos': 3, 'Moltres': 3,
    'Snorlax': 10, 'Dratini': 15, 'Lapras': 15,
    'Abra': 45, 'Gastly': 45, 'Growlithe': 50, 'Machop': 45, 'Eevee': 50,
    'Pikachu': 55, 'Vulpix': 55,
    'Raikou': 3, 'Entei': 3, 'Suicune': 3, 'Lugia': 2, 'Ho-Oh': 2, 'Celebi': 1,
    'Larvitar': 12, 'Tyranitar': 8,
    'Kyogre': 2, 'Groudon': 2, 'Rayquaza': 2,
    'Latias': 3, 'Latios': 3, 'Regirock': 3, 'Regice': 3, 'Registeel': 3,
    'Jirachi': 1, 'Deoxys': 1, 'Bagon': 12, 'Beldum': 12, 'Feebas': 10,
    'default': 140
}

RARE_POKEMON = {'Snorlax', 'Dratini', 'Zapdos', 'Mew', 'Mewtwo', 'Articuno', 'Lapras', 'Moltres',
                'Raikou', 'Entei', 'Suicune', 'Lugia', 'Ho-Oh', 'Celebi', 'Larvitar', 'Tyranitar', 'Kyogre', 'Groudon', 'Rayquaza', 'Latias', 'Latios',
                'Regirock', 'Regice', 'Registeel', 'Jirachi', 'Deoxys', 'Bagon', 'Beldum', 'Feebas'}

BASE_STATS = {
    "Bulbasaur": (45, 49, 49, 65, 65, 45),
    "Ivysaur": (60, 62, 63, 80, 80, 60),
    "Venusaur": (80, 82, 83, 100, 100, 80),
    "Charmander": (39, 52, 43, 60, 50, 65),
    "Charmeleon": (58, 64, 58, 80, 65, 80),
    "Charizard": (78, 84, 78, 109, 85, 100),
    "Squirtle": (44, 48, 65, 50, 64, 43),
    "Wartortle": (59, 63, 80, 65, 80, 58),
    "Blastoise": (79, 83, 100, 85, 105, 78),
    "Caterpie": (45, 30, 35, 20, 20, 45),
    "Metapod": (50, 20, 55, 25, 25, 30),
    "Butterfree": (60, 45, 50, 90, 80, 70),
    "Weedle": (40, 35, 30, 20, 20, 50),
    "Kakuna": (45, 25, 50, 25, 25, 35),
    "Beedrill": (65, 90, 40, 45, 80, 75),
    "Pidgey": (40, 45, 40, 35, 35, 56),
    "Pidgeotto": (63, 60, 55, 50, 50, 71),
    "Pidgeot": (83, 80, 75, 70, 70, 101),
    "Rattata": (30, 56, 35, 25, 35, 72),
    "Raticate": (55, 81, 60, 50, 70, 97),
    "Spearow": (40, 60, 30, 31, 31, 70),
    "Fearow": (65, 90, 65, 61, 61, 100),
    "Ekans": (35, 60, 44, 40, 54, 55),
    "Arbok": (60, 95, 69, 65, 79, 80),
    "Pikachu": (35, 55, 40, 50, 50, 90),
    "Raichu": (60, 90, 55, 90, 80, 110),
    "Sandshrew": (50, 75, 85, 20, 30, 40),
    "Sandslash": (75, 100, 110, 45, 55, 65),
    "Nidoran♀": (55, 47, 52, 40, 40, 41),
    "Nidorina": (70, 62, 67, 55, 55, 56),
    "Nidoqueen": (90, 92, 87, 75, 85, 76),
    "Nidoran♂": (46, 57, 40, 40, 40, 50),
    "Nidorino": (61, 72, 57, 55, 55, 65),
    "Nidoking": (81, 102, 77, 85, 75, 85),
    "Clefairy": (70, 45, 48, 60, 65, 35),
    "Clefable": (95, 70, 73, 95, 90, 60),
    "Vulpix": (38, 41, 40, 50, 65, 65),
    "Ninetales": (73, 76, 75, 81, 100, 100),
    "Jigglypuff": (115, 45, 20, 45, 25, 20),
    "Wigglytuff": (140, 70, 45, 85, 50, 45),
    "Zubat": (40, 45, 35, 30, 40, 55),
    "Golbat": (75, 80, 70, 65, 75, 90),
    "Oddish": (45, 50, 55, 75, 65, 30),
    "Gloom": (60, 65, 70, 85, 75, 40),
    "Vileplume": (75, 80, 85, 110, 90, 50),
    "Paras": (35, 70, 55, 45, 55, 25),
    "Parasect": (60, 95, 80, 60, 80, 30),
    "Venonat": (60, 55, 50, 40, 55, 45),
    "Venomoth": (70, 65, 60, 90, 75, 90),
    "Diglett": (10, 55, 25, 35, 45, 95),
    "Dugtrio": (35, 100, 50, 50, 70, 120),
    "Meowth": (40, 45, 35, 40, 40, 90),
    "Persian": (65, 70, 60, 65, 65, 115),
    "Psyduck": (50, 52, 48, 65, 50, 55),
    "Golduck": (80, 82, 78, 95, 80, 85),
    "Mankey": (40, 80, 35, 35, 45, 70),
    "Primeape": (65, 105, 60, 60, 70, 95),
    "Growlithe": (55, 70, 45, 70, 50, 60),
    "Arcanine": (90, 110, 80, 100, 80, 95),
    "Poliwag": (40, 50, 40, 40, 40, 90),
    "Poliwhirl": (65, 65, 65, 50, 50, 90),
    "Poliwrath": (90, 95, 95, 70, 90, 70),
    "Abra": (25, 20, 15, 105, 55, 90),
    "Kadabra": (40, 35, 30, 120, 70, 105),
    "Alakazam": (55, 50, 45, 135, 95, 120),
    "Machop": (70, 80, 50, 35, 35, 35),
    "Machoke": (80, 100, 70, 50, 60, 45),
    "Machamp": (90, 130, 80, 65, 85, 55),
    "Bellsprout": (50, 75, 35, 70, 30, 40),
    "Weepinbell": (65, 90, 50, 85, 45, 55),
    "Victreebel": (80, 105, 65, 100, 70, 70),
    "Tentacool": (40, 40, 35, 50, 100, 70),
    "Tentacruel": (80, 70, 65, 80, 120, 100),
    "Geodude": (40, 80, 100, 30, 30, 20),
    "Graveler": (55, 95, 115, 45, 45, 35),
    "Golem": (80, 120, 130, 55, 65, 45),
    "Ponyta": (50, 85, 55, 65, 65, 90),
    "Rapidash": (65, 100, 70, 80, 80, 105),
    "Slowpoke": (90, 65, 65, 40, 40, 15),
    "Slowbro": (95, 75, 110, 100, 80, 30),
    "Magnemite": (25, 35, 70, 95, 55, 45),
    "Magneton": (50, 60, 95, 120, 70, 70),
    "Farfetch'd": (52, 90, 55, 58, 62, 60),
    "Doduo": (35, 85, 45, 35, 35, 75),
    "Dodrio": (60, 110, 70, 60, 60, 110),
    "Seel": (65, 45, 55, 45, 70, 45),
    "Dewgong": (90, 70, 80, 70, 95, 70),
    "Grimer": (80, 80, 50, 40, 50, 25),
    "Muk": (105, 105, 75, 65, 100, 50),
    "Shellder": (30, 65, 100, 45, 25, 40),
    "Cloyster": (50, 95, 180, 85, 45, 70),
    "Gastly": (30, 35, 30, 100, 35, 80),
    "Haunter": (45, 50, 45, 115, 55, 95),
    "Gengar": (60, 65, 60, 130, 75, 110),
    "Onix": (35, 45, 160, 30, 45, 70),
    "Drowzee": (60, 48, 45, 43, 90, 42),
    "Hypno": (85, 73, 70, 73, 115, 67),
    "Krabby": (30, 105, 90, 25, 25, 50),
    "Kingler": (55, 130, 115, 50, 50, 75),
    "Voltorb": (40, 30, 50, 55, 55, 100),
    "Electrode": (60, 50, 70, 80, 80, 150),
    "Exeggcute": (60, 40, 80, 60, 45, 40),
    "Exeggutor": (95, 95, 85, 125, 75, 55),
    "Cubone": (50, 50, 95, 40, 50, 35),
    "Marowak": (60, 80, 110, 50, 80, 45),
    "Hitmonlee": (50, 120, 53, 35, 110, 87),
    "Hitmonchan": (50, 105, 79, 35, 110, 76),
    "Lickitung": (90, 55, 75, 60, 75, 30),
    "Koffing": (40, 65, 95, 60, 45, 35),
    "Weezing": (65, 90, 120, 85, 70, 60),
    "Rhyhorn": (80, 85, 95, 30, 30, 25),
    "Rhydon": (105, 130, 120, 45, 45, 40),
    "Chansey": (250, 5, 5, 35, 105, 50),
    "Tangela": (65, 55, 115, 100, 40, 60),
    "Kangaskhan": (105, 95, 80, 40, 80, 90),
    "Horsea": (30, 40, 70, 70, 25, 60),
    "Seadra": (55, 65, 95, 95, 45, 85),
    "Goldeen": (45, 67, 60, 35, 50, 63),
    "Seaking": (80, 92, 65, 65, 80, 68),
    "Staryu": (30, 45, 55, 70, 55, 85),
    "Starmie": (60, 75, 85, 100, 85, 115),
    "Mr. Mime": (40, 45, 65, 100, 120, 90),
    "Scyther": (70, 110, 80, 55, 80, 105),
    "Jynx": (65, 50, 35, 115, 95, 95),
    "Electabuzz": (65, 83, 57, 95, 85, 105),
    "Magmar": (65, 95, 57, 100, 85, 93),
    "Pinsir": (65, 125, 100, 55, 70, 85),
    "Tauros": (75, 100, 95, 40, 70, 110),
    "Magikarp": (20, 10, 55, 15, 20, 80),
    "Gyarados": (95, 125, 79, 60, 100, 81),
    "Lapras": (130, 85, 80, 85, 95, 60),
    "Ditto": (48, 48, 48, 48, 48, 48),
    "Eevee": (55, 55, 50, 45, 65, 55),
    "Vaporeon": (130, 65, 60, 110, 95, 65),
    "Jolteon": (65, 65, 60, 110, 95, 130),
    "Flareon": (65, 130, 60, 95, 110, 65),
    "Porygon": (65, 60, 70, 85, 75, 40),
    "Omanyte": (35, 40, 100, 90, 55, 35),
    "Omastar": (70, 60, 125, 115, 70, 55),
    "Kabuto": (30, 80, 90, 55, 45, 55),
    "Kabutops": (60, 115, 105, 65, 70, 80),
    "Aerodactyl": (80, 105, 65, 60, 75, 130),
    "Snorlax": (160, 110, 65, 65, 110, 30),
    "Articuno": (90, 85, 100, 95, 125, 85),
    "Zapdos": (90, 90, 85, 125, 90, 100),
    "Moltres": (90, 100, 90, 125, 85, 90),
    "Dratini": (41, 64, 45, 50, 50, 50),
    "Dragonair": (61, 84, 65, 70, 70, 70),
    "Dragonite": (91, 134, 95, 100, 100, 80),
    "Mewtwo": (106, 110, 90, 154, 90, 130),
    "Mew": (100, 100, 100, 100, 100, 100),
    # Gen 2
    "Chikorita": (45, 49, 65, 49, 65, 45),
    "Bayleef": (60, 62, 80, 63, 80, 60),
    "Meganium": (80, 82, 100, 83, 100, 80),
    "Cyndaquil": (39, 52, 43, 60, 50, 65),
    "Quilava": (58, 64, 58, 80, 65, 80),
    "Typhlosion": (78, 84, 78, 109, 85, 100),
    "Totodile": (50, 65, 64, 44, 48, 43),
    "Croconaw": (65, 80, 80, 59, 63, 58),
    "Feraligatr": (85, 105, 100, 79, 83, 78),
    "Sentret": (35, 46, 34, 35, 45, 20),
    "Furret": (85, 76, 64, 45, 55, 90),
    "Hoothoot": (60, 30, 30, 36, 56, 50),
    "Noctowl": (100, 50, 50, 86, 96, 70),
    "Ledyba": (40, 20, 30, 40, 80, 55),
    "Ledian": (55, 35, 50, 55, 110, 85),
    "Spinarak": (40, 60, 40, 40, 40, 30),
    "Ariados": (70, 90, 70, 60, 60, 40),
    "Crobat": (85, 90, 80, 70, 80, 130),
    "Chinchou": (75, 38, 38, 56, 56, 67),
    "Lanturn": (125, 58, 58, 76, 76, 67),
    "Pichu": (20, 40, 15, 35, 35, 60),
    "Cleffa": (50, 25, 28, 45, 55, 15),
    "Igglybuff": (90, 30, 15, 40, 20, 15),
    "Togepi": (35, 20, 65, 40, 65, 20),
    "Togetic": (55, 40, 85, 80, 105, 40),
    "Natu": (40, 50, 45, 70, 45, 70),
    "Xatu": (65, 75, 70, 95, 70, 95),
    "Mareep": (55, 40, 40, 65, 45, 35),
    "Flaaffy": (70, 55, 55, 80, 60, 45),
    "Ampharos": (90, 75, 85, 115, 90, 55),
    "Bellossom": (75, 80, 95, 90, 100, 50),
    "Marill": (70, 20, 50, 20, 50, 40),
    "Azumarill": (100, 50, 80, 60, 80, 50),
    "Sudowoodo": (70, 100, 115, 30, 65, 30),
    "Politoed": (90, 75, 75, 90, 100, 70),
    "Hoppip": (35, 35, 40, 35, 55, 50),
    "Skiploom": (55, 45, 50, 45, 65, 80),
    "Jumpluff": (75, 55, 70, 55, 95, 110),
    "Aipom": (55, 70, 55, 40, 55, 85),
    "Sunkern": (30, 30, 30, 30, 30, 30),
    "Sunflora": (75, 75, 55, 105, 85, 30),
    "Yanma": (65, 65, 45, 75, 45, 95),
    "Wooper": (55, 45, 45, 25, 25, 15),
    "Quagsire": (95, 85, 85, 65, 65, 35),
    "Espeon": (65, 65, 60, 130, 95, 110),
    "Umbreon": (95, 65, 110, 60, 130, 65),
    "Murkrow": (60, 85, 42, 85, 42, 91),
    "Slowking": (95, 75, 80, 100, 110, 30),
    "Misdreavus": (60, 60, 60, 85, 85, 85),
    "Unown": (48, 72, 48, 72, 48, 48),
    "Wobbuffet": (190, 33, 58, 33, 58, 33),
    "Girafarig": (70, 80, 65, 90, 65, 85),
    "Pineco": (50, 65, 90, 35, 35, 15),
    "Forretress": (75, 90, 140, 60, 60, 40),
    "Dunsparce": (100, 70, 70, 65, 65, 45),
    "Gligar": (65, 75, 105, 35, 65, 85),
    "Steelix": (75, 85, 200, 55, 65, 30),
    "Snubbull": (60, 80, 50, 40, 40, 30),
    "Granbull": (90, 120, 75, 60, 60, 45),
    "Qwilfish": (65, 95, 85, 55, 55, 85),
    "Scizor": (70, 130, 100, 55, 80, 65),
    "Shuckle": (20, 10, 230, 10, 230, 5),
    "Heracross": (80, 125, 75, 40, 95, 85),
    "Sneasel": (55, 95, 55, 35, 75, 115),
    "Teddiursa": (60, 80, 50, 50, 50, 40),
    "Ursaring": (90, 130, 75, 75, 75, 55),
    "Slugma": (40, 40, 40, 70, 40, 20),
    "Magcargo": (60, 50, 120, 90, 80, 30),
    "Swinub": (50, 50, 40, 30, 30, 50),
    "Piloswine": (100, 100, 80, 60, 60, 50),
    "Corsola": (65, 55, 95, 65, 95, 35),
    "Remoraid": (35, 65, 35, 65, 35, 65),
    "Octillery": (75, 105, 75, 105, 75, 45),
    "Delibird": (45, 55, 45, 65, 45, 75),
    "Mantine": (85, 40, 70, 80, 140, 70),
    "Skarmory": (65, 80, 140, 40, 70, 70),
    "Houndour": (45, 60, 30, 80, 50, 65),
    "Houndoom": (75, 90, 50, 110, 80, 95),
    "Kingdra": (75, 95, 95, 95, 95, 85),
    "Phanpy": (90, 60, 60, 40, 40, 40),
    "Donphan": (90, 120, 120, 60, 60, 50),
    "Porygon2": (85, 80, 90, 105, 95, 60),
    "Stantler": (73, 95, 62, 85, 65, 85),
    "Smeargle": (55, 20, 35, 20, 45, 75),
    "Tyrogue": (35, 35, 35, 35, 35, 35),
    "Hitmontop": (50, 95, 95, 35, 110, 70),
    "Smoochum": (45, 30, 15, 85, 65, 65),
    "Elekid": (45, 63, 37, 65, 55, 95),
    "Magby": (45, 75, 37, 70, 55, 83),
    "Miltank": (95, 80, 105, 40, 70, 100),
    "Blissey": (255, 10, 10, 75, 135, 55),
    "Raikou": (90, 85, 75, 115, 100, 115),
    "Entei": (115, 115, 85, 90, 75, 100),
    "Suicune": (100, 75, 115, 90, 115, 85),
    "Larvitar": (50, 64, 50, 45, 50, 41),
    "Pupitar": (70, 84, 70, 65, 70, 51),
    "Tyranitar": (100, 134, 110, 95, 100, 61),
    "Lugia": (106, 90, 130, 90, 154, 110),
    "Ho-Oh": (106, 130, 90, 110, 154, 90),
    "Celebi": (100, 100, 100, 100, 100, 100),
    # Gen 3
    "Treecko": (40, 45, 35, 65, 55, 70),
    "Grovyle": (50, 65, 45, 85, 65, 95),
    "Sceptile": (70, 85, 65, 105, 85, 120),
    "Torchic": (45, 60, 40, 70, 50, 45),
    "Combusken": (60, 85, 60, 85, 60, 55),
    "Blaziken": (80, 120, 70, 110, 70, 80),
    "Mudkip": (50, 70, 50, 50, 50, 40),
    "Marshtomp": (70, 85, 70, 60, 70, 50),
    "Swampert": (100, 110, 90, 85, 90, 60),
    "Poochyena": (35, 55, 35, 30, 30, 35),
    "Mightyena": (70, 90, 70, 60, 60, 70),
    "Zigzagoon": (38, 30, 41, 30, 41, 60),
    "Linoone": (78, 70, 61, 50, 61, 100),
    "Wurmple": (45, 45, 35, 20, 30, 20),
    "Silcoon": (50, 35, 55, 25, 25, 15),
    "Beautifly": (60, 70, 50, 100, 50, 65),
    "Cascoon": (50, 35, 55, 25, 25, 15),
    "Dustox": (60, 50, 70, 50, 90, 65),
    "Lotad": (40, 30, 30, 40, 50, 30),
    "Lombre": (60, 50, 50, 60, 70, 50),
    "Ludicolo": (80, 70, 70, 90, 100, 70),
    "Seedot": (40, 40, 50, 30, 30, 30),
    "Nuzleaf": (70, 70, 40, 60, 40, 60),
    "Shiftry": (90, 100, 60, 90, 60, 80),
    "Taillow": (40, 55, 30, 30, 30, 85),
    "Swellow": (60, 85, 60, 75, 50, 125),
    "Wingull": (40, 30, 30, 55, 30, 85),
    "Pelipper": (60, 50, 100, 95, 70, 65),
    "Ralts": (28, 25, 25, 45, 35, 40),
    "Kirlia": (38, 35, 35, 65, 55, 50),
    "Gardevoir": (68, 65, 65, 125, 115, 80),
    "Surskit": (40, 30, 32, 50, 52, 65),
    "Masquerain": (70, 60, 62, 100, 82, 80),
    "Shroomish": (60, 40, 60, 40, 60, 35),
    "Breloom": (60, 130, 80, 60, 60, 70),
    "Slakoth": (60, 60, 60, 35, 35, 30),
    "Vigoroth": (80, 80, 80, 55, 55, 90),
    "Slaking": (150, 160, 100, 95, 65, 100),
    "Nincada": (31, 45, 90, 30, 30, 40),
    "Ninjask": (61, 90, 45, 50, 50, 160),
    "Shedinja": (1, 90, 45, 30, 30, 40),
    "Whismur": (64, 51, 23, 51, 23, 28),
    "Loudred": (84, 71, 43, 71, 43, 48),
    "Exploud": (104, 91, 63, 91, 73, 68),
    "Makuhita": (72, 60, 30, 20, 30, 25),
    "Hariyama": (144, 120, 60, 40, 60, 50),
    "Azurill": (50, 20, 40, 20, 40, 20),
    "Nosepass": (30, 45, 135, 45, 90, 30),
    "Skitty": (50, 45, 45, 35, 35, 50),
    "Delcatty": (70, 65, 65, 55, 55, 90),
    "Sableye": (50, 75, 75, 65, 65, 50),
    "Mawile": (50, 85, 85, 55, 55, 50),
    "Aron": (50, 70, 100, 40, 40, 30),
    "Lairon": (60, 90, 140, 50, 50, 40),
    "Aggron": (70, 110, 180, 60, 60, 50),
    "Meditite": (30, 40, 55, 40, 55, 60),
    "Medicham": (60, 60, 75, 60, 75, 80),
    "Electrike": (40, 45, 40, 65, 40, 65),
    "Manectric": (70, 75, 60, 105, 60, 105),
    "Plusle": (60, 50, 40, 85, 75, 95),
    "Minun": (60, 40, 50, 75, 85, 95),
    "Volbeat": (65, 73, 75, 47, 85, 85),
    "Illumise": (65, 47, 75, 73, 85, 85),
    "Roselia": (50, 60, 45, 100, 80, 65),
    "Gulpin": (70, 43, 53, 43, 53, 40),
    "Swalot": (100, 73, 83, 73, 83, 55),
    "Carvanha": (45, 90, 20, 65, 20, 65),
    "Sharpedo": (70, 120, 40, 95, 40, 95),
    "Wailmer": (130, 70, 35, 70, 35, 60),
    "Wailord": (170, 90, 45, 90, 45, 60),
    "Numel": (60, 60, 40, 65, 45, 35),
    "Camerupt": (70, 100, 70, 105, 75, 40),
    "Torkoal": (70, 85, 140, 85, 70, 20),
    "Spoink": (60, 25, 35, 70, 80, 60),
    "Grumpig": (80, 45, 65, 90, 110, 80),
    "Spinda": (60, 60, 60, 60, 60, 60),
    "Trapinch": (45, 100, 45, 45, 45, 10),
    "Vibrava": (50, 70, 50, 50, 50, 70),
    "Flygon": (80, 100, 80, 80, 80, 100),
    "Cacnea": (50, 85, 40, 85, 40, 35),
    "Cacturne": (70, 115, 60, 115, 60, 55),
    "Swablu": (45, 40, 60, 40, 75, 50),
    "Altaria": (75, 70, 90, 70, 105, 80),
    "Zangoose": (73, 115, 60, 60, 60, 90),
    "Seviper": (73, 100, 60, 100, 60, 65),
    "Lunatone": (90, 55, 65, 95, 85, 70),
    "Solrock": (90, 95, 85, 55, 65, 70),
    "Barboach": (50, 48, 43, 46, 41, 60),
    "Whiscash": (110, 78, 73, 76, 71, 60),
    "Corphish": (43, 80, 65, 50, 35, 35),
    "Crawdaunt": (63, 120, 85, 90, 55, 55),
    "Baltoy": (40, 40, 55, 40, 70, 55),
    "Claydol": (60, 70, 105, 70, 120, 75),
    "Lileep": (66, 41, 77, 61, 87, 23),
    "Cradily": (86, 81, 97, 81, 107, 43),
    "Anorith": (45, 95, 50, 40, 50, 75),
    "Armaldo": (75, 125, 100, 70, 80, 45),
    "Feebas": (20, 15, 20, 10, 55, 80),
    "Milotic": (95, 60, 79, 100, 125, 81),
    "Castform": (70, 70, 70, 70, 70, 70),
    "Kecleon": (60, 90, 70, 60, 120, 40),
    "Shuppet": (44, 75, 35, 63, 33, 45),
    "Banette": (64, 115, 65, 83, 63, 65),
    "Duskull": (20, 40, 90, 30, 90, 25),
    "Dusclops": (40, 70, 130, 60, 130, 25),
    "Tropius": (99, 68, 83, 72, 87, 51),
    "Chimecho": (75, 50, 80, 95, 90, 65),
    "Absol": (65, 130, 60, 75, 60, 75),
    "Wynaut": (95, 23, 48, 23, 48, 23),
    "Snorunt": (50, 50, 50, 50, 50, 50),
    "Glalie": (80, 80, 80, 80, 80, 80),
    "Spheal": (70, 40, 50, 55, 50, 25),
    "Sealeo": (90, 60, 70, 75, 70, 45),
    "Walrein": (110, 80, 90, 95, 90, 65),
    "Clamperl": (35, 64, 85, 74, 55, 32),
    "Huntail": (55, 104, 105, 94, 75, 52),
    "Gorebyss": (55, 84, 105, 114, 75, 52),
    "Relicanth": (100, 90, 130, 45, 65, 55),
    "Luvdisc": (43, 30, 55, 40, 65, 97),
    "Bagon": (45, 75, 60, 40, 30, 50),
    "Shelgon": (65, 95, 100, 60, 50, 50),
    "Salamence": (95, 135, 80, 110, 80, 100),
    "Beldum": (40, 55, 80, 35, 60, 30),
    "Metang": (60, 75, 100, 55, 80, 50),
    "Metagross": (80, 135, 130, 95, 90, 70),
    "Regirock": (80, 100, 200, 50, 100, 50),
    "Regice": (80, 50, 100, 100, 200, 50),
    "Registeel": (80, 75, 150, 75, 150, 50),
    "Latias": (80, 80, 90, 110, 130, 110),
    "Latios": (80, 90, 80, 130, 110, 110),
    "Kyogre": (100, 100, 90, 150, 140, 90),
    "Groudon": (100, 150, 140, 100, 90, 90),
    "Rayquaza": (105, 150, 90, 150, 90, 95),
    "Jirachi": (100, 100, 100, 100, 100, 100),
    "Deoxys": (50, 150, 50, 150, 50, 150),
}

EVO_MAP = {
    # Level evolutions only. Stage 2 is included. Stone lines are not in here.
    'Bulbasaur': 'Ivysaur', 'Ivysaur': 'Venusaur',
    'Charmander': 'Charmeleon', 'Charmeleon': 'Charizard',
    'Squirtle': 'Wartortle', 'Wartortle': 'Blastoise',
    'Caterpie': 'Metapod', 'Metapod': 'Butterfree',
    'Weedle': 'Kakuna', 'Kakuna': 'Beedrill',
    'Pidgey': 'Pidgeotto', 'Pidgeotto': 'Pidgeot',
    'Rattata': 'Raticate', 'Spearow': 'Fearow', 'Ekans': 'Arbok',
    'Sandshrew': 'Sandslash', 'Nidoran♀': 'Nidorina', 'Nidoran♂': 'Nidorino',
    'Zubat': 'Golbat', 'Oddish': 'Gloom', 'Paras': 'Parasect',
    'Venonat': 'Venomoth', 'Diglett': 'Dugtrio', 'Meowth': 'Persian',
    'Psyduck': 'Golduck', 'Mankey': 'Primeape', 'Poliwag': 'Poliwhirl',
    'Abra': 'Kadabra', 'Machop': 'Machoke', 'Bellsprout': 'Weepinbell',
    'Tentacool': 'Tentacruel', 'Geodude': 'Graveler', 'Ponyta': 'Rapidash',
    'Slowpoke': 'Slowbro', 'Magnemite': 'Magneton', 'Doduo': 'Dodrio',
    'Seel': 'Dewgong', 'Grimer': 'Muk', 'Gastly': 'Haunter',
    'Drowzee': 'Hypno', 'Krabby': 'Kingler', 'Voltorb': 'Electrode',
    'Cubone': 'Marowak', 'Koffing': 'Weezing', 'Rhyhorn': 'Rhydon',
    'Horsea': 'Seadra', 'Goldeen': 'Seaking', 'Magikarp': 'Gyarados',
    'Omanyte': 'Omastar', 'Kabuto': 'Kabutops',
    'Dratini': 'Dragonair', 'Dragonair': 'Dragonite',
    'Chikorita': 'Bayleef', 'Bayleef': 'Meganium',
    'Cyndaquil': 'Quilava', 'Quilava': 'Typhlosion',
    'Totodile': 'Croconaw', 'Croconaw': 'Feraligatr',
    'Sentret': 'Furret', 'Hoothoot': 'Noctowl', 'Ledyba': 'Ledian',
    'Spinarak': 'Ariados', 'Chinchou': 'Lanturn', 'Natu': 'Xatu',
    'Mareep': 'Flaaffy', 'Flaaffy': 'Ampharos', 'Marill': 'Azumarill',
    'Hoppip': 'Skiploom', 'Skiploom': 'Jumpluff', 'Wooper': 'Quagsire',
    'Pineco': 'Forretress', 'Snubbull': 'Granbull', 'Teddiursa': 'Ursaring',
    'Slugma': 'Magcargo', 'Swinub': 'Piloswine', 'Remoraid': 'Octillery',
    'Houndour': 'Houndoom', 'Phanpy': 'Donphan',
    'Larvitar': 'Pupitar', 'Pupitar': 'Tyranitar',
    'Treecko': 'Grovyle', 'Grovyle': 'Sceptile',
    'Torchic': 'Combusken', 'Combusken': 'Blaziken',
    'Mudkip': 'Marshtomp', 'Marshtomp': 'Swampert',
    'Poochyena': 'Mightyena', 'Zigzagoon': 'Linoone',
    'Silcoon': 'Beautifly', 'Cascoon': 'Dustox',
    'Lotad': 'Lombre', 'Seedot': 'Nuzleaf',
    'Taillow': 'Swellow', 'Wingull': 'Pelipper',
    'Ralts': 'Kirlia', 'Kirlia': 'Gardevoir',
    'Surskit': 'Masquerain', 'Shroomish': 'Breloom',
    'Slakoth': 'Vigoroth', 'Vigoroth': 'Slaking',
    'Nincada': 'Ninjask',
    'Whismur': 'Loudred', 'Loudred': 'Exploud',
    'Makuhita': 'Hariyama', 'Aron': 'Lairon', 'Lairon': 'Aggron',
    'Meditite': 'Medicham', 'Electrike': 'Manectric',
    'Gulpin': 'Swalot', 'Carvanha': 'Sharpedo', 'Wailmer': 'Wailord',
    'Numel': 'Camerupt', 'Spoink': 'Grumpig',
    'Trapinch': 'Vibrava', 'Vibrava': 'Flygon',
    'Cacnea': 'Cacturne', 'Swablu': 'Altaria',
    'Barboach': 'Whiscash', 'Corphish': 'Crawdaunt',
    'Baltoy': 'Claydol', 'Lileep': 'Cradily', 'Anorith': 'Armaldo',
    'Shuppet': 'Banette', 'Duskull': 'Dusclops',
    'Spheal': 'Sealeo', 'Sealeo': 'Walrein',
    'Bagon': 'Shelgon', 'Shelgon': 'Salamence',
    'Beldum': 'Metang', 'Metang': 'Metagross',
}

STONE_EVOLUTIONS = {
    # Real stones, trade evos, and friendship evos. No skipped stages.
    'Pikachu': 'Raichu', 'Clefairy': 'Clefable', 'Jigglypuff': 'Wigglytuff',
    'Vulpix': 'Ninetales', 'Growlithe': 'Arcanine',
    'Nidorina': 'Nidoqueen', 'Nidorino': 'Nidoking',
    'Gloom': 'Vileplume', 'Poliwhirl': 'Poliwrath', 'Weepinbell': 'Victreebel',
    'Shellder': 'Cloyster', 'Staryu': 'Starmie', 'Exeggcute': 'Exeggutor',
    'Kadabra': 'Alakazam', 'Machoke': 'Machamp', 'Graveler': 'Golem', 'Haunter': 'Gengar',
    'Pichu': 'Pikachu', 'Cleffa': 'Clefairy', 'Igglybuff': 'Jigglypuff', 'Togepi': 'Togetic',
    'Golbat': 'Crobat', 'Chansey': 'Blissey',
    'Onix': 'Steelix', 'Scyther': 'Scizor', 'Seadra': 'Kingdra', 'Porygon': 'Porygon2',
    'Lombre': 'Ludicolo', 'Nuzleaf': 'Shiftry', 'Skitty': 'Delcatty',
    'Azurill': 'Marill', 'Wynaut': 'Wobbuffet', 'Feebas': 'Milotic',
}

# Extra stone forms. Bare `!stone gloom` still uses STONE_EVOLUTIONS (Vileplume).
BRANCH_EVOLUTIONS = {
    "Gloom": {"bellossom": "Bellossom"},
    "Poliwhirl": {"politoed": "Politoed"},
    "Slowpoke": {"slowking": "Slowking"},
    "Clamperl": {"huntail": "Huntail", "gorebyss": "Gorebyss"},
}

EEVEE_FORMS = {
    'vaporeon': 'Vaporeon', 'jolteon': 'Jolteon', 'flareon': 'Flareon',
    'espeon': 'Espeon', 'umbreon': 'Umbreon',
}

SHINY_CHANCE = 0.002
CHARM_SHINY_CHANCE = 0.05
STARTERS = ['Bulbasaur', 'Charmander', 'Squirtle', 'Chikorita', 'Cyndaquil', 'Totodile',
            'Treecko', 'Torchic', 'Mudkip']

NAME_TO_DEX = {name: i + 1 for i, name in enumerate(POKEMON)}

DEFAULT_SPAWN_CHANNELS = {}

TYPES = {'Abra': ['Psychic'], 'Aerodactyl': ['Rock', 'Flying'], 'Alakazam': ['Psychic'],
 'Arbok': ['Poison'], 'Arcanine': ['Fire'], 'Articuno': ['Ice', 'Flying'],
 'Beedrill': ['Bug', 'Poison'], 'Bellsprout': ['Grass', 'Poison'], 'Blastoise': ['Water'],
 'Bulbasaur': ['Grass', 'Poison'], 'Butterfree': ['Bug', 'Flying'], 'Caterpie': ['Bug'],
 'Chansey': ['Normal'], 'Charizard': ['Fire', 'Flying'], 'Charmander': ['Fire'],
 'Charmeleon': ['Fire'], 'Clefable': ['Fairy'], 'Clefairy': ['Fairy'],
 'Cloyster': ['Water', 'Ice'], 'Cubone': ['Ground'], 'Dewgong': ['Water', 'Ice'],
 'Diglett': ['Ground'], 'Ditto': ['Normal'], 'Dodrio': ['Normal', 'Flying'],
 'Doduo': ['Normal', 'Flying'], 'Dragonair': ['Dragon'], 'Dragonite': ['Dragon', 'Flying'],
 'Dratini': ['Dragon'], 'Drowzee': ['Psychic'], 'Dugtrio': ['Ground'],
 'Eevee': ['Normal'], 'Ekans': ['Poison'], 'Electabuzz': ['Electric'],
 'Electrode': ['Electric'], 'Exeggcute': ['Grass', 'Psychic'], 'Exeggutor': ['Grass', 'Psychic'],
 "Farfetch'd": ['Normal', 'Flying'], 'Fearow': ['Normal', 'Flying'], 'Flareon': ['Fire'],
 'Gastly': ['Ghost', 'Poison'], 'Gengar': ['Ghost', 'Poison'], 'Geodude': ['Rock', 'Ground'],
 'Gloom': ['Grass', 'Poison'], 'Golbat': ['Poison', 'Flying'], 'Goldeen': ['Water'],
 'Golduck': ['Water'], 'Golem': ['Rock', 'Ground'], 'Graveler': ['Rock', 'Ground'],
 'Grimer': ['Poison'], 'Growlithe': ['Fire'], 'Gyarados': ['Water', 'Flying'],
 'Haunter': ['Ghost', 'Poison'], 'Hitmonchan': ['Fighting'], 'Hitmonlee': ['Fighting'],
 'Horsea': ['Water'], 'Hypno': ['Psychic'], 'Ivysaur': ['Grass', 'Poison'],
 'Jigglypuff': ['Normal', 'Fairy'], 'Jolteon': ['Electric'], 'Jynx': ['Ice', 'Psychic'],
 'Kabuto': ['Rock', 'Water'], 'Kabutops': ['Rock', 'Water'], 'Kadabra': ['Psychic'],
 'Kakuna': ['Bug', 'Poison'], 'Kangaskhan': ['Normal'], 'Kingler': ['Water'],
 'Koffing': ['Poison'], 'Krabby': ['Water'], 'Lapras': ['Water', 'Ice'],
 'Lickitung': ['Normal'], 'Machamp': ['Fighting'], 'Machoke': ['Fighting'],
 'Machop': ['Fighting'], 'Magikarp': ['Water'], 'Magmar': ['Fire'],
 'Magnemite': ['Electric', 'Steel'], 'Magneton': ['Electric', 'Steel'], 'Mankey': ['Fighting'],
 'Marowak': ['Ground'], 'Meowth': ['Normal'], 'Metapod': ['Bug'],
 'Mew': ['Psychic'], 'Mewtwo': ['Psychic'], 'Moltres': ['Fire', 'Flying'],
 'Mr. Mime': ['Psychic', 'Fairy'], 'Muk': ['Poison'], 'Nidoking': ['Poison', 'Ground'],
 'Nidoqueen': ['Poison', 'Ground'], 'Nidoran♀': ['Poison'], 'Nidoran♂': ['Poison'],
 'Nidorina': ['Poison'], 'Nidorino': ['Poison'], 'Ninetales': ['Fire'],
 'Oddish': ['Grass', 'Poison'], 'Omanyte': ['Rock', 'Water'], 'Omastar': ['Rock', 'Water'],
 'Onix': ['Rock', 'Ground'], 'Paras': ['Bug', 'Grass'], 'Parasect': ['Bug', 'Grass'],
 'Persian': ['Normal'], 'Pidgeot': ['Normal', 'Flying'], 'Pidgeotto': ['Normal', 'Flying'],
 'Pidgey': ['Normal', 'Flying'], 'Pikachu': ['Electric'], 'Pinsir': ['Bug'],
 'Poliwag': ['Water'], 'Poliwhirl': ['Water'], 'Poliwrath': ['Water', 'Fighting'],
 'Ponyta': ['Fire'], 'Porygon': ['Normal'], 'Primeape': ['Fighting'],
 'Psyduck': ['Water'], 'Raichu': ['Electric'], 'Rapidash': ['Fire'],
 'Raticate': ['Normal'], 'Rattata': ['Normal'], 'Rhydon': ['Ground', 'Rock'],
 'Rhyhorn': ['Ground', 'Rock'], 'Sandshrew': ['Ground'], 'Sandslash': ['Ground'],
 'Scyther': ['Bug', 'Flying'], 'Seadra': ['Water'], 'Seaking': ['Water'],
 'Seel': ['Water'], 'Shellder': ['Water'], 'Slowbro': ['Water', 'Psychic'],
 'Slowpoke': ['Water', 'Psychic'], 'Snorlax': ['Normal'], 'Spearow': ['Normal', 'Flying'],
 'Squirtle': ['Water'], 'Starmie': ['Water', 'Psychic'], 'Staryu': ['Water'],
 'Tangela': ['Grass'], 'Tauros': ['Normal'], 'Tentacool': ['Water', 'Poison'],
 'Tentacruel': ['Water', 'Poison'], 'Vaporeon': ['Water'], 'Venomoth': ['Bug', 'Poison'],
 'Venonat': ['Bug', 'Poison'], 'Venusaur': ['Grass', 'Poison'], 'Victreebel': ['Grass', 'Poison'],
 'Vileplume': ['Grass', 'Poison'], 'Voltorb': ['Electric'], 'Vulpix': ['Fire'],
 'Wartortle': ['Water'], 'Weedle': ['Bug', 'Poison'], 'Weepinbell': ['Grass', 'Poison'],
 'Weezing': ['Poison'], 'Wigglytuff': ['Normal', 'Fairy'], 'Zapdos': ['Electric', 'Flying'],
 'Zubat': ['Poison', 'Flying'],
 'Chikorita': ['Grass'], 'Bayleef': ['Grass'], 'Meganium': ['Grass'],
 'Cyndaquil': ['Fire'], 'Quilava': ['Fire'], 'Typhlosion': ['Fire'],
 'Totodile': ['Water'], 'Croconaw': ['Water'], 'Feraligatr': ['Water'],
 'Sentret': ['Normal'], 'Furret': ['Normal'], 'Hoothoot': ['Normal', 'Flying'],
 'Noctowl': ['Normal', 'Flying'], 'Ledyba': ['Bug', 'Flying'], 'Ledian': ['Bug', 'Flying'],
 'Spinarak': ['Bug', 'Poison'], 'Ariados': ['Bug', 'Poison'], 'Crobat': ['Poison', 'Flying'],
 'Chinchou': ['Water', 'Electric'], 'Lanturn': ['Water', 'Electric'], 'Pichu': ['Electric'],
 'Cleffa': ['Fairy'], 'Igglybuff': ['Normal', 'Fairy'], 'Togepi': ['Fairy'],
 'Togetic': ['Fairy', 'Flying'], 'Natu': ['Psychic', 'Flying'], 'Xatu': ['Psychic', 'Flying'],
 'Mareep': ['Electric'], 'Flaaffy': ['Electric'], 'Ampharos': ['Electric'],
 'Bellossom': ['Grass'], 'Marill': ['Water', 'Fairy'], 'Azumarill': ['Water', 'Fairy'],
 'Sudowoodo': ['Rock'], 'Politoed': ['Water'], 'Hoppip': ['Grass', 'Flying'],
 'Skiploom': ['Grass', 'Flying'], 'Jumpluff': ['Grass', 'Flying'], 'Aipom': ['Normal'],
 'Sunkern': ['Grass'], 'Sunflora': ['Grass'], 'Yanma': ['Bug', 'Flying'],
 'Wooper': ['Water', 'Ground'], 'Quagsire': ['Water', 'Ground'], 'Espeon': ['Psychic'],
 'Umbreon': ['Dark'], 'Murkrow': ['Dark', 'Flying'], 'Slowking': ['Water', 'Psychic'],
 'Misdreavus': ['Ghost'], 'Unown': ['Psychic'], 'Wobbuffet': ['Psychic'],
 'Girafarig': ['Normal', 'Psychic'], 'Pineco': ['Bug'], 'Forretress': ['Bug', 'Steel'],
 'Dunsparce': ['Normal'], 'Gligar': ['Ground', 'Flying'], 'Steelix': ['Steel', 'Ground'],
 'Snubbull': ['Fairy'], 'Granbull': ['Fairy'], 'Qwilfish': ['Water', 'Poison'],
 'Scizor': ['Bug', 'Steel'], 'Shuckle': ['Bug', 'Rock'], 'Heracross': ['Bug', 'Fighting'],
 'Sneasel': ['Dark', 'Ice'], 'Teddiursa': ['Normal'], 'Ursaring': ['Normal'],
 'Slugma': ['Fire'], 'Magcargo': ['Fire', 'Rock'], 'Swinub': ['Ice', 'Ground'],
 'Piloswine': ['Ice', 'Ground'], 'Corsola': ['Water', 'Rock'], 'Remoraid': ['Water'],
 'Octillery': ['Water'], 'Delibird': ['Ice', 'Flying'], 'Mantine': ['Water', 'Flying'],
 'Skarmory': ['Steel', 'Flying'], 'Houndour': ['Dark', 'Fire'], 'Houndoom': ['Dark', 'Fire'],
 'Kingdra': ['Water', 'Dragon'], 'Phanpy': ['Ground'], 'Donphan': ['Ground'],
 'Porygon2': ['Normal'], 'Stantler': ['Normal'], 'Smeargle': ['Normal'],
 'Tyrogue': ['Fighting'], 'Hitmontop': ['Fighting'], 'Smoochum': ['Ice', 'Psychic'],
 'Elekid': ['Electric'], 'Magby': ['Fire'], 'Miltank': ['Normal'],
 'Blissey': ['Normal'], 'Raikou': ['Electric'], 'Entei': ['Fire'],
 'Suicune': ['Water'], 'Larvitar': ['Rock', 'Ground'], 'Pupitar': ['Rock', 'Ground'],
 'Tyranitar': ['Rock', 'Dark'], 'Lugia': ['Psychic', 'Flying'], 'Ho-Oh': ['Fire', 'Flying'],
 'Celebi': ['Psychic', 'Grass'],
 'Treecko': ['Grass'],
 'Grovyle': ['Grass'],
 'Sceptile': ['Grass'],
 'Torchic': ['Fire'],
 'Combusken': ['Fire', 'Fighting'],
 'Blaziken': ['Fire', 'Fighting'],
 'Mudkip': ['Water'],
 'Marshtomp': ['Water', 'Ground'],
 'Swampert': ['Water', 'Ground'],
 'Poochyena': ['Dark'],
 'Mightyena': ['Dark'],
 'Zigzagoon': ['Normal'],
 'Linoone': ['Normal'],
 'Wurmple': ['Bug'],
 'Silcoon': ['Bug'],
 'Beautifly': ['Bug', 'Flying'],
 'Cascoon': ['Bug'],
 'Dustox': ['Bug', 'Poison'],
 'Lotad': ['Water', 'Grass'],
 'Lombre': ['Water', 'Grass'],
 'Ludicolo': ['Water', 'Grass'],
 'Seedot': ['Grass'],
 'Nuzleaf': ['Grass', 'Dark'],
 'Shiftry': ['Grass', 'Dark'],
 'Taillow': ['Normal', 'Flying'],
 'Swellow': ['Normal', 'Flying'],
 'Wingull': ['Water', 'Flying'],
 'Pelipper': ['Water', 'Flying'],
 'Ralts': ['Psychic', 'Fairy'],
 'Kirlia': ['Psychic', 'Fairy'],
 'Gardevoir': ['Psychic', 'Fairy'],
 'Surskit': ['Bug', 'Water'],
 'Masquerain': ['Bug', 'Flying'],
 'Shroomish': ['Grass'],
 'Breloom': ['Grass', 'Fighting'],
 'Slakoth': ['Normal'],
 'Vigoroth': ['Normal'],
 'Slaking': ['Normal'],
 'Nincada': ['Bug', 'Ground'],
 'Ninjask': ['Bug', 'Flying'],
 'Shedinja': ['Bug', 'Ghost'],
 'Whismur': ['Normal'],
 'Loudred': ['Normal'],
 'Exploud': ['Normal'],
 'Makuhita': ['Fighting'],
 'Hariyama': ['Fighting'],
 'Azurill': ['Normal', 'Fairy'],
 'Nosepass': ['Rock'],
 'Skitty': ['Normal'],
 'Delcatty': ['Normal'],
 'Sableye': ['Dark', 'Ghost'],
 'Mawile': ['Steel', 'Fairy'],
 'Aron': ['Steel', 'Rock'],
 'Lairon': ['Steel', 'Rock'],
 'Aggron': ['Steel', 'Rock'],
 'Meditite': ['Fighting', 'Psychic'],
 'Medicham': ['Fighting', 'Psychic'],
 'Electrike': ['Electric'],
 'Manectric': ['Electric'],
 'Plusle': ['Electric'],
 'Minun': ['Electric'],
 'Volbeat': ['Bug'],
 'Illumise': ['Bug'],
 'Roselia': ['Grass', 'Poison'],
 'Gulpin': ['Poison'],
 'Swalot': ['Poison'],
 'Carvanha': ['Water', 'Dark'],
 'Sharpedo': ['Water', 'Dark'],
 'Wailmer': ['Water'],
 'Wailord': ['Water'],
 'Numel': ['Fire', 'Ground'],
 'Camerupt': ['Fire', 'Ground'],
 'Torkoal': ['Fire'],
 'Spoink': ['Psychic'],
 'Grumpig': ['Psychic'],
 'Spinda': ['Normal'],
 'Trapinch': ['Ground'],
 'Vibrava': ['Ground', 'Dragon'],
 'Flygon': ['Ground', 'Dragon'],
 'Cacnea': ['Grass'],
 'Cacturne': ['Grass', 'Dark'],
 'Swablu': ['Normal', 'Flying'],
 'Altaria': ['Dragon', 'Flying'],
 'Zangoose': ['Normal'],
 'Seviper': ['Poison'],
 'Lunatone': ['Rock', 'Psychic'],
 'Solrock': ['Rock', 'Psychic'],
 'Barboach': ['Water', 'Ground'],
 'Whiscash': ['Water', 'Ground'],
 'Corphish': ['Water'],
 'Crawdaunt': ['Water', 'Dark'],
 'Baltoy': ['Ground', 'Psychic'],
 'Claydol': ['Ground', 'Psychic'],
 'Lileep': ['Rock', 'Grass'],
 'Cradily': ['Rock', 'Grass'],
 'Anorith': ['Rock', 'Bug'],
 'Armaldo': ['Rock', 'Bug'],
 'Feebas': ['Water'],
 'Milotic': ['Water'],
 'Castform': ['Normal'],
 'Kecleon': ['Normal'],
 'Shuppet': ['Ghost'],
 'Banette': ['Ghost'],
 'Duskull': ['Ghost'],
 'Dusclops': ['Ghost'],
 'Tropius': ['Grass', 'Flying'],
 'Chimecho': ['Psychic'],
 'Absol': ['Dark'],
 'Wynaut': ['Psychic'],
 'Snorunt': ['Ice'],
 'Glalie': ['Ice'],
 'Spheal': ['Ice', 'Water'],
 'Sealeo': ['Ice', 'Water'],
 'Walrein': ['Ice', 'Water'],
 'Clamperl': ['Water'],
 'Huntail': ['Water'],
 'Gorebyss': ['Water'],
 'Relicanth': ['Water', 'Rock'],
 'Luvdisc': ['Water'],
 'Bagon': ['Dragon'],
 'Shelgon': ['Dragon'],
 'Salamence': ['Dragon', 'Flying'],
 'Beldum': ['Steel', 'Psychic'],
 'Metang': ['Steel', 'Psychic'],
 'Metagross': ['Steel', 'Psychic'],
 'Regirock': ['Rock'],
 'Regice': ['Ice'],
 'Registeel': ['Steel'],
 'Latias': ['Dragon', 'Psychic'],
 'Latios': ['Dragon', 'Psychic'],
 'Kyogre': ['Water'],
 'Groudon': ['Ground'],
 'Rayquaza': ['Dragon', 'Flying'],
 'Jirachi': ['Steel', 'Psychic'],
 'Deoxys': ['Psychic'],
}

ALIASES = {
    "nidoran f": "nidoran♀", "nidoran female": "nidoran♀", "nidoranf": "nidoran♀",
    "nidoran-f": "nidoran♀", "nidoran m": "nidoran♂", "nidoran male": "nidoran♂",
    "nidoranm": "nidoran♂", "nidoran-m": "nidoran♂", "farfetchd": "farfetch'd",
    "farfetched": "farfetch'd", "mr mime": "mr. mime", "mr.mime": "mr. mime",
    "mrmime": "mr. mime",
    "deoxys normal": "deoxys", "deoxys-normal": "deoxys",
}

def get_sprite(dex_num, shiny=False):
    base = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon"
    if shiny:
        return f"{base}/shiny/{dex_num}.png"
    return f"{base}/{dex_num}.png"

def resolve_query(text):
    if not text:
        return ""
    key = " ".join(text.strip().lower().split())
    return ALIASES.get(key, key)

def xp_for_level(level):
    return 50 + (level * 20)

def add_xp(user, mon, amount):
    if not mon:
        return False, None
    mon.setdefault("xp", 0)
    mon["xp"] += amount
    leveled = False
    evolved_to = None
    while mon["xp"] >= xp_for_level(mon_level(user, mon)):
        mon["xp"] -= xp_for_level(mon_level(user, mon))
        new_level = mon_level(user, mon) + 1
        mon["level"] = new_level
        remember_species_level(user, mon["name"], new_level)
        leveled = True
        if new_level >= 25 and evolved_to is None:
            if mon["name"] == "Wurmple":
                evo = random.choice(("Silcoon", "Cascoon"))
            else:
                evo = EVO_MAP.get(mon["name"])
            if evo and evo != mon["name"]:
                apply_evolution(user, mon, evo)
                evolved_to = evo
    return leveled, evolved_to

def canonical_species(text):
    key = resolve_query(text)
    for name in POKEMON:
        if name.lower() == key:
            return name
    return None

def find_owned(user, query):
    key = resolve_query(query)
    for mon in user.get("pokemon", []):
        nick = mon.get("nickname")
        if mon["name"].lower() == key or (nick and nick.lower() == key):
            return mon
    for mon in user.get("pokemon", []):
        if resolve_query(mon["name"]) == key:
            return mon
    return None

def mon_level(user, mon):
    own = mon.get("level")
    if isinstance(own, int) and own >= 1:
        return own
    return user.get("levels", {}).get(mon["name"], 1)

def set_grinder(user, mon):
    user["grinder"] = mon.get("id") if mon else None

def get_grinder(user):
    gid = user.get("grinder")
    if not gid:
        return None
    for mon in user.get("pokemon", []):
        if mon.get("id") == gid:
            return mon
    return None

def catch_coins(name, shiny):
    coins = 10 if name in RARE_POKEMON else 5
    if shiny:
        coins *= 2
    return coins

STAT_KEYS = ("hp", "atk", "def", "spa", "spd", "spe")

def blank_evs():
    return {key: 0 for key in STAT_KEYS}

def roll_ivs():
    return {key: random.randint(0, 31) for key in STAT_KEYS}

def ensure_spread(mon):
    """Give a Pokémon permanent IVs and an EV table. Returns True if it changed."""
    if not isinstance(mon, dict):
        return False
    changed = False
    ivs = mon.get("ivs")
    if not isinstance(ivs, dict) or any(key not in ivs for key in STAT_KEYS):
        mon["ivs"] = roll_ivs()
        changed = True
    evs = mon.get("evs")
    if not isinstance(evs, dict) or any(key not in evs for key in STAT_KEYS):
        mon["evs"] = blank_evs()
        changed = True
    else:
        for key in STAT_KEYS:
            evs[key] = max(0, min(252, int(evs.get(key, 0))))
    return changed

def _base_stat(mon, key):
    stats = mon.get("stats") or {}
    if key in stats:
        try:
            return int(stats[key])
        except (TypeError, ValueError):
            pass
    tup = BASE_STATS.get(mon.get("name"), (50, 50, 50, 50, 50, 50))
    return int(tup[STAT_KEYS.index(key)])

def calc_battle_stat(mon, key, level=None):
    """Gen 3+ stat. Nature is always neutral."""
    ensure_spread(mon)
    level = int(level or mon.get("level") or 1)
    base = _base_stat(mon, key)
    iv = int(mon["ivs"].get(key, 0))
    ev = int(mon["evs"].get(key, 0))
    inner = math.floor((2 * base + iv + math.floor(ev / 4)) * level / 100)
    if key == "hp":
        return inner + level + 10
    return inner + 5

def grant_evs(mon, defeated_stats):
    """Win EVs from the defeated mon's best base stats. Caps are 252 / 510."""
    ensure_spread(mon)
    evs = mon["evs"]
    total = sum(int(evs[key]) for key in STAT_KEYS)
    if total >= 510:
        return []
    defeated_stats = defeated_stats or {}
    order = sorted(STAT_KEYS, key=lambda key: int(defeated_stats.get(key, 0) or 0), reverse=True)
    gained = []
    for key in order:
        if total >= 510 or len(gained) >= 2:
            break
        try:
            base = int(defeated_stats.get(key, 0) or 0)
        except (TypeError, ValueError):
            base = 0
        amount = 3 if base >= 120 else 2 if base >= 80 else 1
        room = min(252 - int(evs[key]), 510 - total, amount)
        if room <= 0:
            continue
        evs[key] = int(evs[key]) + room
        total += room
        gained.append((key, room))
    return gained

def new_mon(name, dex, shiny, level=1, starter=False, caught_at=None):
    stats = BASE_STATS.get(name, (50, 50, 50, 50, 50, 50))
    mon = {
        "id": uuid.uuid4().hex,
        "name": name,
        "dex": dex,
        "caught_at": caught_at or datetime.now(timezone.utc).isoformat(),
        "level": level,
        "shiny": shiny,
        "nickname": None,
        "stats": {
            "hp": stats[0],
            "atk": stats[1],
            "def": stats[2],
            "spa": stats[3],
            "spd": stats[4],
            "spe": stats[5],
        },
        "ivs": roll_ivs(),
        "evs": blank_evs(),
    }
    if starter:
        mon["starter"] = True
    return mon

def apply_evolution(user, mon, new_name):
    old_name = mon["name"]
    mon["name"] = new_name
    mon["dex"] = NAME_TO_DEX.get(new_name, mon.get("dex"))
    stats = BASE_STATS.get(new_name, (50, 50, 50, 50, 50, 50))
    mon["stats"] = {
        "hp": stats[0],
        "atk": stats[1],
        "def": stats[2],
        "spa": stats[3],
        "spd": stats[4],
        "spe": stats[5],
    }
    remember_species_level(user, new_name, mon.get("level", 1))
    note_dex(user, mon["dex"])
    return old_name

def remember_species_level(user, name, level):
    levels = user.setdefault("levels", {})
    levels[name] = max(levels.get(name, 1), level)

def note_dex(user, dex):
    if dex is None:
        return
    try:
        dex = int(dex)
    except (TypeError, ValueError):
        return
    dexes = user.setdefault("dex", [])
    if dex not in dexes:
        dexes.append(dex)

def caught_dex_ids(user):
    found = set()
    for raw in user.get("dex") or []:
        try:
            found.add(int(raw))
        except (TypeError, ValueError):
            continue
    for mon in user.get("pokemon") or []:
        if isinstance(mon, dict) and mon.get("dex"):
            try:
                found.add(int(mon["dex"]))
            except (TypeError, ValueError):
                continue
    return found

def apply_shiny_charm(user, shiny, roll=None):
    raw = user.get("shiny_charm")
    if raw is True:
        charges = 1
    elif not raw:
        charges = 0
    else:
        try:
            charges = int(raw)
        except (TypeError, ValueError):
            charges = 0
    if charges < 1:
        return bool(shiny)
    if shiny:
        return True
    user["shiny_charm"] = charges - 1 if charges > 1 else False
    chance = random.random() if roll is None else roll
    return chance < CHARM_SHINY_CHANCE

def stone_target(user, text):
    text = " ".join(text.strip().split())
    parts = text.split()
    if len(parts) >= 2:
        form = parts[-1].lower()
        head = " ".join(parts[:-1]).strip()
        mon = find_owned(user, head) if head else None
        if mon is not None and mon["name"] == "Eevee" and form in EEVEE_FORMS:
            return mon, EEVEE_FORMS[form], None
        if mon is not None and form in BRANCH_EVOLUTIONS.get(mon["name"], {}):
            return mon, BRANCH_EVOLUTIONS[mon["name"]][form], None
    mon = find_owned(user, text)
    if mon is None:
        return None, None, f"You don't have a {text}."
    if mon["name"] == "Eevee":
        return mon, None, "Eevee needs a form: `!stone eevee vaporeon`, `jolteon`, `flareon`, `espeon`, or `umbreon`."
    if mon["name"] == "Slowpoke":
        return mon, None, "Slowbro is `!evolve`. For Slowking: `!stone slowpoke slowking`."
    new_name = STONE_EVOLUTIONS.get(mon["name"])
    if not new_name:
        hint = BRANCH_EVOLUTIONS.get(mon["name"])
        if hint:
            choices = ", ".join(f"`{name}`" for name in hint)
            return mon, None, f"**{mon['name']}** needs a form: {choices}."
        return mon, None, f"**{mon['name']}** can't evolve with a stone."
    return mon, new_name, None

def same_mon(mon, snap):
    if not mon or not snap:
        return False
    if snap.get("id") and mon.get("id"):
        return mon["id"] == snap["id"]
    return mon.get("caught_at") == snap.get("caught_at") and mon.get("name") == snap.get("name")

def grant_catch(user, name, dex, shiny):
    mon = new_mon(name, dex, shiny)
    user.setdefault("pokemon", []).append(mon)
    remember_species_level(user, name, mon["level"])
    note_dex(user, dex)
    if not user.get("has_starter", False):
        user["catches_without_starter"] = user.get("catches_without_starter", 0) + 1
    coins = catch_coins(name, shiny)
    user["coins"] = user.get("coins", 0) + coins
    user["caught"] = user.get("caught", len(user["pokemon"]) - 1) + 1
    return mon, coins

def record_spawn(name):
    stats = data.setdefault("spawn_stats", {})
    stats[name] = stats.get(name, 0) + 1

def default_data_path():
    env = os.getenv("DATA_PATH")
    if env:
        return env
    preferred_dir = "/data"
    try:
        os.makedirs(preferred_dir, exist_ok=True)
        probe = os.path.join(preferred_dir, ".pokelarp-write-test")
        with open(probe, "a", encoding="utf-8") as handle:
            handle.write("")
        os.remove(probe)
        return os.path.join(preferred_dir, "pokelarp_data.json")
    except OSError:
        return str(Path(__file__).resolve().parent.parent / "pokelarp_data.json")

DATA_PATH = default_data_path()

data = {
    "users": {},
    "spawns": {},
    "next_spawn": {},
    "spawn_channels": {},
    "trades": {},
    "late_catches": {},
    "spawn_stats": {},
    "species_stats": {},
}

def _empty():
    return {
        "users": {},
        "spawns": {},
        "next_spawn": {},
        "spawn_channels": {},
        "trades": {},
        "late_catches": {},
        "spawn_stats": {},
        "species_stats": {},
        "spawn_channels_seeded": False,
    }

def parse_dt(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

def load():
    global data
    directory = os.path.dirname(DATA_PATH)
    if directory:
        os.makedirs(directory, exist_ok=True)
    if not os.path.exists(DATA_PATH):
        data = _empty()
        _seed_channels()
        return data
    with open(DATA_PATH, "r", encoding="utf-8") as handle:
        loaded = json.load(handle)
    if not isinstance(loaded, dict):
        raise RuntimeError(f"{DATA_PATH} is not a JSON object")
    loaded.setdefault("users", {})
    loaded.setdefault("spawns", {})
    loaded.setdefault("next_spawn", {})
    loaded.setdefault("spawn_channels", {})
    loaded.setdefault("trades", {})
    loaded.setdefault("late_catches", {})
    loaded.setdefault("spawn_stats", {})
    loaded.setdefault("species_stats", {})
    legacy = loaded.get("current_spawn")
    if legacy and isinstance(legacy, dict) and not loaded["spawns"]:
        channel_id = legacy.get("channel_id")
        if channel_id is not None:
            loaded["spawns"][str(channel_id)] = legacy
    loaded["current_spawn"] = None
    data = loaded
    _apply_saved_species_stats()
    seeded = _seed_channels(save_now=False)
    migrated = _migrate_last_spawns()
    migrated_users = _migrate_users()
    migrated_stats = _migrate_stats()
    if seeded or migrated or legacy or migrated_users or migrated_stats:
        save()
    return data

def save():
    directory = os.path.dirname(DATA_PATH)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = DATA_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, DATA_PATH)

def _seed_channels(save_now=True):
    if data.get("spawn_channels_seeded"):
        return False
    for channel_id, rates in DEFAULT_SPAWN_CHANNELS.items():
        data["spawn_channels"].setdefault(
            str(channel_id), {"min": rates["min"], "max": rates["max"]}
        )
    data["spawn_channels_seeded"] = True
    if save_now:
        save()
    return True

def _migrate_users():
    changed = False
    users = data.get("users", {})
    for user in users.values():
        if not isinstance(user, dict):
            continue
        if user.pop("picking_starter", None):
            changed = True
        pokemon = user.setdefault("pokemon", [])
        user.setdefault("inventory", {})
        user.setdefault("levels", {})
        dexes = []
        seen = set()
        for raw in user.get("dex") or []:
            try:
                number = int(raw)
            except (TypeError, ValueError):
                changed = True
                continue
            if number not in seen:
                seen.add(number)
                dexes.append(number)
        if dexes != user.get("dex"):
            changed = True
        user["dex"] = dexes
        for mon in pokemon:
            if not isinstance(mon, dict):
                continue
            if not mon.get("id"):
                mon["id"] = uuid.uuid4().hex
                changed = True
            dex = mon.get("dex")
            if dex is None and mon.get("name") in NAME_TO_DEX:
                mon["dex"] = NAME_TO_DEX[mon["name"]]
                changed = True
            try:
                number = int(dex) if dex is not None else None
            except (TypeError, ValueError):
                number = None
            if number and number not in seen:
                dexes.append(number)
                seen.add(number)
                changed = True
    for trade in data.get("trades", {}).values():
        if not isinstance(trade, dict):
            continue
        for side in ("a", "b"):
            offer = trade.get(f"offer_{side}")
            uid = trade.get(side)
            if not isinstance(offer, dict) or offer.get("id") or not uid:
                continue
            owner = users.get(str(uid), {})
            for mon in owner.get("pokemon", []):
                if not isinstance(mon, dict) or not mon.get("id"):
                    continue
                if mon.get("caught_at") == offer.get("caught_at") and mon.get("name") == offer.get("name"):
                    offer["id"] = mon["id"]
                    changed = True
                    break
    return changed

def set_species_base(name, stats):
    block = {
        "hp": int(stats["hp"]),
        "atk": int(stats["atk"]),
        "def": int(stats["def"]),
        "spa": int(stats["spa"]),
        "spd": int(stats["spd"]),
        "spe": int(stats["spe"]),
    }
    BASE_STATS[name] = (block["hp"], block["atk"], block["def"], block["spa"], block["spd"], block["spe"])
    data.setdefault("species_stats", {})[name] = block


def _apply_saved_species_stats():
    saved = data.get("species_stats") or {}
    if not isinstance(saved, dict):
        return
    for name, block in saved.items():
        if not isinstance(block, dict):
            continue
        try:
            BASE_STATS[name] = tuple(int(block[key]) for key in ("hp", "atk", "def", "spa", "spd", "spe"))
        except (KeyError, TypeError, ValueError):
            continue


def _migrate_stats():
    changed = False
    for user in data.get("users", {}).values():
        if not isinstance(user, dict):
            continue
        for mon in user.get("pokemon", []):
            if not isinstance(mon, dict):
                continue
            if "stats" not in mon:
                stats = BASE_STATS.get(mon.get("name"), (50, 50, 50, 50, 50, 50))
                mon["stats"] = {
                    "hp": stats[0],
                    "atk": stats[1],
                    "def": stats[2],
                    "spa": stats[3],
                    "spd": stats[4],
                    "spe": stats[5],
                }
                changed = True
            if ensure_spread(mon):
                changed = True
    return changed

def _migrate_last_spawns():
    now = datetime.now(timezone.utc)
    migrated = False
    for key, value in list(data.items()):
        if not isinstance(key, str) or not key.startswith("last_spawn_"):
            continue
        channel_id = key[len("last_spawn_"):]
        data.setdefault("next_spawn", {})
        if channel_id in data["next_spawn"]:
            continue
        try:
            last = parse_dt(value)
        except (TypeError, ValueError):
            continue
        rates = data.get("spawn_channels", {}).get(channel_id, {"min": 5})
        earliest = last + timedelta(minutes=int(rates.get("min", 5)))
        data["next_spawn"][channel_id] = (earliest if earliest > now else now).isoformat()
        migrated = True
    return migrated

def spawn_channel_map():
    result = {}
    for key, rates in data.get("spawn_channels", {}).items():
        try:
            channel_id = int(key)
        except (TypeError, ValueError):
            continue
        min_m = int(rates.get("min", 5))
        max_m = int(rates.get("max", min_m))
        result[channel_id] = {"min": min_m, "max": max(max_m, min_m)}
    return result

def set_spawn_rate(channel_id, min_minutes, max_minutes):
    data.setdefault("spawn_channels", {})[str(channel_id)] = {
        "min": min_minutes,
        "max": max_minutes,
    }
    save()

def remove_spawn_channel(channel_id):
    data.get("spawn_channels", {}).pop(str(channel_id), None)
    data.get("spawns", {}).pop(str(channel_id), None)
    data.get("next_spawn", {}).pop(str(channel_id), None)
    save()

def ensure_user(user_id):
    user_id = str(user_id)
    users = data.setdefault("users", {})
    if user_id not in users:
        users[user_id] = {
            "pokemon": [],
            "levels": {},
            "has_starter": False,
            "catches_without_starter": 0,
            "coins": 0,
            "inventory": {},
            "dex": [],
        }
    user = users[user_id]
    user.setdefault("pokemon", [])
    user.setdefault("levels", {})
    user.setdefault("has_starter", False)
    user.setdefault("catches_without_starter", 0)
    user.setdefault("coins", 0)
    user.setdefault("inventory", {})
    user.setdefault("dex", [])
    return user

def blank_user():
    return {
        "pokemon": [],
        "levels": {},
        "has_starter": False,
        "catches_without_starter": 0,
        "coins": 0,
        "inventory": {},
    }

def pop_pokemon(user, pred):
    for index, mon in enumerate(user.get("pokemon", [])):
        if pred(mon):
            return user["pokemon"].pop(index)
    return None

def cooldown_remaining(iso_value, hours):
    if not iso_value:
        return None
    ready_at = parse_dt(iso_value) + timedelta(hours=hours)
    now = datetime.now(timezone.utc)
    if now >= ready_at:
        return None
    return ready_at - now

def format_wait(delta):
    total = int(delta.total_seconds())
    hours, rem = divmod(total, 3600)
    minutes = rem // 60
    if hours and minutes:
        return f"{hours}h {minutes}m"
    if hours:
        return f"{hours}h"
    return f"{max(minutes, 1)}m"

def set_late_catch(channel_id, pokemon, when=None):
    when = when or datetime.now(timezone.utc)
    data.setdefault("late_catches", {})[str(channel_id)] = {
        "pokemon": {
            "name": pokemon["name"],
            "dex": pokemon["dex"],
            "shiny": bool(pokemon.get("shiny", False)),
        },
        "at": when.isoformat(),
    }

def get_late_catch(channel_id):
    entry = data.get("late_catches", {}).get(str(channel_id))
    if not entry:
        return None
    try:
        at = parse_dt(entry["at"])
    except (KeyError, ValueError):
        return None
    return entry["pokemon"], at

def mon_offered(mon):
    mid = mon.get("id")
    caught_at = mon.get("caught_at")
    for trade in data.get("trades", {}).values():
        for key in ("offer_a", "offer_b"):
            offer = trade.get(key)
            if not offer:
                continue
            if mid and offer.get("id") and offer["id"] == mid:
                return True
            if not mid or not offer.get("id"):
                if offer.get("caught_at") == caught_at and offer.get("name") == mon.get("name"):
                    return True
    return False

def schedule_next_spawn(channel_id, when):
    data.setdefault("next_spawn", {})[str(channel_id)] = when.isoformat()

def next_spawn_at(channel_id):
    raw = data.get("next_spawn", {}).get(str(channel_id))
    if not raw:
        return None
    return parse_dt(raw)
