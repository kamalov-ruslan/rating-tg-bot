from src.main import parse_scores


def test_parse_scores_empty():
    assert parse_scores(None) == {}
    assert parse_scores([]) == {}


def test_parse_scores_pairs():
    args = ["@u1", "10", "@u2", "15.5"]
    result = parse_scores(args)
    assert result == {"@u1": 10.0, "@u2": 15.5}
