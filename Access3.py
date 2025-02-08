# Create an updated version using OpenRouteService
html_content = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Route Navigator</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.7.1/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.7.1/dist/leaflet.js"></script>
    <style>
        #map {
            width: 100%;
            height: 100vh;
        }
        #search-container {
            position: absolute;
            top: 10px;
            left: 10px;
            z-index: 1000;
            background: white;
            padding: 15px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
        }
        #route-info {
            position: absolute;
            bottom: 20px;
            left: 10px;
            z-index: 1000;
            background: white;
            padding: 15px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
            max-width: 300px;
        }
        input {
            padding: 10px;
            margin: 5px;
            width: 280px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        button {
            padding: 10px 20px;
            background: #4CAF50;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            width: 100%;
            margin-top: 5px;
        }
        button:hover {
            background: #45a049;
        }
    </style>
</head>
<body>
    <div id="search-container">
        <input type="text" id="destination" placeholder="Enter destination coordinates (lng,lat)">
        <button onclick="getRoute()">Get Route</button>
    </div>
    
    <div id="route-info"></div>
    
    <div id="map"></div>

    <script>
        let map;
        let userMarker;
        let currentPosition;
        let routeLayer;
        let destinationMarker;

        // Initialize map
        function initMap() {
            map = L.map('map').setView([28.6139, 77.2090], 12);
            
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '© OpenStreetMap contributors'
            }).addTo(map);

            // Get user's current location
            if (navigator.geolocation) {
                navigator.geolocation.watchPosition(
                    (position) => {
                        currentPosition = position;
                        const lat = position.coords.latitude;
                        const lng = position.coords.longitude;
                        
                        // Update or create user marker
                        if (userMarker) {
                            userMarker.setLatLng([lat, lng]);
                        } else {
                            userMarker = L.marker([lat, lng]).addTo(map);
                            userMarker.bindPopup("Your Location").openPopup();
                        }

                        // Center map on user's location only on first load
                        if (!map.userLocationSet) {
                            map.setView([lat, lng], 12);
                            map.userLocationSet = true;
                        }
                    },
                    (error) => {
                        console.error("Error getting location:", error);
                        alert("Unable to get your location. Please enable location services.");
                    },
                    {
                        enableHighAccuracy: true,
                        timeout: 5000,
                        maximumAge: 0
                    }
                );
            }
        }

        async function getRoute() {
            if (!currentPosition) {
                alert("Please wait for location to be detected");
                return;
            }

            const destinationInput = document.getElementById('destination').value;
            if (!destinationInput) {
                alert("Please enter destination coordinates (longitude,latitude)");
                return;
            }

            // Parse destination coordinates
            const [destLng, destLat] = destinationInput.split(',').map(coord => parseFloat(coord.trim()));
            
            if (isNaN(destLat) || isNaN(destLng)) {
                alert("Please enter valid coordinates in format: longitude,latitude");
                return;
            }

            // Clear previous route and marker if exists
            if (routeLayer) {
                map.removeLayer(routeLayer);
            }
            if (destinationMarker) {
                map.removeLayer(destinationMarker);
            }

            try {
                // OpenRouteService API endpoint
                const apiKey = '5b3ce3597851110001cf6248e4f2b3c7f0864a97930cb4c614dec1f8';
                const url = `https://api.openrouteservice.org/v2/directions/driving-car`;
                
                const body = {
                    coordinates: [
                        [currentPosition.coords.longitude, currentPosition.coords.latitude],
                        [destLng, destLat]
                    ]
                };

                const response = await fetch(url, {
                    method: 'POST',
                    headers: {
                        'Authorization': apiKey,
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(body)
                });

                const data = await response.json();

                if (data.features && data.features[0]) {
                    const route = data.features[0];
                    const coordinates = route.geometry.coordinates.map(coord => [coord[1], coord[0]]);

                    // Draw route
                    routeLayer = L.polyline(coordinates, {
                        color: 'blue',
                        weight: 5
                    }).addTo(map);

                    // Add destination marker
                    destinationMarker = L.marker([destLat, destLng]).addTo(map);
                    destinationMarker.bindPopup("Destination").openPopup();

                    // Fit map to show entire route
                    map.fitBounds(routeLayer.getBounds());

                    // Display route information
                    const duration = Math.round(route.properties.segments[0].duration / 60); // Convert to minutes
                    const distance = (route.properties.segments[0].distance / 1000).toFixed(2); // Convert to km
                    const routeInfo = document.getElementById('route-info');
                    routeInfo.innerHTML = `
                        <h3>Route Information</h3>
                        <p>Distance: ${distance} km</p>
                        <p>Estimated Time: ${duration} minutes</p>
                    `;
                } else {
                    alert("Unable to find a route. Please check the coordinates.");
                }
            } catch (error) {
                console.error("Error fetching route:", error);
                alert("Error fetching route. Please try again.");
            }
        }

        // Initialize map when page loads
        window.onload = initMap;
    </script>
</body>
</html>
"""

# Save the updated HTML file
with open('route_map_openroute.html', 'w') as f:
    f.write(html_content)

print("Created route_map_openroute.html using OpenRouteService API")