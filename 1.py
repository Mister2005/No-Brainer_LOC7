import geopy
import geocoder

# Get the current location
g = geocoder.ip('me')
location = g.latlng

print(f"Latitude: {location[0]}, Longitude: {location[1]}")