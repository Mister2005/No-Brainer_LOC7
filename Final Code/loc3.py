import os
import sys
import logging
import requests
import polyline
import webbrowser
import inquirer
import itertools
import sqlite3
from requests.adapters import HTTPAdapter, Retry
import folium

# --- Configuration ---
OPENWEATHER_API_KEY = "Use_Your_API_Key"  # Add if you want weather information
MAX_TRUCK_CAPACITY = 150  # kg
FIXED_TRUCK_COST = 100    # Fixed cost per truck
COST_PER_KM = 5          # Cost per kilometer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler('app.log'), logging.StreamHandler()]
)

class GeoLocator:
    @staticmethod
    def parse_coordinate_input(coord_str):
        try:
            lat, lon = map(float, coord_str.strip().split(','))
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return (lat, lon)
            return None
        except ValueError:
            return None

    @staticmethod
    def geocode_address(address):
        url = "https://nominatim.openstreetmap.org/search"
        params = {'q': address, 'format': 'json'}
        headers = {'User-Agent': 'route-planner'}
        try:
            response = requests.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            results = response.json()
            if results:
                return (float(results[0]['lat']), float(results[0]['lon']))
            return None
        except Exception as e:
            logging.error(f"Geocoding error: {e}")
            return None

class WarehouseManager:
    @staticmethod
    def get_products():
        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM '1'")
        products = [row[0] for row in cursor.fetchall()]
        conn.close()
        return products

    @staticmethod
    def get_customer_order():
        products = WarehouseManager.get_products()
        order = {}
        print("\nEnter quantity needed for each product:")
        for product in products:
            while True:
                try:
                    qty = int(input(f"{product}: "))
                    if qty >= 0:
                        order[product] = qty
                        break
                    print("Quantity cannot be negative")
                except ValueError:
                    print("Invalid number")
        return order

    @staticmethod
    def allocate_items(order):
        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()
        trucks = []
        current_truck = {"items": {}, "load": 0, "warehouses": set()}

        for product, needed in order.items():
            while needed > 0:
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'data'")
                warehouses = [row[0] for row in cursor.fetchall() if cursor.execute(
                    f'SELECT 1 FROM "{row[0]}" WHERE Item = ? AND Quantity > 0', (product,)).fetchone()]
                
                if not warehouses:
                    print(f"Insufficient stock: {product}")
                    break

                for warehouse in warehouses:
                    cursor.execute(f'SELECT Quantity, `Weight per aItem (kg)` FROM "{warehouse}" WHERE Item = ?', (product,))
                    available, weight = cursor.fetchone()
                    alloc = min(needed, available)
                    weight_total = alloc * weight

                    if current_truck["load"] + weight_total > MAX_TRUCK_CAPACITY:
                        trucks.append(current_truck)
                        current_truck = {"items": {}, "load": 0, "warehouses": set()}

                    current_truck["items"][product] = current_truck["items"].get(product, 0) + alloc
                    current_truck["load"] += weight_total
                    current_truck["warehouses"].add(warehouse)
                    needed -= alloc

                    cursor.execute(f'UPDATE "{warehouse}" SET Quantity = Quantity - ? WHERE Item = ?', (alloc, product))
                    conn.commit()
                    if needed == 0: break

        if current_truck["load"] > 0:
            trucks.append(current_truck)
        conn.close()
        return trucks

class RoutePlanner:
    def __init__(self):
        self.session = requests.Session()
        retries = Retry(total=3, backoff_factor=1, status_forcelist=[500,502,503,504])
        self.session.mount('https://', HTTPAdapter(max_retries=retries))

    def get_matrix(self, coordinates, annotation="distance"):
        coord_str = ";".join(f"{pt[1]},{pt[0]}" for pt in coordinates)
        url = f"http://router.project-osrm.org/table/v1/driving/{coord_str}"
        try:
            response = self.session.get(url, params={"annotations": annotation}, timeout=10)
            return response.json().get(annotation + "s", [])
        except Exception as e:
            logging.error(f"Matrix error: {e}")
            return None

    def plan_route(self, warehouses, destination):
        if not warehouses:
            return None
            
        if len(warehouses) == 1:
            coords = f"{warehouses[0][1]},{warehouses[0][0]};{destination[1]},{destination[0]}"
        else:
            matrix = self.get_matrix(warehouses + [destination])
            if not matrix: return None
            
            best_perm = min(
                itertools.permutations(range(len(warehouses))),
                key=lambda p: sum(matrix[p[i]][p[i+1]] for i in range(len(p)-1)) + matrix[p[-1]][len(warehouses)]
            )
            ordered = [warehouses[i] for i in best_perm]
            coords = ";".join(f"{pt[1]},{pt[0]}" for pt in ordered + [destination])

        try:
            response = self.session.get(
                f"http://router.project-osrm.org/route/v1/driving/{coords}",
                params={"overview": "full", "geometries": "polyline"}
            )
            return response.json().get('routes', [{}])[0]
        except Exception as e:
            logging.error(f"Routing error: {e}")
            return None

class MapVisualizer:
    @staticmethod
    def create_map(destination, routes, warehouses):
        m = folium.Map(location=destination, zoom_start=12)
        folium.Marker(destination, popup='Destination', icon=folium.Icon(color='red')).add_to(m)
        
        colors = ["blue", "green", "purple", "orange", "darkred", "lightred"]
        for idx, route in enumerate(routes):
            points = polyline.decode(route['geometry'])
            folium.PolyLine(
                points,
                color=colors[idx % len(colors)],
                weight=5,  # Increased thickness
                opacity=0.5,  # More opaque (0.0 = transparent, 1.0 = solid)
                tooltip=f"Truck {idx+1}: {route['distance']/1000:.1f}km"
            ).add_to(m)
        
        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()
        cursor.execute("SELECT Latitude, Longitude, Warehouse_Name FROM data")
        for lat, lon, name in cursor.fetchall():
            folium.Marker(
                (lat, lon),
                popup=f'Warehouse {name}',
                icon=folium.Icon(color='beige', icon='cloud')
            ).add_to(m)
        conn.close()
        
        return m

def merge_trucks(trucks, planner, destination, warehouse_coords):
    merged = True
    while merged:
        merged = False
        for i in range(len(trucks)):
            for j in range(i+1, len(trucks)):
                if trucks[i]["warehouses"] & trucks[j]["warehouses"]:
                    combined_load = trucks[i]["load"] + trucks[j]["load"]
                    if combined_load > MAX_TRUCK_CAPACITY:
                        continue

                    warehouses = list(trucks[i]["warehouses"] | trucks[j]["warehouses"])
                    coords = [warehouse_coords[wh] for wh in warehouses]
                    route = planner.plan_route(coords, destination)

                    if route and ((FIXED_TRUCK_COST + (route['distance']/1000)*COST_PER_KM) < 
                        (FIXED_TRUCK_COST*2 + ((trucks[i]['route']['distance']+trucks[j]['route']['distance'])/1000)*COST_PER_KM)):
                        
                        new_truck = {
                            "load": combined_load,
                            "warehouses": set(warehouses),
                            "route": route
                        }
                        trucks = [t for k,t in enumerate(trucks) if k not in (i,j)] + [new_truck]
                        merged = True
                        break
            if merged: break
    return trucks

def main():
    order = WarehouseManager().get_customer_order()
    trucks = WarehouseManager().allocate_items(order)
    
    destination = inquirer.prompt([inquirer.Text('dest', message="Destination (address or lat,lon):")])['dest']
    destination = GeoLocator.parse_coordinate_input(destination) or GeoLocator.geocode_address(destination)
    if not destination:
        print("Invalid destination")
        sys.exit(1)

    planner = RoutePlanner()
    warehouse_coords = {}
    conn = sqlite3.connect("warehouse.db")
    cursor = conn.cursor()
    cursor.execute("SELECT Warehouse_Name, Latitude, Longitude FROM data")
    warehouse_coords = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
    conn.close()

    # Plan initial routes
    for truck in trucks:
        coords = [warehouse_coords[wh] for wh in truck["warehouses"]]
        truck["route"] = planner.plan_route(coords, destination)
    
    # Merge trucks
    trucks = merge_trucks(trucks, planner, destination, warehouse_coords)
    
    # Calculate costs
    total_cost = 0
    print("\nFinal Truck Allocation:")
    for i, truck in enumerate(trucks, 1):
        cost = FIXED_TRUCK_COST + (truck["route"]["distance"]/1000) * COST_PER_KM
        total_cost += cost
        print(f"Truck {i}: {truck['load']}kg | Cost: ${cost:.2f} | Distance: {truck['route']['distance']/1000:.1f}km")
    print(f"\nTotal Estimated Cost: ${total_cost:.2f}")

    # Generate map
    map_obj = MapVisualizer.create_map(destination, [t["route"] for t in trucks], warehouse_coords)
    map_file = "delivery_routes.html"
    map_obj.save(map_file)
    webbrowser.open(map_file)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logging.error(f"Error: {e}")
        sys.exit(1)