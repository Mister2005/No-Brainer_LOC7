import requests
import time
import sys
import numpy as np
import pandas as pd
import logging
import networkx as nx
from datetime import datetime, timedelta
from requests.adapters import HTTPAdapter, Retry
import folium
import polyline
import webbrowser

# --- Configuration ---
# Using OpenStreetMap / Nominatim for geocoding/autosuggest and OpenWeatherMap for weather.
# OSRM (free and open-source) is used for routing.
OPENWEATHER_API_KEY = "1f517453949779615799330eb9de60cd"

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Set up a requests Session with retry strategy
session = requests.Session()
retries = Retry(total=3, backoff_factor=0.5, status_forcelist=[500, 502, 503, 504])
adapter = HTTPAdapter(max_retries=retries)
session.mount("http://", adapter)
session.mount("https://", adapter)

def get_current_location():
    """
    Obtains the current location.
    On desktop (VSCode) uses IP-based geolocation via geocoder.
    If that fails, prompts for manual "lat,lon" input.
    """
    try:
        import geocoder
        g = geocoder.ip('me')
        if g.latlng and (g.latlng[0] != 0 and g.latlng[1] != 0):
            logging.info(f"IP-based location detected: {g.latlng[0]}, {g.latlng[1]}")
            return g.latlng[0], g.latlng[1]
    except Exception as e:
        logging.warning(f"IP-based geolocation failed: {e}")
    user_input = input("Enter your current location (lat,lon): ")
    try:
        lat, lon = user_input.split(',')
        lat = float(lat.strip())
        lon = float(lon.strip())
        logging.info(f"User provided location: {lat}, {lon}")
        return lat, lon
    except Exception as ex:
        logging.error("Invalid input for location. Exiting.")
        raise Exception("Location detection failed")

def nominatim_autosuggest(query, lat, lng):
    """
    Uses the Nominatim search API to simulate an autosuggest.
    Returns a list of suggestions with keys "placeName", "address", "latitude", and "longitude".
    """
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": query,
        "format": "json",
        "addressdetails": 1,
        "limit": 5,
        "viewbox": f"{lng-0.1},{lat+0.1},{lng+0.1},{lat-0.1}",
        "bounded": 1
    }
    headers = {"User-Agent": "YourAppName/1.0 (your.email@example.com)"}
    try:
        response = session.get(url, params=params, headers=headers)
        response.raise_for_status()
        results = response.json()
        suggestions = []
        for res in results:
            suggestion = {
                "placeName": res.get("display_name", ""),
                "address": res.get("address", {}),
                "latitude": float(res["lat"]),
                "longitude": float(res["lon"])
            }
            suggestions.append(suggestion)
        return suggestions
    except Exception as e:
        logging.error(f"Error in Nominatim autosuggest: {e}")
        return []

def geocode_address(query):
    """
    Uses Nominatim to geocode an address.
    Returns a tuple (latitude, longitude) if successful.
    """
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": query, "format": "json", "limit": 1}
    headers = {"User-Agent": "YourAppName/1.0 (your.email@example.com)"}
    try:
        response = session.get(url, params=params, headers=headers)
        response.raise_for_status()
        results = response.json()
        if results:
            lat = results[0]["lat"]
            lon = results[0]["lon"]
            return float(lat), float(lon)
        else:
            logging.error("Nominatim geocode: No results found.")
            return None, None
    except Exception as e:
        logging.error(f"Nominatim geocode error: {e}")
        return None, None

def fetch_current_weather(lat, lng):
    """
    Retrieves current weather data from OpenWeatherMap for the given coordinates.
    """
    url = "http://api.openweathermap.org/data/2.5/weather"
    params = {"lat": lat, "lon": lng, "appid": OPENWEATHER_API_KEY, "units": "metric"}
    try:
        response = session.get(url, params=params)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logging.error(f"Error fetching current weather: {e}")
        return {}

def fetch_route_osrm(origin, destination):
    """
    Uses the OSRM public demo server to compute a driving route.
    OSRM expects coordinates in the order: longitude,latitude.
    Returns a tuple (duration in seconds, list of (lat,lon) route points).
    """
    # OSRM endpoint requires lon,lat ; hence reverse the order.
    orig = f"{origin[1]},{origin[0]}"
    dest = f"{destination[1]},{destination[0]}"
    url = f"http://router.project-osrm.org/route/v1/driving/{orig};{dest}"
    params = {
        "overview": "full",
        "geometries": "polyline"
    }
    try:
        response = session.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        if data.get("routes"):
            route = data["routes"][0]
            duration = route["duration"]  # in seconds
            geometry = route["geometry"]
            # Decode the polyline into a list of (lat, lon)
            route_points = polyline.decode(geometry)
            return duration, route_points
        else:
            logging.error("OSRM: No routes found.")
            return None, []
    except Exception as e:
        logging.error(f"Error fetching route from OSRM: {e}")
        return None, []

class DataIntegrator:
    def integrate_data(self, traffic_data, weather_data, gps_data):
        return {
            "timestamp": datetime.now().isoformat(),
            "gps": gps_data,
            "traffic": traffic_data,
            "weather": weather_data
        }

class RouteOptimizer:
    def __init__(self):
        self.graph = nx.DiGraph()

    def build_graph(self, nodes, edges):
        self.graph.add_nodes_from(nodes)
        for edge in edges:
            self.graph.add_edge(edge["from"], edge["to"], weight=edge["weight"])

    def update_edge_weights(self, factor):
        for u, v, data in self.graph.edges(data=True):
            data["weight"] *= (1 + factor)

    def get_optimal_route(self, source, destination):
        return nx.dijkstra_path(self.graph, source, destination, weight="weight")

def select_destination(current_lat, current_lng):
    """
    Handles destination selection using Nominatim autosuggest.
    If no suggestions are returned, falls back to direct geocoding.
    """
    dest_query = input("Enter destination query: ")
    suggestions = nominatim_autosuggest(dest_query, current_lat, current_lng)
    if suggestions:
        logging.info("Destination Suggestions:")
        for i, sug in enumerate(suggestions):
            name = sug.get("placeName", "Unknown")
            logging.info(f"{i + 1}: {name}")
        choice = input("Select suggestion number (or press Enter to use the first result): ")
        if choice.isdigit() and 1 <= int(choice) <= len(suggestions):
            selected = suggestions[int(choice) - 1]
            dest_lat = selected.get("latitude")
            dest_lng = selected.get("longitude")
            logging.info(f"Selected Destination: {selected['placeName']}")
            return (dest_lat, dest_lng)
        else:
            selected = suggestions[0]
            dest_lat = selected.get("latitude")
            dest_lng = selected.get("longitude")
            logging.info(f"No valid selection made. Defaulting to first suggestion: {selected['placeName']}")
            return (dest_lat, dest_lng)
    else:
        logging.info("Autosuggest returned no results. Falling back to direct geocoding...")
        dest_lat, dest_lng = geocode_address(dest_query)
        if dest_lat is None or dest_lng is None:
            logging.error("Geocoding failed. Exiting.")
            raise Exception("Geocoding failed")
        logging.info(f"Geocoded Destination: ({dest_lat}, {dest_lng})")
        return (dest_lat, dest_lng)

def display_route_map(origin, destination, route_points):
    """
    Creates an interactive map displaying the optimal route using Folium.
    """
    try:
        # Center the map between origin and destination.
        mid_lat = (origin[0] + destination[0]) / 2
        mid_lng = (origin[1] + destination[1]) / 2
        m = folium.Map(location=[mid_lat, mid_lng], zoom_start=13)
        # Add route polyline
        folium.PolyLine(route_points, color='blue', weight=5, opacity=0.8).add_to(m)
        # Add markers for source and destination
        folium.Marker(location=origin, popup='Source', icon=folium.Icon(color='green')).add_to(m)
        folium.Marker(location=destination, popup='Destination', icon=folium.Icon(color='red')).add_to(m)
        # Save and display the map
        map_filename = 'optimal_route.html'
        m.save(map_filename)
        logging.info(f"Route map saved as {map_filename}. Opening in the browser...")
        webbrowser.open(map_filename)
    except Exception as e:
        logging.error(f"Error displaying route map: {e}")

def main():
    # Step 1: Get current location and weather data
    current_lat, current_lng = get_current_location()
    logging.info(f"Current Location: {current_lat}, {current_lng}")
    
    current_weather = fetch_current_weather(current_lat, current_lng)
    if current_weather:
        current_temp = current_weather.get("main", {}).get("temp", "N/A")
        current_humidity = current_weather.get("main", {}).get("humidity", "N/A")
        logging.info(f"Current Weather: {current_temp} °C, {current_humidity}% humidity")
    else:
        logging.error("Failed to fetch current weather.")
        current_temp, current_humidity = None, None

    # Step 2: Destination selection
    try:
        destination = select_destination(current_lat, current_lng)
    except Exception as e:
        logging.error(e)
        sys.exit(0)
    
    # Step 3: Fetch route using OSRM (free and open)
    route_duration, route_points = fetch_route_osrm((current_lat, current_lng), destination)
    if route_duration is not None:
        logging.info(f"Route Duration: {route_duration} seconds")
    else:
        logging.error("Failed to compute route duration using OSRM.")
    
    # Step 4: (Optional) Build a simple network and compute a route with networkx
    optimizer = RouteOptimizer()
    nodes = ["Current", "Destination"]
    edges = [
        {"from": "Current", "to": "Destination", "weight": route_duration if route_duration else 30}
    ]
    optimizer.build_graph(nodes, edges)
    optimal_route = optimizer.get_optimal_route("Current", "Destination")
    logging.info(f"Optimal Route (node sequence): {optimal_route}")
    
    # Step 5: Integrate and display data
    gps_data = {"latitude": current_lat, "longitude": current_lng}
    integrator = DataIntegrator()
    integrated_data = integrator.integrate_data(traffic_data={"route_duration": route_duration}, weather_data=current_weather, gps_data=gps_data)
    logging.info(f"Integrated Data Record: {integrated_data}")
    
    logging.info("Route Summary:")
    logging.info(f"Start at: {current_lat}, {current_lng}")
    logging.info(f"Destination Coordinates: {destination}")

    # Step 6: Display the optimal route on a map using OSRM route geometry
    if route_points:
        display_route_map((current_lat, current_lng), destination, route_points)
    else:
        logging.error("No route points available for display.")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logging.error(f"Program terminated: {e}")
        sys.exit(1)