# Update the HTML file to explicitly draw the route using Leaflet's L.Polyline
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
    </style>
</head>
<body>
    <div id="search-container">
        <input type="text" id="destination" placeholder="Enter destination (e.g., Taj Mahal, Agra)">
        <button onclick="getOptimizedRoute()">Get Optimized Route</button>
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

            // Fetch route data from Mappls API
            const start = `${currentPosition.coords.latitude},${currentPosition.coords.longitude}`;
            const url = `https://apis.mappls.com/advancedmaps/v1/b62e109f56fdcdf355f2afce8e174d1c/route_traffic?start=${start}&end=${destination}&rtype=1`;

            try {
                const response = await fetch(url);
                const data = await response.json();

                if (data.routes && data.routes[0]) {
                    const route = data.routes[0];

                    // Draw route on map using L.Polyline
                    const coordinates = route.geometry.coordinates.map(coord => [coord[1], coord[0]]);
                    routeLayer = L.polyline(coordinates, {color: 'blue', weight: 5}).addTo(map);

                    // Add destination marker
                    const destinationCoords = coordinates[coordinates.length - 1];
                    destinationMarker = new mappls.Marker({
                        map: map,
                        position: {lat: destinationCoords[0], lng: destinationCoords[1]},
                        icon: 'https://apis.mappls.com/map_v3/1.png',
                        popup: "Destination"
                    });

                    // Display route information
                    const duration = Math.round(route.duration / 60); // Convert to minutes
                    const distance = (route.distance / 1000).toFixed(2); // Convert to km
                    const routeInfo = document.getElementById('route-info');
                    routeInfo.innerHTML = `
                        <h3>Route Information</h3>
                        <p>Distance: ${distance} km</p>
                        <p>Estimated Time: ${duration} minutes</p>
                    `;
                } else {
                    alert("Unable to find a route. Please check the destination.");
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
with open('indian_route_map_with_directions.html', 'w') as f:
    f.write(html_content)

print("Created indian_route_map_with_directions.html with explicit route drawing using Leaflet")