import os
import pandas as pd
import sqlite3

'''# Re-defining the base dataset with fixed weights
base_data = [
    ["20-Litre Water Container", 20],
    ["30 kg Wheat Flour", 30],
    ["10-Litre Cooking Oil", 9],
    ["Sofa", 50],
    ["Table", 30],
    ["Washing Machine", 70],
    ["Fridge", 90],
    ["Plumbing Pipes", 2],
    ["Tool Kit", 10],
    ["Paint", 7]
]

# Re-defining warehouse types with some 0 quantity values
warehouse_types = {
    "General": [20, 15, 10, 5, 5, 3, 3, 20, 10, 10],
    "Food-Focused": [50, 40, 30, 0, 0, 0, 0, 10, 5, 5],  # No furniture/appliances
    "Furniture-Appliance": [0, 0, 0, 15, 12, 10, 10, 0, 3, 2],  # No edible items
    "Construction-Supply": [0, 0, 0, 3, 3, 2, 2, 30, 20, 25],  # No edible or furniture items
    "Bulk-Stock": [100, 80, 60, 20, 15, 10, 10, 50, 30, 40],
    "Small-Retail": [5, 4, 3, 2, 2, 0, 0, 5, 3, 4],  # No large appliances
}

# Re-defining warehouse assignments
warehouse_assignments = [
    "General", "General", "General", "General", "General",
    "Food-Focused", "Food-Focused", "Food-Focused", "Food-Focused",
    "Furniture-Appliance", "Furniture-Appliance", "Furniture-Appliance",
    "Construction-Supply", "Construction-Supply", "Construction-Supply",
    "Bulk-Stock", "Bulk-Stock", "Bulk-Stock",
    "Small-Retail", "Small-Retail"
]'''

def initialize_warehouse_db():
    """Recreates warehouse.db with the predefined data structure."""
    # Re-defining the base dataset with fixed weights
    base_data = [
        ["20-Litre Water Container", 20],
        ["30 kg Wheat Flour", 30],
        ["10-Litre Cooking Oil", 9],
        ["Sofa", 50],
        ["Table", 30],
        ["Washing Machine", 70],
        ["Fridge", 90],
        ["Plumbing Pipes", 2],
        ["Tool Kit", 10],
        ["Paint", 7]
    ]

    # Re-defining warehouse types with some 0 quantity values
    warehouse_types = {
        "General": [20, 15, 10, 5, 5, 3, 3, 20, 10, 10],
        "Food-Focused": [50, 40, 30, 0, 0, 0, 0, 10, 5, 5],  # No furniture/appliances
        "Furniture-Appliance": [0, 0, 0, 15, 12, 10, 10, 0, 3, 2],  # No edible items
        "Construction-Supply": [0, 0, 0, 3, 3, 2, 2, 30, 20, 25],  # No edible or furniture items
        "Bulk-Stock": [50, 40, 30, 20, 15, 10, 10, 50, 30, 40],
        "Small-Retail": [5, 4, 3, 2, 2, 0, 0, 5, 3, 4],  # No large appliances
    }

    # Re-defining warehouse assignments
    warehouse_assignments = [
        "General", "General", "General", "General", "General",
        "Food-Focused", "Food-Focused", "Food-Focused", "Food-Focused",
        "Furniture-Appliance", "Furniture-Appliance", "Furniture-Appliance",
        "Construction-Supply", "Construction-Supply", "Construction-Supply",
        "Bulk-Stock", "Bulk-Stock", "Bulk-Stock",
        "Small-Retail", "Small-Retail"
    ]
    try:
        # Remove existing database if it exists
        if os.path.exists("warehouse.db"):
            os.remove("warehouse.db")
            print("✅ Existing warehouse.db removed successfully")

        # Create structured datasets for the 20 warehouses
        structured_datasets = []
        for warehouse_type in warehouse_assignments:
            pattern = warehouse_types[warehouse_type]
            dataset = [[item, quantity, weight] for (item, weight), quantity in zip(base_data, pattern)]
            structured_datasets.append(dataset)

        # Generate numerical table names
        table_names = [str(i) for i in range(1, 21)]

        # Create new database connection
        conn = sqlite3.connect("warehouse.db")
        cursor = conn.cursor()

        # Create warehouse tables and insert data
        for idx, dataset in enumerate(structured_datasets):
            table_name = table_names[idx]
            cursor.execute(
                f"""CREATE TABLE "{table_name}" (
                        Item TEXT,
                        Quantity INTEGER,
                        "Weight per aItem (kg)" INTEGER
                    );"""
            )
            cursor.executemany(
                f"""INSERT INTO "{table_name}" (Item, Quantity, "Weight per aItem (kg)") 
                    VALUES (?, ?, ?);""",
                dataset
            )
            print(f"📦 Table '{table_name}' created and populated")

        # Create and populate data table with warehouse locations
        cursor.execute(
            """CREATE TABLE data (
                   Latitude REAL,
                   Longitude REAL,
                   Warehouse_Name TEXT,
                   Number_of_Trucks INTEGER
               );"""
        )

        data_records = [
            (18.936459, 72.836281, "1", 1),
            (19.025770, 73.101570, "2", 2),
            (19.009773, 72.901756, "3", 1),
            (19.072800, 72.899700, "4", 1),
            (19.088000, 73.119300, "5", 2),
            (19.281300, 73.048000, "6", 0),
            (19.114000, 72.869700, "7", 1),
            (19.155000, 72.849000, "8", 2),
            (19.017600, 72.830000, "9", 1),
            (19.111600, 72.869700, "10", 2),
            (19.120000, 72.861000, "11", 2),
            (19.077000, 72.998000, "12", 0),
            (18.980000, 72.830000, "13", 1),
            (19.096878, 73.129554, "14", 2),
            (19.149901, 72.931134, "15", 1),
            (19.266459, 73.072465, "16", 2),
            (19.279179, 72.966956, "17", 2),
            (19.020867, 73.109634, "18", 2),
            (19.254655, 73.071864, "19", 1),
            (19.035087, 73.108962, "20", 2)
        ]
        
        cursor.executemany(
            "INSERT INTO data (Latitude, Longitude, Warehouse_Name, Number_of_Trucks) VALUES (?, ?, ?, ?);",
            data_records
        )
        print("📍 Location data table created and populated")

        conn.commit()
        conn.close()
        print("✨ Database initialization complete! New warehouse.db created successfully")
        return True

    except Exception as e:
        print(f"❌ Error initializing database: {str(e)}")
        if 'conn' in locals():
            conn.close()
        return False