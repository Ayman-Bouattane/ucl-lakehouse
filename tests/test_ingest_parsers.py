from collections import Counter
from pathlib import Path

import pytest

from ucl.common.bronze import IngestionError
from ucl.ingest import openfootball, uefa_coefficients

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def of_matches():
    return openfootball.parse((FIXTURES / "openfootball_cl_2024-25.txt").read_text(encoding="utf-8"))


def test_openfootball_counts_match_uefa(of_matches):
    assert len(of_matches) == 189
    assert Counter(m["stage"] for m in of_matches) == {"League": 144, "Playoffs": 16, "Finals": 29}
    teams = {m["home_team"] for m in of_matches} | {m["away_team"] for m in of_matches}
    assert len(teams) == 36
    # Official total: 618 goals, counting extra time but not shoot-outs.
    goals = sum((m["aet_home"] if m["aet_home"] is not None else m["ft_home"]) +
                (m["aet_away"] if m["aet_away"] is not None else m["ft_away"]) for m in of_matches)  # fmt: skip
    assert goals == 618


def test_openfootball_first_and_final(of_matches):
    first, final = of_matches[0], of_matches[-1]
    assert (first["date"], first["kickoff_local"], first["home_team"], first["away_team"]) == (
        "2024-09-17", "18:45", "BSC Young Boys", "Aston Villa FC"
    )
    assert (first["ft_home"], first["ft_away"], first["ht_home"], first["ht_away"]) == (0, 3, 0, 2)
    assert (final["date"], final["round"], final["home_team"], final["ft_home"], final["ft_away"]) == (
        "2025-05-31", "Final", "Paris Saint-Germain FC", 5, 0
    )


def test_openfootball_kickoff_time_carries_over(of_matches):
    # Second match of a slot has no time written; it inherits the slot's time.
    assert of_matches[1]["home_team"] == "Juventus FC"
    assert of_matches[1]["kickoff_local"] == "18:45"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("2-1 (1-0)", {"ft_home": 2, "ft_away": 1, "ht_home": 1, "ht_away": 0, "aet_home": None, "pen_home": None}),
        ("0-0", {"ft_home": 0, "ft_away": 0, "ht_home": None, "aet_home": None}),
        (
            "1-4 pen. 0-1 a.e.t. (0-1, 0-1)",
            {"ft_home": 0, "ft_away": 1, "ht_home": 0, "ht_away": 1, "aet_home": 0, "aet_away": 1, "pen_home": 1, "pen_away": 4},
        ),
    ],
)
def test_parse_score_variants(text, expected):
    parsed = openfootball.parse_score(text)
    assert {k: parsed[k] for k in expected} == expected


def test_parse_score_rejects_garbage():
    with pytest.raises(IngestionError):
        openfootball.parse_score("postponed")


def test_uefa_coefficients_table():
    clubs = uefa_coefficients.parse_seeding_table(
        (FIXTURES / "wikipedia_ucl_2024-25_seeding.wikitext").read_text(encoding="utf-8")
    )
    assert len(clubs) == 36
    assert Counter(c["pot"] for c in clubs) == {1: 9, 2: 9, 3: 9, 4: 9}
    by_name = {c["team_name"]: c for c in clubs}
    assert by_name["Real Madrid"]["coefficient"] == 136.0
    assert by_name["Real Madrid"]["seeding_note"] == "TH"
    assert by_name["Paris Saint-Germain"]["pot"] == 1
    assert by_name["Brest"]["coefficient"] == 13.366
    assert by_name["VfB Stuttgart"]["wiki_article"] == "VfB Stuttgart"
