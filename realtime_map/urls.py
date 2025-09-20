from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'locations', views.LocationViewSet, basename='location')
router.register(r'markers', views.MapMarkerViewSet, basename='mapmarker')

urlpatterns = [
    path('api/', include(router.urls)),
]

