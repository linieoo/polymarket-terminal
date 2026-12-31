"""What a paper bot took from the real books stays taken (polysim.taken)."""
from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest

from polysim.slowfeed import Book
from polysim.taken import Once, first_price


@dataclass
class Bot(Once):
    held: dict = field(default_factory=dict)


M = SimpleNamespace(yes="Y", no="N")


def test_a_bid_is_sold_into_once_until_somebody_adds_to_it():
    b = Bot({"Y": 1})
    bid = lambda n: [(0.36, n), (0.35, 40.0)]
    assert b.left(M, True, False, bid(12.0)) == bid(12.0)
    b.take(M, True, False, bid(12.0), 12.0)
    assert b.left(M, True, False, bid(12.0)) == [(0.35, 40.0)]  # the 12 are still in the real book
    assert b.left(M, True, False, bid(20.0)) == [(0.36, 8.0), (0.35, 40.0)]
    b.take(M, True, False, b.left(M, True, False, bid(20.0)), 10.0)  # 8 and 2
    assert b.had == {"N": {0.64: 20.0, 0.65: 2.0}}
    assert b.left(M, True, False, [(0.36, 5.0)]) == []  # real traders took most of it, and all at 35c
    assert b.left(M, True, False, bid(20.0)) == [(0.36, 15.0), (0.35, 40.0)]


def test_one_order_stands_in_the_books_of_both_tokens():
    b = Bot()
    b.take(M, True, False, [(0.36, 12.0)], 12.0)  # somebody who pays 36c for Yes offers No at 64c
    assert b.left(M, False, True, [(0.64, 12.0), (0.65, 9.0)]) == [(0.65, 9.0)]
    b.take(M, False, True, [(0.65, 9.0)], 4.0)
    assert b.left(M, True, False, [(0.36, 12.0), (0.35, 9.0)]) == [(0.35, 5.0)]
    assert b.left(M, True, True, [(0.40, 7.0)]) == [(0.40, 7.0)]  # the other side of the book is not touched


def test_newer_books_say_what_is_gone():
    b = Bot()
    b.take(M, True, True, [(0.40, 10.0), (0.41, 10.0)], 15.0)
    b.watch({"Y": None})  # not known now: nothing is forgotten
    b.left(M, True, True, [])
    assert b.had["Y"] == {0.40: 10.0, 0.41: 5.0}
    b.watch({"Y": Book([(0.39, 5.0)], [(0.41, 3.0)])})
    assert b.left(M, True, True, [(0.40, 10.0), (0.41, 10.0)]) == [(0.40, 10.0), (0.41, 7.0)]


def test_after_a_restart_what_is_there_may_be_ours_already():
    b = Bot({"Y": 1})
    assert b.left(M, True, True, [(0.40, 10.0)]) == [] and b.left(M, True, True, [(0.40, 30.0)]) == [(0.40, 20.0)]
    assert b.left(M, False, True, [(0.60, 10.0)]) == [(0.60, 10.0)]  # it holds none of these


def test_the_price_for_so_many_shares():
    assert first_price([(0.36, 3.0), (0.35, 2.0)], 5) == 0.35 and first_price([(0.36, 3.0)], 5) is None
    assert first_price([(0.36, 5.0)], 5) == pytest.approx(0.36)
