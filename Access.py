# Create an enhanced HTML file with traffic-based routing optimization
html_content = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Indian Traffic-Optimized Route Navigator</title>
    <script src="https://apis.mappls.com/advancedmaps/api/b62e109f56fdcdf355f2afce8e174d1c/map_sdk?layer=vector&v=3.0"></script>
    <script src="https://apis.mappls.com/advancedmaps/api/b62e109f56fdcdf355f2afce8e174d1c/map_sdk_plugins?v=3.0"></script>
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
        .traffic-legend {
            position: absolute;
            top: 10px;
            right: 10px;
            background: white;
            padding: 10px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
        }
        .legend-item {
            display: flex;
            align-items: center;
            margin: 5px 0;
        }
        .legend-color {
            width: 20px;
            height: 10px;
            margin-right: 10px;
        }
    </style>
</head>
<body>
    <div id="search-container">
        <input type="text" id="destination" placeholder="Enter destination (e.g., Taj Mahal, Agra)">
        <button onclick="getOptimizedRoute()">Get Optimized Route</button>
    </div>
    
    <div id="route-info"></div>
    
    <div class="traffic-legend">
        <h4 style="margin: 0 0 10px 0">Traffic Conditions</h4>
        <div class="legend-item">
            <div class="legend-color" style="background: #00ff00"></div>
            <span>Low Traffic</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #ffff00"></div>
            <span>Moderate Traffic</span>
        </div>
        <div class="legend-item">
            <div class="legend-color" style="background: #ff0000"></div>
            <span>Heavy Traffic</span>
        </div>
    </div>
    
    <div id="map"></div>

    <script>
        let map;
        let userMarker;
        let currentPosition;
        let routeLayer;
        let destinationMarker;

        // Initialize map
        function initMap() {
            map = new mappls.Map('map', {
                center: [28.6139, 77.2090],
                zoom: 12,
                traffic: true  // Enable traffic layer
            });

            // Get user's current location
            if (navigator.geolocation) {
                navigator.geolocation.watchPosition(
                    (position) => {
                        currentPosition = position;
                        const lat = position.coords.latitude;
                        const lng = position.coords.longitude;
                        
                        // Update or create user marker
                        if (userMarker) {
                            userMarker.setPosition([lat, lng]);
                        } else {
                            userMarker = new mappls.Marker({
                                map: map,
                                position: {lat: lat, lng: lng},
                                icon: 'https://apis.mappls.com/map_v3/2.png',
                                draggable: false,
                                popup: "Your Location"
                            });
                        }

                        // Center map on user's location only on first load
                        if (!map.userLocationSet) {
                            map.setCenter([lat, lng]);
                            map.userLocationSet = true;
                        }

                        // If there's an active route, update it
                        if (routeLayer) {
                            getOptimizedRoute();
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

        // Function to get optimized route considering traffic
        async function getOptimizedRoute() {
            if (!currentPosition) {
                alert("Please wait for location to be detected");
                return;
            }

            const destination = document.getElementById('destination').value;
            if (!destination) {
                alert("Please enter a destination");
                return;
            }

            // Clear previous route and marker if exists
            if (routeLayer) {
                map.removeLayer(routeLayer);
            }
            if (destinationMarker) {
                destinationMarker.remove();
            }

            // Create routing plugin with traffic consideration
            const routePlugin = new mappls.direction({
                map: map,
                start: `${currentPosition.coords.latitude},${currentPosition.coords.longitude}`,
                end: destination,
                resource: 'route_traffic',  // Use traffic-based routing
                profile: 'driving',         // For car navigation
                alternatives: true,         // Show alternative routes
                overview: 'full',
                traffic: true,             // Consider real-time traffic
                rtype: 'shortest',         // Get shortest time route considering traffic
                callback: function(data) {
                    if (data.error) {
                        alert("Error finding route: " + data.error);
                        return;
                    }

                    // Display route information
                    if (data.routes && data.routes[0]) {
                        const route = data.routes[0];
                        const duration = Math.round(route.duration / 60); // Convert to minutes
                        const distance = (route.distance / 1000).toFixed(2); // Convert to km
                        
                        const routeInfo = document.getElementById('route-info');
                        routeInfo.innerHTML = `
                            <h3>Route Information</h3>
                            <p>Distance: ${distance} km</p>
                            <p>Estimated Time: ${duration} minutes</p>
                            <p>Traffic Condition: ${getTrafficStatus(route.duration, route.distance)}</p>
                        `;

                        // Add destination marker
                        if (data.waypoints && data.waypoints[1]) {
                            destinationMarker = new mappls.Marker({
                                map: map,
                                position: {
                                    lat: data.waypoints[1].location[1],
                                    lng: data.waypoints[1].location[0]
                                },
                                icon: 'https://apis.mappls.com/map_v3/1.png',
                                popup: "Destination"
                            });
                        }
                    }
                }
            });
        }

        // Function to determine traffic status based on duration and distance
        function getTrafficStatus(duration, distance) {
            // Calculate average speed in km/h
            const speed = (distance / 1000) / (duration / 3600);
            
            if (speed > 40) return "Low Traffic";
            if (speed > 20) return "Moderate Traffic";
            return "Heavy Traffic";
        }

        // Initialize map when page loads
        window.onload = initMap;
    </script>
</body>
</html>
"""

# Save the enhanced HTML file
with open('indian_route_map_optimized.html', 'w') as f:
    f.write(html_content)

print("Created indian_route_map_optimized.html with traffic-based route optimization")