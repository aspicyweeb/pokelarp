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
                "`Master Ball` — required to catch legendaries (buy from shop)"
            ),
            inline=False,
        )
        embed.add_field(
            name="Your Pokémon",
            value=(
                "`!bag` — see your Pokémon + coins\n"
                "`!bag shinies` / `!bag Fire` — filters\n"
                "`!info <name>` — details on one\n"
                "`!nickname <pokemon> <name>` — rename\n"
                "`!release <pokemon>` — release one for 2 coins\n"
                "`!release <amount> <pokemon>` — release that many for 2 coins each\n"
                "`!release all <pokemon>` — release all of that Pokémon\n"
                "`!release all` — release everything\n"
                "`!dupes` — list your duplicates\n"
                "`!missing` / `!missing1` / `!missing2` — missing Pokémon\n"
                "`!dex gen 1` / `!dex gen 2` — Pokédex progress\n"
                "`!evolve <pokemon>` — free evolve, once a day (first stage)\n"
                "`!grind <pokemon>` — set your grinder\n"
                "`!level` — check your grinder’s level"
            ),
            inline=False,
        )
        embed.add_field(
            name="Daily & Shop",
            value=(
                "`!daily` — claim 25 coins (every 24h)\n"
                "`!shop` — see items\n"
                "`!buy ball|greatball|candy|stone|charm|masterball`\n"
                "`!candy <pokemon>` — level up one\n"
                "`!stone <pokemon>` — evolve, including second stage\n"
                "`!charm` — next catch has a 5% shiny chance"
            ),
            inline=False,
        )
        embed.add_field(
            name="Social & Coins",
            value=(
                "`!gift @user <pokemon>` — give a Pokémon\n"
                "`!trade @user` — start a trade, then `!offer` / `!confirm`\n"
                "`!donate @user <amount>` — give coins\n"
                "`!request @user <amount>` — ask for coins\n"
                "`!me` — your profile\n"
                "`!leaderboard` — top catchers"
            ),
            inline=False,
        )
        embed.add_field(
            name="Admin",
            value=(
                "`!spawn` — force a normal spawn\n"
                "`!legendary` — force a test legendary spawn\n"
                "`!legendarystart` — start the weekly legendary cycle"
            ),
            inline=False,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Help(bot))