from datetime import UTC, datetime, timedelta

import pytest

from api.models.event import Event
from api.services.discovery_service import list_topics_with_counts


def _event(slug, topics, **overrides):
    now = datetime.now(UTC)
    return Event(
        slug=slug,
        title=slug,
        canonical_url=f"https://example.org/{slug}",
        start_at=now + timedelta(days=1),
        published_at=overrides.pop("published_at", now),
        topics_json=topics,
        **overrides,
    )


async def test_topic_counts_keep_only_nonblank_strings_and_count_repeats(db_session):
    topics = [" AI ", "AI", "\tAI\n", "7", 7, True, " ", "\t", None, ["AI"], {"tag": "AI"}]
    db_session.add(_event("mixed", topics))
    await db_session.flush()

    assert await list_topics_with_counts(db_session) == [("AI", 3), ("7", 1)]


@pytest.mark.parametrize("hidden", ["draft", "cancelled", "expired"])
async def test_topic_counts_apply_visibility_before_ranking_and_limiting(db_session, hidden):
    flags = {
        "draft": {"published_at": None},
        "cancelled": {"is_cancelled": True},
        "expired": {"expires_at": datetime.now(UTC) - timedelta(minutes=1)},
    }
    db_session.add_all(
        [
            _event("first", ["Zebra", "apple", "Python"]),
            _event("second", [" Python ", "python"]),
            _event(hidden, ["Hidden", "Hidden", "Hidden"], **flags[hidden]),
        ]
    )
    await db_session.flush()

    expected = [("Python", 2), ("apple", 1), ("python", 1), ("Zebra", 1)]
    assert await list_topics_with_counts(db_session) == expected
    assert await list_topics_with_counts(db_session, limit=2) == expected[:2]
