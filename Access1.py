# Create an HTML file with the mapping functionality
html_content = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Indian Route Navigator</title>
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
            padding: 10px;
            border-radius: 5px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.2);
        }
        input {
            padding: 8px;
            margin: 5px;
            width: 250px;
        }
        button {
            padding: 8px 15px;
            background: #4CAF50;
            color: white;
            border: none;
            border-radius: 3px;
            cursor: pointer;
        }
        button:hover {
            background: #45a049;
        }
    </style>
</head>
<body>
    <div id="search-container">
        <input type="text" id="destination" placeholder="Enter destination">
        <button onclick="getRoute()">Get Route</button>
    </div>
    <div id="map"></div>

    <script>
        let map;
        let userMarker;
        let currentPosition;

        // Initialize map
        function initMap() {
            map = new mappls.Map('map', {
                center: [28.6139, 77.2090],
                zoom: 12
            });

            // Get user's current location
            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(
                    (position) => {
                        currentPosition = position;
                        const lat = position.coords.latitude;
                        const lng = position.coords.longitude;
                        
                        // Add marker for current location
                        userMarker = new mappls.Marker({
                            map: map,
                            position: {lat: lat, lng: lng},
                            draggable: false,
                            popup: "Your Location"
                        });

                        // Center map on user's location
                        map.setCenter([lat, lng]);
                    },
                    (error) => {
                        console.error("Error getting location:", error);
                        alert("Unable to get your location. Please enable location services.");
                    }
                );
            }
        }

        // Function to get route
        async function getRoute() {
            if (!currentPosition) {
                alert("Please wait for location to be detected");
                return;
            }

            const destination = document.getElementById('destination').value;
            if (!destination) {
                alert("Please enter a destination");
                return;
            }

            // Create routing plugin
            const routePlugin = new mappls.direction({
                map: map,
                start: `${currentPosition.coords.latitude},${currentPosition.coords.longitude}`,
                end: destination,
                resource: 'route_traffic',  // Use traffic-based routing
                profile: 'driving',         // For car navigation
                overview: 'full',
                callback: function(data) {
                    if (data.error) {
                        alert("Error finding route: " + data.error);
                    }
                }
            });
        }

        // Initialize map when page loads
        window.onload = initMap;
    </script>
</body>
</html>
"""

# Save the HTML file
with open('indian_route_map.html', 'w') as f:
    f.write(html_content)

print("Created indian_route_map.html with the mapping functionality")