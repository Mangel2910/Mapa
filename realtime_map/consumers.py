# consumers.py - Para WebSockets en tiempo real
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from .models import Location, MapMarker
from .serializers import LocationSerializer, MapMarkerSerializer

class MapConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_group_name = 'map_updates'
        
        # Unirse al grupo del mapa (sin verificar autenticación)
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Enviar ubicaciones iniciales
        await self.send_initial_data()

    async def disconnect(self, close_code):
        # Salir del grupo del mapa
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        message_type = text_data_json.get('type')

        if message_type == 'location_update':
            await self.handle_location_update(text_data_json)
        elif message_type == 'marker_create':
            await self.handle_marker_create(text_data_json)
        elif message_type == 'get_live_users':
            await self.send_live_users()

    async def handle_location_update(self, data):
        """Manejar actualización de ubicación"""
        username = data.get('username', 'anonymous')
        latitude = data.get('latitude')
        longitude = data.get('longitude')
        accuracy = data.get('accuracy')

        if latitude and longitude:
            # Crear nueva ubicación
            location = await self.create_location(
                username, latitude, longitude, accuracy
            )
            
            # Enviar actualización a todos en el grupo
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'location_broadcast',
                    'location': {
                        'id': str(location.id),
                        'user': {
                            'id': location.user.id,
                            'username': location.user.username
                        },
                        'latitude': float(location.latitude),
                        'longitude': float(location.longitude),
                        'accuracy': location.accuracy,
                        'timestamp': location.timestamp.isoformat(),
                        'is_active': location.is_active
                    }
                }
            )

    async def handle_marker_create(self, data):
        """Manejar creación de marcador"""
        username = data.get('username', 'anonymous')
        
        marker = await self.create_marker(
            username=username,
            title=data.get('title'),
            description=data.get('description', ''),
            latitude=data.get('latitude'),
            longitude=data.get('longitude'),
            marker_type=data.get('marker_type', 'custom'),
            color=data.get('color', '#FF0000')
        )
        
        # Enviar nuevo marcador a todos en el grupo
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'marker_broadcast',
                'marker': {
                    'id': str(marker.id),
                    'title': marker.title,
                    'description': marker.description,
                    'latitude': float(marker.latitude),
                    'longitude': float(marker.longitude),
                    'marker_type': marker.marker_type,
                    'color': marker.color,
                    'created_by': {
                        'id': marker.created_by.id,
                        'username': marker.created_by.username
                    },
                    'created_at': marker.created_at.isoformat(),
                    'is_visible': marker.is_visible
                }
            }
        )

    async def location_broadcast(self, event):
        """Enviar actualización de ubicación a WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'location_update',
            'location': event['location']
        }))

    async def marker_broadcast(self, event):
        """Enviar nuevo marcador a WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'marker_created',
            'marker': event['marker']
        }))

    async def send_initial_data(self):
        """Enviar datos iniciales al conectar"""
        # Enviar ubicaciones recientes
        locations = await self.get_recent_locations()
        await self.send(text_data=json.dumps({
            'type': 'initial_locations',
            'locations': locations
        }))
        
        # Enviar marcadores
        markers = await self.get_visible_markers()
        await self.send(text_data=json.dumps({
            'type': 'initial_markers',
            'markers': markers
        }))

    async def send_live_users(self):
        """Enviar usuarios en línea"""
        locations = await self.get_live_users()
        await self.send(text_data=json.dumps({
            'type': 'live_users',
            'users': locations
        }))

    @database_sync_to_async
    def create_location(self, username, latitude, longitude, accuracy):
        """Crear nueva ubicación en la base de datos"""
        from django.contrib.auth.models import User
        
        # Crear o obtener usuario
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': username}
        )
        
        # Desactivar ubicaciones anteriores
        Location.objects.filter(user=user, is_active=True).update(is_active=False)
        
        # Crear nueva ubicación
        return Location.objects.create(
            user=user,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            is_active=True
        )

    @database_sync_to_async
    def create_marker(self, username, title, description, latitude, longitude, marker_type, color):
        """Crear nuevo marcador en la base de datos"""
        from django.contrib.auth.models import User
        
        # Crear o obtener usuario
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': username}
        )
        
        return MapMarker.objects.create(
            created_by=user,
            title=title,
            description=description,
            latitude=latitude,
            longitude=longitude,
            marker_type=marker_type,
            color=color,
            is_visible=True
        )

    @database_sync_to_async
    def get_recent_locations(self):
        """Obtener ubicaciones recientes"""
        from django.utils import timezone
        from datetime import timedelta
        
        time_threshold = timezone.now() - timedelta(minutes=30)
        locations = Location.objects.filter(
            timestamp__gte=time_threshold,
            is_active=True
        ).select_related('user')
        
        return [
            LocationSerializer(location).data
            for location in locations
        ]

    @database_sync_to_async
    def get_visible_markers(self):
        """Obtener marcadores visibles"""
        markers = MapMarker.objects.filter(
            is_visible=True
        ).select_related('created_by')
        
        return [
            MapMarkerSerializer(marker).data
            for marker in markers
        ]

    @database_sync_to_async
    def get_live_users(self):
        """Obtener usuarios en línea"""
        from django.utils import timezone
        from datetime import timedelta
        
        time_threshold = timezone.now() - timedelta(minutes=10)
        locations = Location.objects.filter(
            timestamp__gte=time_threshold,
            is_active=True
        ).distinct('user').order_by('user', '-timestamp').select_related('user')
        
        return [
            LocationSerializer(location).data
            for location in locations
        ]


# routing.py - Configuración de rutas WebSocket
from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/map/$', consumers.MapConsumer.as_asgi()),
]
