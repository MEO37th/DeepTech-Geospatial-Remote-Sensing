import geopandas as gpd
import pandas as pd

# Check health facilities
print("Checking health facilities...")
hf = gpd.read_file('01_raw_data/GRID3_NGA_health_facilities_v2_0_-7782622226219335882/GRID3_NGA_health_facilities_v2_0.shp')
print(f"Health facilities shape: {hf.shape}")
print(f"Columns: {list(hf.columns)}")
print(f"Sample data:")
print(hf[['state', 'lga']].head())
print(f"Unique states: {hf['state'].nunique()}")

# Check settlements
print("\nChecking settlements...")
settlements = gpd.read_file('01_raw_data/Settlements_in_Nigeria_-238198433911178935/grid3_nga_settlementpt.shp')
print(f"Settlements shape: {settlements.shape}")
print(f"Sample data:")
print(settlements[['statename', 'lganame']].head())

# Check if we can create boundaries from health facilities
print("\nCreating boundaries from health facilities...")
# Group by state and create convex hulls
state_boundaries = hf.groupby('state')['geometry'].apply(lambda x: x.unary_union.convex_hull).reset_index()
state_boundaries = gpd.GeoDataFrame(state_boundaries, crs=hf.crs)
print(f"Created {len(state_boundaries)} state boundaries")