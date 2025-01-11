import dataclasses
import numpy as np

from multielo import MultiElo


@dataclasses.dataclass
class User:
    user_id: str
    score: float
    old_rating: float


class MultiEloRS:
    def __init__(self) -> None:
        self.DEFAULT_RATING = 1500
        self.elo = MultiElo(score_function_base=1.5)

    def calc_ratings(self, scores: dict, old_ratings: dict) -> dict:
        users = [
            User(user_id, score, old_ratings.get(user_id, self.DEFAULT_RATING))
            for (user_id, score) in scores.items()
        ]

        users.sort(key=lambda user: user.score, reverse=True)

        result_order = [0]
        for index in range(1, len(users)):
            if np.allclose([users[index].score], [users[index-1].score]):
                result_order.append(result_order[index-1])
            else:
                result_order.append(result_order[index-1] + 1)

        new_ratings = self.elo.get_new_ratings(
            initial_ratings=np.array([user.old_rating for user in users]),
            result_order=result_order
        )
        return {user.user_id: float(new_rating) for user, new_rating in zip(users, new_ratings)}
