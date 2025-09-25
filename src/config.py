"""
Configuration settings for Nigeria Population Analysis
File paths and system settings
"""

import os
from pathlib import Path

# Base project directory
PROJECT_ROOT = Path(__file__).parent.parent

# Directory structure
RAW_DATA_DIR = PROJECT_ROOT / "01_raw_data"
PROCESSED_DATA_DIR = PROJECT_ROOT / "02_processed_data"
MAP_DOCUMENTS_DIR = PROJECT_ROOT / "03_map_documents"
FINAL_MAPS_DIR = PROJECT_ROOT / "04_final_maps"

# Source data files (from existing Data directory)
DATA_SOURCE_DIR = PROJECT_ROOT.parent / "Data"

# Expected input files
GEOPODE_POPULATION_FILE = "GeoPoDe_NGA_Population_20250918194840.xlsx"
GRID3_HEALTH_FACILITIES_FILE = "GRID3_NGA_health_facilities_v2_0_5806009649412052847.csv"
GRID3_STATE_BOUNDARIES_FILE = "NGA_State_Boundaries_V2_3812932740904791486.csv"
GRID3_LGA_BOUNDARIES_DIR = "NGA_LGA_Boundaries_2_-5383648833805565856"
GRID3_LGA_BOUNDARIES_FILE = "grid3_nga_boundary_vacclgas.shp"
GRID3_SETTLEMENTS_DIR = "Settlements_in_Nigeria_-238198433911178935"

# Output files
LGA_SETTLEMENT_COUNT_FILE = "LGA_Settlement_Count.shp"
LGA_FINAL_DATA_FILE = "LGA_Final_Data.shp"
NIGERIA_GEOSPATIAL_DATA_FILE = "Nigeria_Geospatial_Data.gpkg"
NIGERIA_TABULAR_DATA_FILE = "Nigeria_Tabular_Data.csv"
NIGERIA_ANALYSIS_PROJECT_FILE = "Nigeria_Analysis.qgz"
NIGERIA_POPULATION_DENSITY_MAP_FILE = "Nigeria_Population_Density_Map.png"

# Coordinate Reference System
CRS_WGS84 = "EPSG:4326"
CRS_NIGERIA_UTM = "EPSG:32632"  # UTM Zone 32N for Nigeria

# Analysis parameters
POPULATION_DENSITY_CLASSES = 7
DEFAULT_BUFFER_DISTANCE = 5000  # 5km in meters

# Map styling
POPULATION_DENSITY_COLORMAP = "YlOrRd"  # Yellow to Orange to Red
MAP_DPI = 300
MAP_FORMAT = "PNG"

def ensure_directories():
    """Create all required directories if they don't exist"""
    directories = [
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        MAP_DOCUMENTS_DIR,
        FINAL_MAPS_DIR
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        print(f"Ensured directory exists: {directory}")

def get_input_file_path(filename: str) -> Path:
    """Get the full path to an input data file"""
    return DATA_SOURCE_DIR / filename

def get_output_file_path(filename: str, output_type: str = "processed") -> Path:
    """Get the full path for an output file"""
    if output_type == "processed":
        return PROCESSED_DATA_DIR / filename
    elif output_type == "maps":
        return FINAL_MAPS_DIR / filename
    elif output_type == "documents":
        return MAP_DOCUMENTS_DIR / filename
    else:
        raise ValueError(f"Unknown output type: {output_type}")

if __name__ == "__main__":
    # Test configuration
    ensure_directories()
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Data source: {DATA_SOURCE_DIR}")