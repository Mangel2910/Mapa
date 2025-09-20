# serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Location, MapMarker

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name']

class LocationSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = Location
        fields = ['id', 'user', 'latitude', 'longitude', 'accuracy', 'timestamp', 'is_active']
        read_only_fields = ['id', 'timestamp']
    
    def create(self, validated_data):
        # Ya no necesitamos el contexto de request
        return super().create(validated_data)

class LocationCreateSerializer(serializers.ModelSerializer):
    username = serializers.CharField(required=False, default='anonymous')
    
    class Meta:
        model = Location
        fields = ['latitude', 'longitude', 'accuracy', 'username']
    
    def create(self, validated_data):
        username = validated_data.pop('username', 'anonymous')
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': username}
        )
        validated_data['user'] = user
        return super().create(validated_data)

class MapMarkerSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    
    class Meta:
        model = MapMarker
        fields = [
            'id', 'title', 'description', 'latitude', 'longitude', 
            'marker_type', 'color', 'created_by', 'created_at', 
            'updated_at', 'is_visible'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        # Ya no necesitamos el contexto de request
        return super().create(validated_data)

class MapMarkerCreateSerializer(serializers.ModelSerializer):
    username = serializers.CharField(required=False, default='anonymous')
    
    class Meta:
        model = MapMarker
        fields = [
            'title', 'description', 'latitude', 'longitude', 
            'marker_type', 'color', 'is_visible', 'username'
        ]
    
    def create(self, validated_data):
        username = validated_data.pop('username', 'anonymous')
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'first_name': username}
        )
        validated_data['created_by'] = user
        return super().create(validated_data)