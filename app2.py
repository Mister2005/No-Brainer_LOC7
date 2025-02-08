import requests
from datetime import datetime
import json

class MapplsConfig:
    def __init__(self):
        # Your Mappls API credentials
        self.client_id = "96dHZVzsAus_w0FQq1yQBGdt1a9DJoTVnqDLx2KIEs-njNE0IFgWzANl1n3zYE06Olx3TMR3YRtg3-B0lFpqzw=="
        self.client_secret = "lrFxI-iSEg9k7UHXRgaWaADk1Krw9_-DCIgAuGGNY8tngfJnlDQkNiC30V7gn1Ggk7MU1w0-15DVmQm5QGnw5h37J5MXOBez"
        self.grant_type = "client_credentials"
        self.access_token = None
        self.token_expiry = None

class MapplsRouting:
    def __init__(self):
        self.config = MapplsConfig()
        self.base_url = "https://apis.mappls.com/advancedmaps/v1"
    
    def get_access_token(self):
        """Get OAuth access token from Mappls"""
        url = "https://outpost.mappls.com/api/security/oauth/token"
        
        payload = {
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
            "grant_type": self.config.grant_type
        }
        
        try:
            response = requests.post(url, data=payload)
            if response.status_code == 200:
                data = response.json()
                self.config.access_token = data["access_token"]
                return True
            return False
        except Exception as e:
            print(f"Error getting access token: {e}")
            return False

    def get_route(self, source, destination):
        """
        Get route with traffic details
        source and destination should be in format: "latitude,longitude"
        """
        if not self.config.access_token and not self.get_access_token():
            return {"error": "Failed to get access token"}

        # Construct the routing URL with traffic
        url = f"{self.base_url}/{self.config.client_id}/route_traffic_adv/driving/{source};{destination}"
        
        headers = {
            "Authorization": f"Bearer {self.config.access_token}"
        }
        
        params = {
            "geometries": "polyline",
            "overview": "full",
            "steps": "true",
            "exclude": "toll",  # Optional: exclude toll roads
            "rtype": "1",  # Get detailed route information
            "region": "IND"  # Specify region as India
        }
        
        try:
            response = requests.get(url, headers=headers, params=params)
            if response.status_code == 200:
                return self.process_route_response(response.json())
            return {"error": f"Route API error: {response.status_code}"}
        except Exception as e:
            return {"error": f"Route request failed: {e}"}

    def process_route_response(self, route_data):
        """Process and format the route response"""
        if not route_data or "routes" not in route_data:
            return {"error": "Invalid route data"}

        route = route_data["routes"][0]
        
        processed_data = {
            "distance": {
                "value": route.get("distance", 0),  # in meters
                "text": f"{route.get('distance', 0)/1000:.2f} km"
            },
            "duration": {
                "value": route.get("duration", 0),  # in seconds
                "text": f"{route.get('duration', 0)/60:.0f} mins"
            },
            "traffic_delay": {
                "value": route.get("traffic_delay", 0),  # in seconds
                "text": f"{route.get('traffic_delay', 0)/60:.0f} mins"
            }
        }

        # Process turn-by-turn directions
        if "legs" in route:
            processed_data["steps"] = []
            for leg in route["legs"]:
                for step in leg.get("steps", []):
                    processed_data["steps"].append({
                        "instruction": step.get("instruction", ""),
                        "distance": f"{step.get('distance', 0)/1000:.2f} km",
                        "duration": f"{step.get('duration', 0)/60:.0f} mins"
                    })

        return processed_data

def get_traffic_info(source_lat, source_lng, dest_lat, dest_lng):
    """Utility function to get traffic information between two points"""
    router = MapplsRouting()
    source = f"{source_lat},{source_lng}"
    destination = f"{dest_lat},{dest_lng}"
    
    route_info = router.get_route(source, destination)
    
    if "error" in route_info:
        return {
            "status": "error",
            "message": route_info["error"]
        }
    
    return {
        "status": "success",
        "route_info": route_info
    }

# Example usage
if __name__ == "__main__":
    # Example coordinates for Mumbai (source) to Pune (destination)
    mumbai_lat, mumbai_lng = "19.0760", "72.8777"
    pune_lat, pune_lng = "18.5204", "73.8567"
    
    print("Getting route from Mumbai to Pune...")
    result = get_traffic_info(mumbai_lat, mumbai_lng, pune_lat, pune_lng)
    print(json.dumps(result, indent=2))