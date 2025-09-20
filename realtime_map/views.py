# views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from datetime import timedelta
from django.db.models import Q
from django.contrib.auth.models import User
from .models import Location, MapMarker
from .serializers import (
    LocationSerializer, LocationCreateSerializer,
    MapMarkerSerializer, MapMarkerCreateSerializer
)

class LocationViewSet(viewsets.ModelViewSet):
    serializer_class = LocationSerializer
    # Sin autenticación requerida
    
    def get_queryset(self):
        # Obtener todas las ubicaciones (sin filtro de usuario)
        return Location.objects.all().order_by('-timestamp')
    
    def get_serializer_class(self):
        if self.action == 'create':
            return LocationCreateSerializer
        return LocationSerializer
    
    @action(detail=False, methods=['get'])
    def recent(self, request):
        """Obtener ubicaciones recientes (últimos 30 minutos)"""
        time_threshold = timezone.now() - timedelta(minutes=30)
        recent_locations = Location.objects.filter(
            timestamp__gte=time_threshold,
            is_active=True
        )
        serializer = self.get_serializer(recent_locations, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def live_users(self, request):
        """Obtener todos los usuarios activos en tiempo real"""
        
        # Ubicaciones de los últimos 10 minutos
        time_threshold = timezone.now() - timedelta(minutes=10)
        
        # Obtener la ubicación más reciente de cada usuario activo
        latest_locations = Location.objects.filter(
            timestamp__gte=time_threshold,
            is_active=True
        ).distinct('user').order_by('user', '-timestamp')
        
        serializer = LocationSerializer(latest_locations, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def update_location(self, request):
        """Actualizar ubicación - crear usuario anónimo si no existe"""
        # Crear o usar usuario por defecto
        username = request.data.get('username', 'anonymous')
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': username}
        )
        
        # Desactivar ubicaciones anteriores del usuario
        Location.objects.filter(
            user=user,
            is_active=True
        ).update(is_active=False)
        
        # Crear nueva ubicación
        serializer = LocationCreateSerializer(data=request.data)
        if serializer.is_valid():
            location = serializer.save(user=user)
            return Response(
                LocationSerializer(location).data,
                status=status.HTTP_201_CREATED
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class MapMarkerViewSet(viewsets.ModelViewSet):
    serializer_class = MapMarkerSerializer
    # Sin autenticación requerida
    
    def get_queryset(self):
        queryset = MapMarker.objects.filter(is_visible=True)
        
        # Filtros opcionales
        marker_type = self.request.query_params.get('type', None)
        if marker_type:
            queryset = queryset.filter(marker_type=marker_type)
        
        # Filtro por área geográfica (bounding box)
        ne_lat = self.request.query_params.get('ne_lat')
        ne_lng = self.request.query_params.get('ne_lng')
        sw_lat = self.request.query_params.get('sw_lat')
        sw_lng = self.request.query_params.get('sw_lng')
        
        if all([ne_lat, ne_lng, sw_lat, sw_lng]):
            queryset = queryset.filter(
                latitude__lte=ne_lat,
                latitude__gte=sw_lat,
                longitude__lte=ne_lng,
                longitude__gte=sw_lng
            )
        
        return queryset.order_by('-created_at')
    
    def get_serializer_class(self):
        if self.action == 'create':
            return MapMarkerCreateSerializer
        return MapMarkerSerializer
    
    @action(detail=False, methods=['get'])
    def my_markers(self, request):
        """Obtener marcadores por usuario específico"""
        username = request.query_params.get('username', 'anonymous')
        try:
            user = User.objects.get(username=username)
            markers = MapMarker.objects.filter(created_by=user)
            serializer = self.get_serializer(markers, many=True)
            return Response(serializer.data)
        except User.DoesNotExist:
            return Response([], status=status.HTTP_200_OK)
    
    def perform_create(self, serializer):
        """Crear marcador con usuario especificado o anónimo"""
        username = self.request.data.get('username', 'anonymous')
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': username}
        )
        serializer.save(created_by=user)
    
    def destroy(self, request, *args, **kwargs):
        """Permitir eliminar cualquier marcador (sin restricciones)"""
        return super().destroy(request, *args, **kwargs)
    

from django.shortcuts import render

def map_view(request):
    """Vista para servir el frontend del mapa"""
    return render(request, 'mapa.html')