"""Контроллер ReviewController («control»)."""
from datetime import datetime

from .models import STATUS_DRAFT, Review
from .services import ReviewService


class ReviewController:
    def __init__(self, reviewService: ReviewService) -> None:
        self.reviewService = reviewService

    def submitReview(self, userId: int, objectId: int, text: str, rating: int) -> bool:
        if not text.strip() or not 1 <= rating <= 5:
            return False
        review = Review(text=text.strip(), rating=rating, status=STATUS_DRAFT,
                        date=datetime.now(), userId=userId, objectId=objectId)
        return self.reviewService.submitReview(review)
