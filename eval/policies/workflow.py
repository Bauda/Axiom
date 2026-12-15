"""Editorial state transitions and practice progress."""

from .model import Application, change, rule

review = Application(
    "workflow",
    "review",
    "An editorial queue has 0 revise, 1 endorse, 2 publish and 3 retract. Publication normally needs two endorsements on the latest revision. Codes 0 done, 1 frozen, 2 wrong draft, 3 already at endorsement limit, 4 more reviews needed.",
    "op:3 draft:5 internal:bool",
    "revision:5 votes:3 visible:bool",
    (
        rule("retract", "op == 3", 0, visible="False"),
        rule("frozen", "visible", 1),
        rule("replace_draft", "op == 0 and draft > revision", 0, revision="draft", votes="0"),
        rule("stale", "op == 0 or op == 3 or draft == 0 or draft != revision", 2),
        rule("enough", "op == 1 and votes == 3", 3),
        rule("endorse", "op == 1", 0, votes="votes + 1"),
        rule("pending", "votes < 2", 4),
        rule("publish", "True", 0, visible="True"),
    ),
    (
        change(
            "One endorsement is enough for internal publication. Public material must retain two.",
            "pending",
            "votes < (1 if internal else 2)",
            (0, 3, False),
            (1, 3, False),
            (2, 3, True),
        ),
        change(
            "Permit restarting review of an existing nonzero draft with the same revision. A revision request must clear earlier votes, just like a newer draft.",
            "replace_draft",
            "op == 0 and draft >= revision and draft > 0",
            (0, 2, False),
            (1, 2, False),
            (0, 2, True),
            (2, 2, True),
        ),
        change(
            "A retraction for an unpublished item is stale. Keep accepting a retraction of any visible item.",
            "retract",
            "op == 3 and visible",
            (3, 2, False),
        ),
        change(
            "Stop accepting endorsements after the second vote. Use the existing limit response.",
            "enough",
            "op == 1 and votes >= 2",
            (0, 1, False),
            (1, 1, True),
            (1, 1, True),
            (1, 1, False),
        ),
    ),
)


practice = Application(
    "workflow",
    "practice",
    "A practice module supports 0 attempt, 1 hint, 2 finish and 3 restart. Track the highest score and whether a hint was used. Codes 0 done, 1 already finished, 2 hint unavailable, 3 continue practicing.",
    "op:3 score:9 guided:bool",
    "best:9 hint:bool done:bool",
    (
        rule("begin", "op == 3", 0, best="0", hint="False", done="False"),
        rule("complete", "done", 1),
        rule("record_score", "op == 0", 0, best="max(score, best)"),
        rule("unavailable", "op == 1 and hint", 2),
        rule("show", "op == 1", 0, hint="True"),
        rule("practice_more", "best < 6", 3),
        rule("finish", "True", 0, done="True"),
    ),
    (
        change(
            "Require a best score of 8 to finish after using a hint. Otherwise keep the usual requirement.",
            "practice_more",
            "best < 6 or (hint and best < 8)",
            (0, 6, False),
            (1, 0, False),
            (2, 0, False),
        ),
        change(
            "In guided mode let learners reread a hint they already saw. Keep it marked as used.",
            "unavailable",
            "op == 1 and hint and not guided",
            (1, 0, True),
            (1, 0, True),
        ),
        change(
            "A finished learner cannot restart unless guided. Reply already finished in that case.",
            "begin",
            "op == 3 and (not done or guided)",
            (0, 7, True),
            (2, 0, True),
            (3, 0, False),
        ),
        change(
            "When guided, a hint request should restart the module and clear progress. It must do so even if already finished.",
            "begin",
            "op == 3 or (guided and op == 1)",
            (0, 5, False),
            (1, 0, True),
        ),
    ),
)
