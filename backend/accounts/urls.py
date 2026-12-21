from django.urls import path

from . import  views, wallet_views

urlpatterns = [
    path('login/', views.login),
    path('register/', views.register),
    path('logout/', views.logout),
    path('me/', views.me),
    path('wallet/nonce/', wallet_views.nonce),
    path('wallet/link/', wallet_views.link),
]
