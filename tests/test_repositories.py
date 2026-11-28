from datetime import datetime, timedelta

from review_platform.models import (STATUS_ON_MODERATION, STATUS_PUBLISHED, Moderation, Review)


def make(world, rating=3, status=STATUS_ON_MODERATION, ago=0, obj="shop"):
    return Review(text="Текст", rating=rating, status=status, userId=world["client"].id,
                  objectId=world[obj].id, date=datetime.now() - timedelta(minutes=ago))


def test_save_assigns_id_and_finds_review(world):
    repo = world["app"].reviewRepository
    review = repo.save(make(world))
    assert review.id
    assert repo.findById(review.id).text == "Текст"
    assert repo.findById(9999) is None


def test_find_by_user_object_and_status(world):
    repo = world["app"].reviewRepository
    older = repo.save(make(world, ago=10))
    newer = repo.save(make(world, status=STATUS_PUBLISHED, obj="cafe", ago=1))
    assert [r.id for r in repo.findByUser(world["client"].id)] == [newer.id, older.id]
    assert [r.id for r in repo.findByObject(world["cafe"].id)] == [newer.id]
    assert [r.id for r in repo.findByStatus(STATUS_ON_MODERATION)] == [older.id]


def test_pending_reviews_are_oldest_first(world):
    repo = world["app"].reviewRepository
    late = repo.save(make(world, ago=1))
    early = repo.save(make(world, ago=30))
    assert [r.id for r in repo.findByStatus(STATUS_ON_MODERATION)] == [early.id, late.id]


def test_update_and_moderation_are_persisted(world):
    repo = world["app"].reviewRepository
    review = repo.save(make(world))
    review.status = STATUS_PUBLISHED
    review.moderation = Moderation(decision="Одобрено", reason=None, date=datetime.now(),
                                   moderatorId=world["moder"].id)
    repo.save(review)
    loaded = repo.findById(review.id)
    assert loaded.status == STATUS_PUBLISHED
    assert loaded.moderation.decision == "Одобрено"
