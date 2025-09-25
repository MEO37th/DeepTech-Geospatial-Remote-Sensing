import sqlite3
import geopandas as gpd

# Check GeoPoDe database
db_path = '01_raw_data/GeoPoDe_NGA_Geometry_20250925021449/GEOPODE_GEOMETRY_EXPORT.db'

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get table names
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print("Tables in GeoPoDe database:", tables)
    
    # Try to read as GeoDataFrame
    try:
        gdf = gpd.read_file(db_path)
        print(f"GeoPoDe GeoDataFrame shape: {gdf.shape}")
        print(f"Columns: {list(gdf.columns)}")
        if len(gdf) > 0:
            print("Sample data:")
            print(gdf.head())
    except Exception as e:
        print(f"Could not read as GeoDataFrame: {e}")
    
    conn.close()
    
except Exception as e:
    print(f"Error accessing database: {e}")

# Also check if we can create boundaries from health facilities
print("\nChecking health facilities for boundary creation...")
hf = gpd.read_file('01_raw_data/GRID3_NGA_health_facilities_v2_0_-7782622226219335882/GRID3_NGA_health_facilities_v2_0.shp')
print(f"Health facilities: {len(hf)} records")
print(f"Unique states: {hf['state'].nunique()}")
print(f"Unique LGAs: {hf['lga'].nunique()}")
print("Sample state/LGA combinations:")
print(hf[['state', 'lga']].drop_duplicates().head(10))