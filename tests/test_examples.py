"""The bots of deploy/vps/*.env.example: settings that the code knows, and a description on the dashboard."""

import shlex
from pathlib import Path

import pytest

from polysim.dashboard import DESC
from polysim.rewards import RewardBot
from polysim.slow import SlowBot

VPS = Path(__file__).parent.parent / "deploy" / "vps"


@pytest.mark.parametrize("name, make", [("rewards", RewardBot.make), ("slow", SlowBot.make)])
def test_example_bots(name, make):
    line = next(x for x in (VPS / f"{name}.env.example").read_text().splitlines() if x.startswith(f"{name.upper()}_ARGS="))
    words, bots = shlex.split(line.split("=", 1)[1]), {}
    for option, value in zip(words[::2], words[1::2]):
        if option == "--bot":
            assert value not in bots
            bots[value] = {}
        elif option == "--param":
            bot, _, setting = value.partition(".")
            bots[bot].update([setting.split("=", 1)])
    assert len(bots) > 10
    for bot, params in bots.items():
        assert make(bot, **params).bot_id == bot
        assert bot in DESC, f"{bot} has no description"
