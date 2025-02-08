// script.js

// Mappls API Key
const mapplsApiKey = "YOUR_MAPPLS_API_KEY";

// Weather API Key
const weatherApiKey = "YOUR_WEATHER_API_KEY";

// Initialize Mappls Map
mappls.init(mapplsApiKey);
const map = mappls.map("map", {
  center: [28.7041, 77.1025],
  zoom: 12,
});

// Add Logistics Operations Markers
const logisticsMarkers = [
  {
    lat: 28.7041,
    lng: 77.1025,
    title: "Warehouse 1",
  },
  {
    lat: 28.7041,
    lng: 77.1025,
    title: "Warehouse 2",
  },
  {
    lat: 28.7041,
    lng: 77.1025,
    title: "Warehouse 3",
  },
];

logisticsMarkers.forEach((marker) => {
  const markerElement = mappls.marker(marker);
  map.addLayer(markerElement);
});

// Get Weather Conditions
fetch(`https://api.openweathermap.org/data/2.5/weather?q=Delhi&appid=${weatherApiKey}`)
  .then((response) => response.json())
  .then((data) => {
    const weatherInfo = document.getElementById("weather-info");
    weatherInfo.innerHTML = `
      <h2>Weather Conditions</h2>
      <p>Temperature: ${data.main.temp}°C</p>
      <p>Humidity: ${data.main.humidity}%</p>
      <p>Wind Speed: ${data.wind.speed} m/s</p>
    `;
  })
  .catch((error) => console.error(error));