from django.shortcuts import render

# Create your views here.
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from .models import ContactMessage

@api_view(['POST'])
@permission_classes([AllowAny])
def contact_submit(request):
    name = request.data.get('name', '').strip()
    email = request.data.get('email', '').strip()
    subject = request.data.get('subject', '').strip()
    message = request.data.get('message', '').strip()

    # Basic server-side validation
    if not name or not email or not message:
        return Response(
            {'error': 'Name, email, and message are required.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Save to SQLite/PostgreSQL Database
    ContactMessage.objects.create(
        name=name,
        email=email,
        subject=subject,
        message=message
    )

    return Response({
        'ok': True,
        'message': 'Thank you! Your message has been received.'
    }, status=status.HTTP_201_CREATED)