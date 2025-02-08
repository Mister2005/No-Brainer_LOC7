from flask import Flask, request, jsonify
import requests
from datetime import datetime, timedelta
import json
import math
from collections import defaultdict
import pandas as pd
import osmnx as ox
import networkx as nx
import folium
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
import os
import logging
from dotenv import load_dotenv

# Add after imports
import os

# Create directory for route maps if it doesn't exist
STATIC_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'route_maps')
os.makedirs(STATIC_FOLDER, exist_ok=True)

# Add at top of file, after imports
class Constants:
    AVERAGE_URBAN_SPEED = 30  # km/h
    WEATHER_CACHE_DURATION = timedelta(hours=1)
    CACHE_LIMIT = 100
    ROUTE_SCORE_WEIGHTS = {
        'distance': 0.4,
        'priority': 0.3,
        'duration': 0.3
    }

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Add after imports
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Load environment variables
load_dotenv()

# Configuration
class Config:
    WEATHER_API_KEY = os.getenv('1f517453949779615799330eb9de60cd')
    if not WEATHER_API_KEY:
        raise ValueError("WEATHER_API_KEY environment variable is not set")
    SUPPORTED_CITIES = [
        "Mumbai", "Delhi", "Bangalore", "Hyderabad", 
        "Chennai", "Kolkata", "Pune", "Ahmedabad"
    ]
    # Cache OpenStreetMap data for supported cities
    CITY_GRAPHS = {}

class LocationService:
    def __init__(self):
        self.geolocator = Nominatim(user_agent="smart_route_logistics")
        self.location_cache = {}
    
    def get_coordinates(self, address):
        if address in self.location_cache:
            return self.location_cache[address]
        
        try:
            location = self.geolocator.geocode(f"{address}, India")
            if location:
                coords = (location.latitude, location.longitude)
                self.location_cache[address] = coords
                return coords
        except Exception as e:
            logger.error(f"Geocoding error for address {address}: {e}")
        return None

class DeliveryOptimizer:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DeliveryOptimizer, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self.weather_cache = {}
        self.traffic_patterns = self.load_traffic_patterns()
        self.location_service = LocationService()
        self.cache_limit = Constants.CACHE_LIMIT
        self._initialized = True
        
    def cleanup_cache(self):
        """Remove old cache entries if cache size exceeds limit"""
        if len(self.weather_cache) > self.cache_limit:
            # Remove oldest entries
            sorted_cache = sorted(self.weather_cache.items(), 
                                key=lambda x: x[1][0])
            self.weather_cache = dict(sorted_cache[-self.cache_limit:])
    
    def load_traffic_patterns(self):
        return {
            "morning_peak": {"start": "08:00", "end": "10:00", "factor": 1.5},
            "evening_peak": {"start": "17:00", "end": "19:00", "factor": 1.8},
            "normal": {"factor": 1.0}
        }
    
    def get_city_graph(self, city):
        if city not in Config.CITY_GRAPHS:
            try:
                # Download and cache the city's road network
                G = ox.graph_from_place(f"{city}, India", network_type='drive')
                Config.CITY_GRAPHS[city] = G
            except Exception as e:
                print(f"Error downloading city graph: {e}")
                return None
        return Config.CITY_GRAPHS[city]
    
    def get_weather_data(self, city):
        try:
            if city in self.weather_cache:
                cached_time, data = self.weather_cache[city]
                if datetime.now() - cached_time < Constants.WEATHER_CACHE_DURATION:
                    return data
            
            url = f"https://api.weatherapi.com/v1/current.json"
            params = {
                'key': Config.WEATHER_API_KEY,
                'q': city
            }
            response = requests.get(url, params=params, timeout=5)
            response.raise_for_status()
            
            data = response.json()
            self.weather_cache[city] = (datetime.now(), data)
            return data
        except requests.RequestException as e:
            logger.error(f"Weather API error for {city}: {e}")
            return None
    
    def get_route(self, origin_coords, dest_coords, city):
        G = self.get_city_graph(city)
        if not G:
            return None
        
        try:
            # Find nearest nodes in the graph
            origin_node = ox.distance.nearest_nodes(G, origin_coords[1], origin_coords[0])
            dest_node = ox.distance.nearest_nodes(G, dest_coords[1], dest_coords[0])
            
            # Calculate shortest path
            route = nx.shortest_path(G, origin_node, dest_node, weight='length')
            
            # Calculate distance and estimated duration
            distance = sum(ox.utils_graph.get_route_edge_attributes(G, route, 'length'))
            
            # Convert distance to kilometers
            distance_km = distance / 1000
            
            # Estimate duration (assuming average speed of 30 km/h in urban areas)
            duration_hours = distance_km / 30
            duration_minutes = duration_hours * 60
            
            return {
                'route': route,
                'distance': distance_km,
                'duration': duration_minutes,
                'geometry': ox.utils_graph.get_route_edge_attributes(G, route, 'geometry')
            }
        except Exception as e:
            print(f"Routing error: {e}")
            return None
    
    def create_route_map(self, route, city):
        G = self.get_city_graph(city)
        if not G or not route:
            return None
        
        try:
            # Create a map centered on the city
            route_map = ox.plot_route_folium(G, route['route'])
            
            # Save the map to HTML
            map_file = f"static/route_maps/{city}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            route_map.save(map_file)
            return map_file
        except Exception as e:
            print(f"Map creation error: {e}")
            return None

class DeliveryBatch:
    def __init__(self, deliveries):
        self.deliveries = deliveries
        self.optimizer = DeliveryOptimizer()
    
    def optimize_routes(self):
        area_groups = defaultdict(list)
        for delivery in self.deliveries:
            area_groups[delivery['area']].extend(delivery['packages'])
        
        optimized_routes = []
        for area, packages in area_groups.items():
            weather = self.optimizer.get_weather_data(area)
            sorted_packages = sorted(packages, 
                                  key=lambda x: (x['priority'], x['delivery_window']))
            route = self.create_area_route(sorted_packages, weather, area)
            optimized_routes.append(route)
        
        return optimized_routes
    
    def create_area_route(self, packages, weather, city):
        current_location = self.optimizer.location_service.get_coordinates("depot")
        route = {
            "packages": [],
            "total_distance": 0,
            "estimated_time": 0,
            "sequence": [],
            "map_url": None
        }
        
        remaining_packages = packages.copy()
        while remaining_packages:
            next_package = self.find_next_optimal_package(
                current_location, remaining_packages, weather, city
            )
            if next_package:
                route["packages"].append(next_package)
                route["sequence"].append(next_package['delivery_location'])
                
                dest_coords = self.optimizer.location_service.get_coordinates(
                    next_package['delivery_location']
                )
                if dest_coords:
                    route_data = self.optimizer.get_route(
                        current_location, dest_coords, city
                    )
                    if route_data:
                        route["total_distance"] += route_data['distance']
                        route["estimated_time"] += route_data['duration']
                        
                        # Create route map for visualization
                        map_url = self.optimizer.create_route_map(route_data, city)
                        if map_url:
                            route["map_url"] = map_url
                
                current_location = dest_coords
                remaining_packages.remove(next_package)
        
        return route
    
    def find_next_optimal_package(self, current_location, packages, weather, city):
        best_score = float('inf')
        best_package = None
        
        for package in packages:
            dest_coords = self.optimizer.location_service.get_coordinates(
                package['delivery_location']
            )
            if dest_coords:
                route_data = self.optimizer.get_route(
                    current_location, dest_coords, city
                )
                if route_data:
                    # Score based on distance, priority, and delivery window
                    score = (
                        route_data['distance'] * 0.4 +
                        (4 - package['priority']) * 0.3 +
                        route_data['duration'] * 0.3
                    )
                    
                    if score < best_score:
                        best_score = score
                        best_package = package
        
        return best_package

# Add decorators to routes
from marshmallow import Schema, fields, ValidationError

class PackageSchema(Schema):
    delivery_location = fields.Str(required=True)
    priority = fields.Int(required=True, validate=lambda x: 1 <= x <= 3)
    delivery_window = fields.Str(required=True)

class DeliverySchema(Schema):
    area = fields.Str(required=True)
    packages = fields.List(fields.Nested(PackageSchema), required=True)

@app.route('/optimize-delivery', methods=['POST'])
@limiter.limit("10 per minute")
def optimize_delivery():
    try:
        schema = DeliverySchema(many=True)
        data = schema.load(request.json.get('deliveries', []))
    except ValidationError as err:
        return jsonify({
            "status": "error",
            "message": "Validation error",
            "errors": err.messages
        }), 400

@app.route('/track-delivery/<delivery_id>', methods=['GET'])
def track_delivery(delivery_id):
    tracking_data = {
        "delivery_id": delivery_id,
        "status": "in_progress",
        "current_location": "18.5204° N, 73.8567° E",
        "estimated_arrival": "30 minutes",
        "current_weather": None
    }
    
    weather = DeliveryOptimizer().get_weather_data("Pune")
    if weather:
        tracking_data["current_weather"] = {
            "condition": weather['current']['condition']['text'],
            "temperature": weather['current']['temp_c']
        }
    
    return jsonify(tracking_data)

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    })

if __name__ == '__main__':
    app.run(debug=True)