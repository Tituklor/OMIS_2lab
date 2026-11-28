from review_platform.models import (STATUS_ON_MODERATION, STATUS_PUBLISHED, STATUS_REJECTED)


def submit(w, rating=4, text="Хорошее обслуживание", obj="shop"):
    ok = w["app"].reviewController.submitReview(w["client"].id, w[obj].id, text, rating)
    assert ok
    return w["app"].reviewService.getPendingReviews()[-1]


def test_submit_review_goes_to_moderation(world):
    review = submit(world)
    assert review.status == STATUS_ON_MODERATION
    assert world["app"].reviewService.getReviewsByUser(world["client"].id)[0].id == review.id
    assert (world["client"].id, "Ваш отзыв отправлен на модерацию") in \
        world["app"].notificationService.sent


def test_invalid_review_is_not_accepted(world):
    controller = world["app"].reviewController
    assert not controller.submitReview(world["client"].id, world["shop"].id, "текст", 6)
    assert not controller.submitReview(world["client"].id, world["shop"].id, "текст", 0)
    assert not controller.submitReview(world["client"].id, world["shop"].id, "   ", 3)
    assert world["app"].reviewService.getPendingReviews() == []


def test_approve_publishes_and_updates_rating(world):
    app = world["app"]
    first, second = submit(world, 5), submit(world, 4)
    assert app.moderationService.approveReview(first.id, world["moder"].id)
    assert app.moderationService.approveReview(second.id, world["moder"].id)
    assert app.reviewService.getReview(first.id).status == STATUS_PUBLISHED
    data = {a.objectId: a for a in app.analyticsService.getDashboardData()}
    assert data[world["shop"].id].avgRating == 4.5
    assert data[world["shop"].id].reviewCount == 2
    stats = app.analyticsService.getOverallStats()
    assert stats["total"] == 2 and stats["pending"] == 0 and stats["positive"] == 2
    assert (world["client"].id, "Ваш отзыв опубликован") in app.notificationService.sent


def test_review_cannot_be_approved_twice(world):
    review = submit(world)
    assert world["app"].moderationService.approveReview(review.id, world["moder"].id)
    assert not world["app"].moderationService.approveReview(review.id, world["moder"].id)


def test_reject_requires_reason_and_notifies_author(world):
    app = world["app"]
    review = submit(world, 2, "Заказ доставили с опозданием.")
    assert not app.moderationService.rejectReview(review.id, world["moder"].id, "  ")
    assert app.moderationService.rejectReview(review.id, world["moder"].id, "спам")
    saved = app.reviewService.getReview(review.id)
    assert saved.status == STATUS_REJECTED
    assert saved.moderation.reason == "спам"
    assert any("спам" in message for _, message in app.notificationService.sent)
    assert app.reviewService.getPendingReviews() == []
    assert app.analyticsService.getOverallStats()["total"] == 0


def test_statistics_split_by_rating(world):
    app = world["app"]
    for rating in (5, 3, 1):
        review = submit(world, rating)
        app.moderationService.approveReview(review.id, world["moder"].id)
    stats = app.analyticsService.getOverallStats()
    assert (stats["positive"], stats["neutral"], stats["negative"]) == (1, 1, 1)
    assert round(stats["avgRating"], 1) == 3.0
