from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),                                  # Э1
    path("register/", views.register_view, name="register"),                         # Э2
    path("password/recovery/", views.password_recovery_view, name="password_recovery"),  # Э3
    path("password/sent/", views.password_sent_view, name="password_sent"),          # Э4
    path("password/new/<str:token>/", views.password_new_view, name="password_new"),  # Э5
    path("password/changed/", views.password_changed_view, name="password_changed"),  # Э6
    path("", views.main_view, name="main"),                                          # Э7
    path("report/", views.report_view, name="report"),                               # Э8
    path("reviews/new/", views.review_new_view, name="review_new"),                  # Э9
    path("reviews/sent/<int:review_id>/", views.review_sent_view, name="review_sent"),  # Э10
    path("reviews/my/", views.my_reviews_view, name="my_reviews"),                   # Э11
    path("reviews/my/open/", views.my_review_open_view, name="my_review_open"),
    path("reviews/my/<int:review_id>/", views.my_review_card_view, name="my_review_card"),  # Э12
    path("moderation/", views.moderation_view, name="moderation"),                   # Э13
    path("moderation/open/", views.moderation_open_view, name="moderation_open"),
    path("moderation/published/", views.moderation_published_view, name="moderation_published"),  # Э15
    path("moderation/rejected/<int:review_id>/", views.moderation_rejected_view,
         name="moderation_rejected"),                                                # Э16
    path("moderation/<int:review_id>/", views.moderation_check_view, name="moderation_check"),  # Э14
    path("logout/", views.logout_view, name="logout"),
]
