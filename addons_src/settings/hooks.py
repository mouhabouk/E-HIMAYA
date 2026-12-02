"""After install or update: the catalogue of thresholds from the systems installed."""

from ehimaya.env import SYSTEM, Env


def post_install(P, c):
    P.modules["settings"].sync(Env(P, c, SYSTEM))
