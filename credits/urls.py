from django.urls import path
from . import views

urlpatterns = [
    # ... your existing credit URLs ...
    path('contact/', views.contact_submit, name='contact_submit'),
]