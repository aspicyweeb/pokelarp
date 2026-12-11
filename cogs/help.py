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
                "`!greatball` — same, within 15 min"
            ),
            inline=False,
        )

        embed.add_field(
            name="Your Pokémon",
            value=(
                "`!bag` — your Pokémon (5 per page, sorted by count)\n"
                "`!bag shinies` / `!bag Fire` — filters\n"
                "`!info <name>` — details on one\n"
                "`!dupes` — only species you have more than one of\n"
                "`!missing` / `!missing gen1` / `!missing gen2` — what you still need\n"
                "`!dex gen 1` / `!dex gen 2` — Pokédex progress"
            ),
            inline=False,
        )

        embed.add_field(
            name="Managing Pokémon",
            value=(
                "`!release <pokemon>` — release one (+2 coins)\n"
                "`!release all <pokemon>` — release every copy of that species\n"
                "`!release all` — release everything (confirmation)\n"
                "`!evolve <pokemon>` — free evolve, once a day\n"
                "`!stone <pokemon>` — evolve with a stone\n"
                "`!grind <pokemon>` — set a Pokémon to gain XP from chatting"
            ),
            inline=False,
        )

        embed.add_field(
            name="Gifting & Trading",
            value=(
                "`!gift @user <pokemon>` — gift one\n"
                "`!gift @user all <pokemon>` — gift every copy of that species\n"
                "`!drain @user` — give someone all your Pokémon (confirmation)\n"
                "`!trade @user` — start a trade"
            ),
            inline=False,
        )

        embed.add_field(
            name="Coins & Shop",
            value=(
                "`!daily` — claim 25 coins (every 24h)\n"
                "`!donate @user <amount>` — send coins\n"
                "`!request @user <amount>` — request coins\n"
                "`!shop` — see items\n"
                "`!buy ball|greatball|candy|stone|charm`"
            ),
            inline=False,
        )

        embed.add_field(
            name="Other",
            value=(
                "`!me` — your profile\n"
                "`!leaderboard` — top catchers\n"
                "`!balance` — check your coins"
            ),
            inline=False,
        )

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(Help(bot))