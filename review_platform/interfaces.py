"""Интерфейсы («interface»)."""
from abc import ABC, abstractmethod
from typing import Optional

from .models import Review, User


class IAuthService(ABC):
    @abstractmethod
    def login(self, email: str, password: str) -> Optional[User]: ...

    @abstractmethod
    def register(self, name: str, email: str, password: str) -> bool: ...


class IReviewRepository(ABC):
    @abstractmethod
    def save(self, review: Review) -> Review: ...

    @abstractmethod
    def findById(self, id: int) -> Optional[Review]: ...

    @abstractmethod
    def findByUser(self, userId: int) -> list[Review]: ...

    @abstractmethod
    def findByObject(self, objectId: int) -> list[Review]: ...

    @abstractmethod
    def findByStatus(self, status: str) -> list[Review]: ...


class IReviewApprovedListener(ABC):
    @abstractmethod
    def onReviewApproved(self, review: Review) -> None: ...


class INotificationService(ABC):
    @abstractmethod
    def sendNotification(self, userId: int, message: str) -> None: ...

    @abstractmethod
    def notifyModerators(self, review: Review) -> None: ...
