"""What Grafana shows, each piece a key of the permissions catalogue (Yamen, 2026-12-07: «أريد إلحاق محتويات Grafana ضمن
الاعدادات مدير النظام يقرر ما يظهره لكل دور أو حساب»).

Two kinds of keys, both cards of the catalogue page «grafana» (features/catalogue.py), so the permissions page shows
them under the idea GRAF and the administrator hides any of them for everyone, a role, a group, an account, or a
gouvernorat:

* ``grafana.board_<board>``: a dashboard (its tab in the frames of the platform);
* ``grafana.stat_<stat>``: a statistic, wherever a dashboard shows it.

Inside Grafana itself, every panel keeps only what ``ehimaya_grafana_allow{login, board, stat}`` allows the account
that looks at it (``${__user.login}``), and only the gouvernorats of ``ehimaya_grafana_scope{login, code}``: the loop
«statistics» (monitoring/statistics.py) publishes both from the catalogue every 30 seconds.
infra/grafana/build.py names the same statistics (tests/test_grafana.py keeps both lists equal).
"""

from dataclasses import dataclass
from typing import Literal

from app.core.security import Principal, Role

Names = tuple[str, str, str]  # ar, fr, en


@dataclass(frozen=True)
class Stat:
    key: str
    names: Names
    # Shown to the security administrator too (Yamen's approval, 2026-12-07, item E: services, accounts, sign-ins and
    # alerts only); everything else of the technical place is the system administrator's.
    security: bool = False


STATS: tuple[Stat, ...] = (
    # ---- the committees and the rooms (folder «ops»), every figure kept to the account's gouvernorats
    Stat(
        "crisis_level",
        ("مستوى الأزمة ومستوى التشغيل", "Niveau de crise et niveau opérationnel", "Crisis and operating level"),
    ),
    Stat("casualties", ("الحصيلة البشرية", "Bilan humain", "Human toll")),
    Stat("evacuation", ("الإجلاء والإيواء", "Évacuation et hébergement", "Evacuation and shelter")),
    Stat(
        "incidents", ("التدخلات الجارية حسب الصنف", "Interventions en cours par type", "Ongoing interventions by type")
    ),
    Stat("means", ("الوسائل المسخّرة والمتاحة", "Moyens engagés et disponibles", "Engaged and available means")),
    Stat("needs", ("الاحتياجات وطلبات الدعم", "Besoins et demandes de renfort", "Needs and backup requests")),
    Stat("decisions", ("القرارات وآجالها", "Décisions et délais", "Decisions and deadlines")),
    Stat("sitreps", ("تقارير الوضع", "Rapports de situation", "Situation reports")),
    Stat(
        "committee_directives",
        ("تعليمات اللجان غير المؤكَّدة", "Instructions des comités non accusées", "Unacknowledged committee directives"),
    ),
    Stat("volunteers", ("المتطوعون", "Bénévoles", "Volunteers")),
    Stat(
        "drownings",
        ("الغرق في الولايات الساحلية", "Noyades des gouvernorats côtiers", "Drownings in coastal gouvernorates"),
    ),
    Stat("weight", ("ترتيب الولايات حسب الثقل", "Classement des gouvernorats par charge", "Gouvernorates by load")),
    Stat("reports", ("البلاغات ونداءات الاستغاثة", "Signalements et SOS", "Reports and SOS")),
    Stat("response_time", ("زمن الاستجابة الأول", "Délai de première réponse", "First response time")),
    Stat("weather", ("حالة الطقس", "Météo", "Weather")),
    Stat("flagged", ("البلاغات المعلّمة للتحقق", "Signalements à vérifier", "Reports flagged for verification")),
    # ---- the system administrator's screen (folder «tech»)
    Stat("services", ("حالة الخدمات والأدوات", "État des services et outils", "Services and tools"), security=True),
    Stat("server", ("الخادم والحاويات", "Serveur et conteneurs", "Server and containers")),
    Stat("online", ("المتصلون الآن", "Connectés maintenant", "Connected now")),
    Stat("accounts", ("الحسابات", "Comptes", "Accounts"), security=True),
    Stat(
        "logins", ("الدخول الناجح والفاشل", "Connexions réussies et échouées", "Sign-ins and failures"), security=True
    ),
    Stat("loops", ("الحلقات الخلفية", "Boucles d'arrière-plan", "Background loops")),
    Stat("queues", ("الطوابير والإشعارات", "Files et notifications", "Queues and notifications")),
    Stat("backup", ("النسخ الاحتياطي", "Sauvegardes", "Backups")),
    Stat(
        "alerts",
        ("التنبيهات وأخطاء السجلات", "Alertes et erreurs des journaux", "Alerts and log errors"),
        security=True,
    ),
    Stat("streams", ("البث المباشر والكاميرات", "Flux en direct et caméras", "Live streams and cameras")),
    Stat("traffic", ("حركة الواجهة البرمجية", "Trafic de l'API", "API traffic")),
)
STAT_KEYS = tuple(s.key for s in STATS)
SECURITY_STATS = frozenset(s.key for s in STATS if s.security)


def stat_key(stat: str) -> str:
    # A feature key has two parts at most (access.feature_rule's check): «grafana.stat_<stat>».
    return f"grafana.stat_{stat}"


def board_key(uid: str) -> str:
    return f"grafana.board_{uid.removeprefix('ehimaya-').replace('-', '_')}"


Audience = Literal["tech", "rooms", "regional", "national"]


@dataclass(frozen=True)
class Board:
    uid: str
    names: tuple[str, str, str]  # ar, fr, en
    # Who it is for: tech (folder «tech», the technical place only), rooms (the rooms' board: the command screen and
    # the room's wall), regional and national (the committees' summaries, in the command screen by scope).
    audience: Audience = "tech"
    security: bool = False  # one of the security administrator's two boards

    @property
    def folder(self) -> str:
        return "tech" if self.audience == "tech" else "ops"


# The dashboards of infra/grafana/dashboards, in menu order (tests/test_grafana.py keeps both lists equal).
BOARDS: tuple[Board, ...] = (
    Board(
        "ehimaya-admin",
        ("شاشة مدير النظام", "Écran de l'administrateur système", "System administrator's screen"),
        security=True,
    ),
    Board(
        "ehimaya-intake", ("استقبال البلاغات ونداءات الاستغاثة", "Réception des signalements et SOS", "Reports and SOS")
    ),
    Board("ehimaya-api", ("الواجهة البرمجية والعامل", "API et worker", "API and worker")),
    Board("ehimaya-streams", ("البث المباشر", "Diffusion en direct", "Live streaming")),
    Board("ehimaya-identity", ("الهوية والدخول", "Identité et connexions", "Identity and sign-in"), security=True),
    Board("ehimaya-backup", ("النسخ الاحتياطي", "Sauvegardes", "Backups")),
    Board("ehimaya-host", ("الخادم والحاويات", "Serveur et conteneurs", "Server and containers")),
    Board(
        "ehimaya-operations",
        (
            "العمليات: البلاغات والتدخلات",
            "Opérations : signalements et interventions",
            "Operations: reports and interventions",
        ),
        "rooms",
    ),
    Board(
        "ehimaya-committee-regional",
        ("حوصلة اللجنة الجهوية", "Synthèse du comité régional", "Regional committee summary"),
        "regional",
    ),
    Board(
        "ehimaya-committee-national",
        ("حوصلة اللجنة الوطنية", "Synthèse du comité national", "National committee summary"),
        "national",
    ),
)


def confined(principal: Principal) -> bool:
    """The security administrator without the system administrator's role: the boards and statistics marked
    ``security`` only (item E of the approved proposal)."""
    return Role.SECURITY_ADMIN in principal.roles and Role.SYSADMIN not in principal.roles


def boards_for(principal: Principal) -> tuple[Board, ...]:
    return tuple(b for b in BOARDS if b.security) if confined(principal) else BOARDS


def stats_for(principal: Principal) -> tuple[str, ...]:
    return tuple(k for k in STAT_KEYS if k in SECURITY_STATS) if confined(principal) else STAT_KEYS
