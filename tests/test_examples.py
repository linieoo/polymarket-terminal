"""The bots of deploy/vps/*.env.example: settings that the code knows, and a description on the dashboard."""

import shlex
from pathlib import Path

import pytest

from polysim.dashboard import DESC
from polysim.replaycli import expand_variants, make_bot
from polysim.rewards import RewardBot
from polysim.slow import SlowBot

VPS = Path(__file__).parent.parent / "deploy" / "vps"
FLAGS = {"--isolated", "--carry"}  # options of polysim-paper without a value


def settings(name: str) -> tuple[list[str], list[str], set[str]]:
    line = next(x for x in (VPS / f"{name}.env.example").read_text().splitlines() if x.startswith(f"{name.upper()}_ARGS="))
    words, bots, params, flags = iter(shlex.split(line.split("=", 1)[1])), [], [], set()
    for option in words:
        if option in FLAGS:
            flags.add(option)
        else:
            {"--bot": bots, "--param": params}.get(option, []).append(next(words))
    return bots, params, flags


@pytest.mark.parametrize("name, make, least", [("rewards", RewardBot.make, 10), ("slow", SlowBot.make, 5), ("far", SlowBot.make, 0)])
def test_example_bots(name, make, least):
    names, params, _ = settings(name)
    bots = {b: {} for b in names}
    assert len(bots) == len(names) > least
    for x in params:
        bot, _, setting = x.partition(".")
        bots[bot].update([setting.split("=", 1)])
    for bot, own in bots.items():
        assert make(bot, **own).bot_id == bot
        assert bot in DESC and not DESC[bot].startswith("Stopped"), f"{bot} has no description or counts as stopped"


def test_example_paper_bots():
    names, params, flags = settings("paper")
    bots = expand_variants(names, params, [])
    assert flags == FLAGS and {x.partition(".")[0] for x in params} <= {bot for _, bot, _ in bots}
    for target, bot, own in bots:
        make_bot(target, own)
        assert bot in DESC and not DESC[bot].startswith("Stopped"), bot
