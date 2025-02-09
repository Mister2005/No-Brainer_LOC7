import sqlite3
import logging
import pandas as pd
import requests
import polyline
import itertools
import sys
import folium
import streamlit as st
import time
import base64
from streamlit_folium import folium_static
from requests.adapters import HTTPAdapter, Retry
from loc3 import GeoLocator, MapVisualizer, RoutePlanner, WarehouseManager, merge_trucks
from Inventory import initialize_warehouse_db

def get_base_data_from_db():
    """Fetch base data from warehouse database"""
    try:
        with sqlite3.connect("warehouse.db") as conn:
            cursor = conn.cursor()
            # Get data from first warehouse (table "1")
            cursor.execute('SELECT Item, "Weight per aItem (kg)" FROM "1"')
            return cursor.fetchall()
    except Exception as e:
        print(f"Error fetching base data: {str(e)}")
        return []

# Add this function after imports and before initializing the database
def check_inventory_levels():
    """Check if total inventory across all warehouses is below 15%"""
    try:
        with sqlite3.connect("warehouse.db") as conn:
            cursor = conn.cursor()
            
            # Get base data from database
            base_data = get_base_data_from_db()
            if not base_data:
                return True  # Reinitialize if can't get base data
            
            # Calculate total quantities
            base_quantities = sum([qty for _, qty, _ in base_data])
            total_warehouses = 20
            max_total_inventory = base_quantities * total_warehouses
            
            # Calculate current total inventory
            current_total = 0
            for i in range(1, 21):
                cursor.execute(f'SELECT SUM(Quantity) FROM "{i}"')
                warehouse_total = cursor.fetchone()[0] or 0
                current_total += warehouse_total
            
            # Calculate percentage
            inventory_percentage = (current_total / max_total_inventory) * 100
            return inventory_percentage <= 15
            
    except Exception as e:
        print(f"Error checking inventory: {str(e)}")
        return True  # Reinitialize on error to be safe

# Replace the initial database initialization with this conditional check
if check_inventory_levels():
    print("⚠️ Inventory below 15% - Reinitializing warehouse database...")
    initialize_warehouse_db()
    print("✅ Database reinitialized with fresh inventory")
else:
    print("✅ Inventory levels adequate - Continuing with existing database")

def add_bg_from_local(image_file):
    with open(image_file, "rb") as file:
        encoded_string = base64.b64encode(file.read())
    return f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap');

    .stApp {{
        background-image: url(data:image/jpg;base64,{encoded_string.decode()});
        background-size: cover;
        background-position: center;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }}
    
    /* Add transparency and pixelated font to all containers */
    .css-1d391kg, .css-12oz5g7 {{
        background-color: rgba(251, 251, 251, 0.75);
        border-radius: 10px;
        padding: 20px;
        margin: 10px 0;
        font-family: 'Press Start 2P', cursive;
        color: #FFFFFF;
    }}
    
    /* Style text elements */
    .st-bw {{
        background-color: rgba(255, 255, 255, 0.75);
        font-family: 'Press Start 2P', cursive;
        color: #FFFFFF;
    }}
    
    /* Style expander elements */
    .streamlit-expanderHeader {{
        background-color: rgba(255, 255, 255, 0.75) !important;
        font-family: 'Press Start 2P', cursive;
        color: #FFFFFF !important;
    }}

    /* Style all text elements */
    .stMarkdown, .stText, h1, h2, h3, p {{
        font-family: 'Press Start 2P', cursive !important;
        color: #FFFFFF !important;
    }}

    /* Style success/error messages */
    .stSuccess, .stError {{
        font-family: 'Press Start 2P', cursive;
        color: #FFFFFF;
    }}

    /* Style input fields */
    .stTextInput input {{
        font-family: 'Press Start 2P', cursive;
        color: #FFFFFF;
    }}

    /* Style buttons */
    .stButton button {{
        font-family: 'Press Start 2P', cursive !important;
        color: #FFFFFF !important;
    }}
    </style>
    """

# Configure page settings
st.set_page_config(
    page_title="Smart Logistics Optimizer",
    page_icon="🚛",
    layout="wide"
)

# Constants
MAX_TRUCK_CAPACITY = 150  # kg
FIXED_TRUCK_COST = 100    # Fixed cost per truck
COST_PER_KM = 5           # Cost per kilometer
EXTERNAL_WAREHOUSE_COORDS = (40.748817, -73.985428)
LOADING_GIF_PATH = "pickachu.gif"

# Initialize session state
if 'order' not in st.session_state:
    st.session_state.order = {}

def load_gif():
    """Load and encode gif file"""
    try:
        with open(LOADING_GIF_PATH, "rb") as file:
            return base64.b64encode(file.read()).decode()
    except Exception as e:
        st.error(f"Error loading gif: {str(e)}")
        return None

def product_quantity_table():
    """Create an interactive product selection table"""
    products = WarehouseManager.get_products()
    if 'quantities' not in st.session_state:
        st.session_state.quantities = {p: 0 for p in products}

    st.subheader("📦 Product Selection")
    
    # Create a clean table layout
    for product in products:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.write(product)
        with col2:
            key = f"qty_{product}"
            st.session_state.quantities[product] = st.number_input(
                f"Quantity for {product}",
                min_value=0,
                value=st.session_state.quantities.get(product, 0),
                step=1,
                key=key,
                label_visibility="collapsed"
            )

    return {p: q for p, q in st.session_state.quantities.items() if q > 0}

def main():
    # Add background
    st.markdown(add_bg_from_local('styles/background.jpg'), unsafe_allow_html=True)
    
    # Add a container for the title with custom styling - changed background to black with transparency
    st.markdown("""
        <div style='background-color: rgba(0, 0, 0, 0.75); padding: 20px; border-radius: 10px;'>
            <h1 style='text-align: center; color: #FFFFFF; font-family: "Press Start 2P", cursive;'>
                🚛 Smart Logistics Route Optimizer
            </h1>
        </div>
    """, unsafe_allow_html=True)
    
    # Create two-column layout
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Product selection
        order = product_quantity_table()
    
    with col2:
        # Destination input
        st.subheader("📍 Delivery Location")
        destination = st.text_input(
            "Enter destination (address or lat,lon)",
            help="Example: New York City or 40.7128,-74.0060"
        )
        
        if destination:
            parsed_dest = GeoLocator.parse_coordinate_input(destination) or GeoLocator.geocode_address(destination)
            if parsed_dest:
                st.success("✅ Valid destination")
            else:
                st.error("❌ Invalid location")
    
    # Optimize button
    if st.button("🚀 Optimize Delivery Route", type="primary", disabled=not (order and destination)):
        loading_placeholder = st.empty()
        
        # Show loading animation
        gif_data = load_gif()
        if (gif_data):
            loading_placeholder.markdown(
                f"""
                <div style="display: flex; justify-content: center; align-items: center; flex-direction: column;">
                    <img src="data:image/gif;base64,{gif_data}" width="300">
                    <h3 style="color:#00FFFF; margin-top:20px;">Optimizing your delivery route...</h3>
                </div>
                """,
                unsafe_allow_html=True
            )
        
        try:
            time.sleep(3)  # Show animation for 3 seconds
            
            # Process optimization
            planner = RoutePlanner()
            parsed_dest = GeoLocator.parse_coordinate_input(destination) or GeoLocator.geocode_address(destination)
            
            if not parsed_dest:
                st.error("Invalid destination")
                return
            
            # Get warehouse coordinates
            with sqlite3.connect("warehouse.db") as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT Warehouse_Name, Latitude, Longitude FROM data")
                warehouse_coords = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
            
            # Allocate trucks and calculate routes
            trucks = WarehouseManager.allocate_items(order)
            total_cost = 0
            routes = []
            
            # Process each truck
            for idx, truck in enumerate(trucks, 1):
                waypoints = [warehouse_coords[wh] for wh in truck["warehouses"]]
                route = planner.plan_route(waypoints, parsed_dest)
                
                if route:
                    routes.append(route)
                    distance_km = route['distance'] / 1000
                    cost = FIXED_TRUCK_COST + (distance_km * COST_PER_KM)
                    total_cost += cost
                    
                    # Show truck details in expander
                    with st.expander(f"🚛 Truck {idx} Details"):
                        st.write(f"Load: {truck['load']}kg")
                        st.write(f"Distance: {distance_km:.1f}km")
                        st.write(f"Cost: ${cost:.2f}")
            
            # Show total cost
            st.success(f"### Total Delivery Cost: ${total_cost:.2f}")
            
            # Create and display map
            st.subheader("🗺️ Route Visualization")
            map_obj = MapVisualizer.create_map(parsed_dest, routes, warehouse_coords)
            folium_static(map_obj, height=500)
            
        except Exception as e:
            st.error(f"An error occurred: {str(e)}")
        finally:
            loading_placeholder.empty()

if __name__ == "__main__":
    main()