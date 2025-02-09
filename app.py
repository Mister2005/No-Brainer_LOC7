import sqlite3
import logging
import requests
import polyline
import itertools
import folium
import base64
import streamlit as st
from requests.adapters import HTTPAdapter, Retry
from streamlit_folium import folium_static

# --- Configuration ---
MAX_TRUCK_CAPACITY = 150
FIXED_TRUCK_COST = 100
COST_PER_KM = 5
EXTERNAL_WAREHOUSE_COORDS = (40.7128, -74.0060)
EXTERNAL_ITEM_WEIGHT = 10
LOADING_GIF_PATH = "pickachu.gif"  # Your local GIF file

# GIF Encoding Function
def get_gif_base64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()
    
LOADING_GIF = get_gif_base64(LOADING_GIF_PATH)

# Retro Gaming UI Styling
st.set_page_config(page_title="Logistics AI", page_icon="🚚", layout="wide")
st.markdown(f"""
<style>
/* Base styles */
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap');

html {{
    font-family: 'Press+Start+2P', cursive;
    scroll-behavior: smooth;
    color: #00FFFF; /* Cyan color */
    background-color: #000000; /* Black background */
}}

.stApp {{
    background: #000000; /* Black background */
}}

.st-emotion-cache-1jicfl2 {{
    background: #000000; /* Black background */
    border: 2px solid #00FFFF !important; /* Cyan border */
    border-radius: 8px;
    padding: 1.5rem;
    box-shadow: 0 0 10px #00FFFF; /* Cyan glow */
    margin: 1rem 0;
}}

.stButton>button {{
    border-radius: 8px !important;
    transition: all 0.2s ease !important;
    font-weight: 500 !important;
    background-color: #00FFFF !important; /* Cyan background */
    color: #000000 !important; /* Black text */
    border: 2px solid #00FFFF !important; /* Cyan border */
    font-family: 'Press Start 2P', cursive !important;
}}

.stButton>button:hover {{
    background-color: #000000 !important; /* Black background */
    color: #00FFFF !important; /* Cyan text */
    border-color: #00FFFF !important; /* Cyan border */
    transform: translateY(-1px);
    box-shadow: 0 0 15px #00FFFF; /* Cyan glow */
}}

.stTextInput>div>div>input {{
    border-radius: 8px !important;
    padding: 10px 14px !important;
    border: 2px solid #00FFFF !important; /* Cyan border */
    background-color: #000000 !important; /* Black background */
    color: #00FFFF !important; /* Cyan text */
    font-family: 'Press Start 2P', cursive !important;
}}

.stAlert .stSuccess {{
    background-color: #000000 !important; /* Black background */
    border-left: 4px solid #00FF00 !important; /* Green border */
    color: #00FF00 !important; /* Green text */
}}

.stAlert .stError {{
    background-color: #000000 !important; /* Black background */
    border-left: 4px solid #FF0000 !important; /* Red border */
    color: #FF0000 !important; /* Red text */
}}

.stAlert .stWarning {{
    background-color: #000000 !important; /* Black background */
    border-left: 4px solid #FFFF00 !important; /* Yellow border */
    color: #FFFF00 !important; /* Yellow text */
}}

.stSpinner>div>div {{
    border-color: #00FFFF transparent transparent transparent !important; /* Cyan spinner */
}}

:root {{
    --primary: #00FFFF; /* Cyan */
    --success: #00FF00; /* Green */
    --warning: #FFFF00; /* Yellow */
    --danger: #FF0000; /* Red */
}}
</style>
""", unsafe_allow_html=True)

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
            return (lat, lon) if (-90 <= lat <= 90 and -180 <= lon <= 180) else None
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
            return (float(results[0]['lat']), float(results[0]['lon'])) if results else None
        except Exception as e:
            logging.error(f"Geocoding error: {e}")
            return None

class WarehouseManager:
    @staticmethod
    def get_products():
        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'data'")
        warehouses = [row[0] for row in cursor.fetchall()]
        products = set()
        for wh in warehouses:
            cursor.execute(f'SELECT Item FROM "{wh}"')
            products.update(row[0] for row in cursor.fetchall())
        conn.close()
        return sorted(products)

    @staticmethod
    def allocate_items(order):
        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()
        trucks = []
        current_truck = {"items": {}, "load": 0, "warehouses": set()}

        for product, needed in order.items():
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'data'")
            all_warehouses = [row[0] for row in cursor.fetchall()]
            product_warehouse, weight_per_item = None, None

            for wh in all_warehouses:
                cursor.execute(f'SELECT Quantity, `Weight per aItem (kg)` FROM "{wh}" WHERE Item = ?', (product,))
                result = cursor.fetchone()
                if result and result[0] > 0:
                    product_warehouse, weight_per_item = wh, result[1]
                    break

            if not product_warehouse:
                weight_per_item = EXTERNAL_ITEM_WEIGHT
                total_weight = needed * weight_per_item
                if weight_per_item > MAX_TRUCK_CAPACITY:
                    st.error(f"⚠️ {product} exceeds truck capacity ({weight_per_item}kg/unit)")
                    continue

                num_trucks = (total_weight + MAX_TRUCK_CAPACITY - 1) // MAX_TRUCK_CAPACITY
                remaining_qty = needed
                for _ in range(num_trucks):
                    truck_load = min(MAX_TRUCK_CAPACITY, total_weight)
                    items_in_truck = truck_load // weight_per_item
                    trucks.append({
                        "items": {product: items_in_truck},
                        "load": truck_load,
                        "warehouses": {"external_warehouse"},
                        "external": True
                    })
                    remaining_qty -= items_in_truck
                    total_weight -= truck_load
                
                if remaining_qty > 0:
                    st.warning(f"⚠️ Partial {product} allocation ({remaining_qty} remaining)")
                continue

            while needed > 0:
                available_warehouses = [wh for wh in all_warehouses if cursor.execute(
                    f'SELECT Quantity FROM "{wh}" WHERE Item = ?', (product,)).fetchone()[0] > 0]

                if not available_warehouses:
                    break

                for warehouse in available_warehouses:
                    available = cursor.execute(f'SELECT Quantity FROM "{warehouse}" WHERE Item = ?', 
                                             (product,)).fetchone()[0]
                    alloc = min(needed, available)
                    weight_total = alloc * weight_per_item

                    if current_truck["load"] + weight_total > MAX_TRUCK_CAPACITY:
                        if current_truck["load"] > 0:
                            trucks.append(current_truck)
                            current_truck = {"items": {}, "load": 0, "warehouses": set()}
                        if weight_total > MAX_TRUCK_CAPACITY:
                            break

                    current_truck["items"][product] = current_truck["items"].get(product, 0) + alloc
                    current_truck["load"] += weight_total
                    current_truck["warehouses"].add(warehouse)
                    needed -= alloc

                    cursor.execute(f'UPDATE "{warehouse}" SET Quantity = Quantity - ? WHERE Item = ?', 
                                 (alloc, product))
                    conn.commit()

                    if needed == 0:
                        break

        if current_truck["load"] > 0:
            trucks.append(current_truck)
        conn.close()
        return trucks

class RoutePlanner:
    def __init__(self):
        self.session = requests.Session()
        retries = Retry(total=3, backoff_factor=1, status_forcelist=[500,502,503,504])
        self.session.mount('https://', HTTPAdapter(max_retries=retries))

    def validate_coordinates(self, coordinates):
        if not coordinates:
            return False
        for coord in coordinates:
            if not isinstance(coord, (tuple, list)) or len(coord) != 2:
                return False
            lat, lon = coord
            if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                return False
        return True

    def plan_route(self, warehouses, destination):
        if not self.validate_coordinates(warehouses + [destination]):
            logging.error("Invalid coordinates for route planning")
            return None
            
        if not warehouses:
            return None

        try:
            waypoints = ";".join(f"{lon},{lat}" for lat, lon in warehouses)
            destination_str = f"{destination[1]},{destination[0]}"
            coords_str = f"{waypoints};{destination_str}"

            response = self.session.get(
                f"http://router.project-osrm.org/route/v1/driving/{coords_str}",
                params={"overview": "full", "geometries": "polyline"}
            )
            if response.ok:
                route_data = response.json().get('routes', [{}])[0]
                route_data['decoded_path'] = polyline.decode(route_data.get('geometry', ''))
                return route_data
            return None
        except Exception as e:
            logging.error(f"Routing error: {e}")
            return None

class MapVisualizer:
    @staticmethod
    def create_map(destination, routes, warehouses):
        m = folium.Map(location=destination, zoom_start=12, control_scale=True)
        folium.Marker(
            destination,
            popup='Delivery Destination',
            icon=folium.Icon(color='red', icon='flag', prefix='fa')
        ).add_to(m)
        
        folium.Marker(
            EXTERNAL_WAREHOUSE_COORDS,
            popup='External Warehouse',
            icon=folium.Icon(color='black', icon='cloud', prefix='fa')
        ).add_to(m)

        colors = ["#00FFFF", "#FF00FF", "#00FF00", "#FFFF00", "#FF0000"]
        for idx, route in enumerate(routes):
            points = route['decoded_path']
            folium.PolyLine(
                points,
                color=colors[idx % len(colors)],
                weight=4,
                opacity=0.9,
                tooltip=f"Truck {idx+1}: {route['distance']/1000:.1f}km"
            ).add_to(m)

        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()
        cursor.execute("SELECT Latitude, Longitude, Warehouse_Name FROM data")
        for lat, lon, name in cursor.fetchall():
            folium.Marker(
                (lat, lon),
                popup=f'🏭 {name}',
                icon=folium.Icon(color='gray', icon='warehouse', prefix='fa')
            ).add_to(m)
        conn.close()
        return m

def product_quantity_table():
    products = WarehouseManager.get_products()
    if 'quantities' not in st.session_state:
        st.session_state.quantities = {p: 0 for p in products}

    with st.container():
        st.subheader("📦 Product Selection")
        cols = st.columns([3, 1])
        with cols[0]: st.markdown("**Product**")
        with cols[1]: st.markdown("**Quantity**")

        for product in products:
            cols = st.columns([3, 1])
            with cols[0]:
                st.markdown(f'<div style="padding: 8px 0">{product}</div>', unsafe_allow_html=True)
            with cols[1]:
                st.session_state.quantities[product] = st.number_input(
                    label="",
                    min_value=0,
                    value=st.session_state.quantities[product],
                    key=f"qty_{product}",
                    step=1
                )

    return {p: q for p, q in st.session_state.quantities.items() if q > 0}

def merge_trucks(trucks, planner, destination, warehouse_coords):
    merged = True
    while merged:
        merged = False
        for i in range(len(trucks)):
            for j in range(i+1, len(trucks)):
                if trucks[i]["warehouses"] & trucks[j]["warehouses"] and not trucks[i].get('external', False):
                    combined_load = trucks[i]["load"] + trucks[j]["load"]
                    if combined_load > MAX_TRUCK_CAPACITY:
                        continue

                    warehouses = list(trucks[i]["warehouses"] | trucks[j]["warehouses"])
                    coords = [warehouse_coords[wh] for wh in warehouses]
                    route = planner.plan_route(coords, destination)

                    if route and ((FIXED_TRUCK_COST + (route['distance']/1000)*COST_PER_KM) < 
                        (FIXED_TRUCK_COST*2 + ((trucks[i]['route']['distance']+trucks[j]['route']['distance'])/1000)*COST_PER_KM)):
                        
                        trucks = [t for k,t in enumerate(trucks) if k not in (i,j)] + [{
                            "load": combined_load,
                            "warehouses": set(warehouses),
                            "route": route
                        }]
                        merged = True
                        break
            if merged: break
    return trucks

def main():
    st.title("🚀 AI-Powered Logistics Optimizer")
    
    with st.container():
        col1, col2 = st.columns([2,1])
        with col1:
            order = product_quantity_table()
        with col2:
            st.subheader("📍 Delivery Destination")
            destination = st.text_input("Enter address or coordinates (lat,lon):", 
                                      help="Example: 40.7128,-74.0060 or New York City")
            if destination:
                parsed_dest = GeoLocator.parse_coordinate_input(destination) or GeoLocator.geocode_address(destination)
                if not parsed_dest:
                    st.error("❌ Invalid destination format or unknown location")
                else:
                    st.success("✅ Valid destination received")

    if not any(order.values()):
        st.warning("🛒 Please select products to continue")
        return

    if st.button("✨ Optimize Delivery Plan", type="primary"):
        loading_placeholder = st.empty()
        loading_placeholder.markdown(
            f"""<div style="text-align:center;">
                <img src="data:image/gif;base64,{LOADING_GIF}" style="width:300px;border-radius:15px;">
                <h3 style="color:#00FFFF;margin-top:10px;">Optimizing Routes & Costs...</h3>
            </div>""",
            unsafe_allow_html=True
        )
        
        try:
            planner = RoutePlanner()
            warehouse_coords = {}
            conn = sqlite3.connect("warehouse.db")
            cursor = conn.cursor()
            cursor.execute("SELECT Warehouse_Name, Latitude, Longitude FROM data")
            warehouse_coords = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
            conn.close()
            warehouse_coords['external_warehouse'] = EXTERNAL_WAREHOUSE_COORDS

            parsed_dest = GeoLocator.parse_coordinate_input(destination) or GeoLocator.geocode_address(destination)
            if not parsed_dest:
                st.error("❌ Invalid destination format or unknown location")
                return

            trucks = WarehouseManager.allocate_items(order)
            for truck in trucks:
                coords = [EXTERNAL_WAREHOUSE_COORDS] if truck.get('external') else [warehouse_coords[wh] for wh in truck["warehouses"]]
                truck["route"] = planner.plan_route(coords, parsed_dest)
                if not truck["route"]:
                    st.error("❌ Failed to plan route for some trucks")
                    return

            local_trucks = [t for t in trucks if not t.get('external', False)]
            external_trucks = [t for t in trucks if t.get('external', False)]
            merged_local = merge_trucks(local_trucks, planner, parsed_dest, warehouse_coords)
            trucks = merged_local + external_trucks

            loading_placeholder.empty()

            with st.container():
                st.subheader("📊 Optimization Results")
                total_cost = 0
                cols = st.columns(2)
                for i, truck in enumerate(trucks, 1):
                    with cols[0 if i%2 else 1]:
                        with st.expander(f"Truck {i} Details", expanded=True):
                            cost = FIXED_TRUCK_COST + (truck["route"]["distance"]/1000) * COST_PER_KM
                            total_cost += cost
                            emoji = "🌐" if truck.get('external') else "📦"
                            st.markdown(f"""
                            {emoji} **Type:** {'External' if truck.get('external') else 'Local'}  
                            ⚖️ **Load:** {truck['load']}kg  
                            🛣️ **Distance:** {truck['route']['distance']/1000:.1f}km  
                            💸 **Cost:** ${cost:.2f}
                            """)
                
                st.success(f"### Total Estimated Cost: ${total_cost:.2f}")

            with st.container():
                st.subheader("🗺️ Delivery Route Visualization")
                map_obj = MapVisualizer.create_map(parsed_dest, [t["route"] for t in trucks], warehouse_coords)
                folium_static(map_obj, height=500)

        except Exception as e:
            loading_placeholder.empty()
            st.error(f"Error occurred: {str(e)}")

if __name__ == "__main__":
    main()