from src.rating_systems.multielo import MultiEloRS


def test_calc_ratings_basic_ordering():
    rs = MultiEloRS()
    scores = {"@a": 2, "@b": 1, "@c": 0}
    old = {"@a": 1500.0, "@b": 1500.0, "@c": 1500.0}

    new_ratings = rs.calc_ratings(scores, old)

    # winner should gain most, loser lose most
    assert new_ratings["@a"] > new_ratings["@b"] > new_ratings["@c"]


def test_calc_ratings_defaults_for_new_users():
    rs = MultiEloRS()
    scores = {"@a": 1, "@b": 0}
    old = {"@a": 1520.0}
    new_ratings = rs.calc_ratings(scores, old)

    assert "@b" in new_ratings
    # Ensure numbers are floats
    assert isinstance(new_ratings["@a"], float)
    assert isinstance(new_ratings["@b"], float)
