import discord
from discord import app_commands
from discord.ext import commands


class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="commands", description="Show all PokéLarp commands")
    async def commands_slash(self, interaction: discord.Interaction):
        embed = discord.Embed(title="PokéLarp Commands", color=0xFF69B4)
        embed.add_field(
            name="Catching",
            value=(
                "`catch` — catch the wild Pokémon in this channel\n"
                "`!starter` — pick your starter (once)\n"
                "`!ball` — copy of the last catch here, within 5 min\n"
                "`!greatball` — same, within 15 min\n"
                "`!lure` — spawn one now (buy a Lure)\n"
                "`!lure fire` — spawn that type (buy a Type Lure)\n"
                "Master Ball — only one person can catch a legendary (500 coins)"
            ),
            inline=False,
        )
        embed.add_field(
            name="Your Pokémon",
            value=(
                "`!bag` — your Pokémon and coins\n"
                "`!bag shinies` / `!bag items` / `!bag Fire`\n"
                "`!bag sort level` / `!bag sort amount` / `!bag sort type`\n"
                "`!info <name>` — details on one\n"
                "`!hp <pokemon>` — current HP\n"
                "`!fainted` — list fainted Pokémon\n"
                "`!release <pokemon>` — release one for 2 coins\n"
                "`!release <amount> <pokemon>` — release that many\n"
                "`!release all <pokemon>` — release all of that Pokémon\n"
                "`!release all` — release everything\n"
                "`!dupes` — list duplicates\n"
                "`!missing` / `!missing1` / `!missing2`\n"
                "`!dex` / `!dex gen 1` / `!dex gen 2`\n"
                "`!evolve <pokemon>` — level evolution, including stage 2, once a day\n"
                "`!grind <pokemon>` — set your grinder (`!grind clear` to stop)\n"
                "`!level` — your grinder's level\n"
                "`!me` — your profile"
            ),
            inline=False,
        )
        embed.add_field(
            name="Battle",
            value=(
                "`!battle bot` — fight a bot with your first healthy team mon\n"
                "`!battle bot <pokemon>` — fight a bot with a specific Pokémon\n"
                "`!battle @user` — challenge with your first healthy team mon\n"
                "`!battle @user <pokemon>` — challenge with a specific Pokémon\n"
                "`!pick <pokemon>` — accept a challenge\n"
                "`!pick fav <pokemon>` — accept with a favorite\n"
                "`!team` — show your team\n"
                "`!team add <pokemon>` — add to team (max 6)\n"
                "`!team remove <pokemon>` — remove from team\n"
                "`!team clear` — clear team"
            ),
            inline=False,
        )
        embed.add_field(
            name="Favorites",
            value=(
                "`!fav <pokemon>` — mark as favorite\n"
                "`!unfav <pokemon>` — remove favorite\n"
                "`!favs` — list your favorites\n"
                "`!top` — your 10 highest level Pokémon\n"
                "`!list <pokemon>` — all copies of a species"
            ),
            inline=False,
        )
        embed.add_field(
            name="Daily & Shop",
            value=(
                "`!daily` — 25 coins, every 24h\n"
                "`!balance` — your coins\n"
                "`!shop` — item list\n"
                "`!buy ball|greatball|lure|typelure|candy|stone|charm|masterball|potion`\n"
                "`!potion <pokemon>` — fully heal\n"
                "`!candy <pokemon>` — +5 levels, evolves at 25\n"
                "`!stone <pokemon>` — stone, trade, or friendship evolution\n"
                "`!charm` — next 10 catches are 5% shiny"
            ),
            inline=False,
        )
        embed.add_field(
            name="Social",
            value=(
                "`!gift @user <pokemon>` — give a Pokémon\n"
                "`!trade @user` — then `!offer`, `!confirm`, `!cancel`\n"
                "`!donate @user <amount>` — give coins\n"
                "`!request @user <amount>` — ask for coins\n"
                "`!leaderboard` — top catchers"
            ),
            inline=False,
        )
        embed.add_field(
            name="Admin",
            value=(
                "`!spawn` — force a normal spawn here\n"
                "`!spawnrate <min> <max>` — set this channel (`!spawnrate off` removes it)\n"
                "`!legendary` — test legendary, not kept, no Master Ball used\n"
                "`!legendarystart` — start the weekly legendary\n"
                "`!give 500` or `!give 5 stone` — give yourself coins or items\n"
                "`!checkdaily` — last daily and last evolve"
            ),
            inline=False,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Help(bot))