# Nigeria Population Analysis

A comprehensive geospatial analysis system for processing Nigeria's population data using GeoPoDe and GRID3 datasets.

## Project Structure

```
DeepTech_Geospatial_Project/
├── 01_raw_data/              # Original datasets
├── 02_processed_data/        # Processed and analyzed data
├── 03_map_documents/         # QGIS project files and templates
├── 04_final_maps/           # Final map outputs
├── src/                     # Source code
│   ├── __init__.py
│   ├── config.py           # Configuration and file paths
│   ├── models.py           # Data models
│   └── interfaces.py       # Abstract interfaces
├── tests/                  # Unit tests
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## Data Sources

- **GeoPoDe Population Data**: `GeoPoDe_NGA_Population_20250918194840.xlsx`
- **GRID3 Health Facilities**: `GRID3_NGA_health_facilities_v2_0_5806009649412052847.csv`
- **GRID3 State Boundaries**: `NGA_State_Boundaries_V2_3812932740904791486.csv`
- **GRID3 Settlements**: `Settlements_in_Nigeria_-238198433911178935/` (Shapefile)

## Key Features

- Automated data import and processing
- Spatial joins and population density calculations
- Settlement counting by administrative units
- Thematic map generation
- Multiple export formats (Shapefile, GeoPackage, CSV)

## Installation

1. Ensure you have OSGeo4W or QGIS installed for geospatial libraries
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

The system is designed to automate the following workflow:
1. Import and organize raw geospatial data
2. Perform spatial joins between settlements and LGA boundaries
3. Calculate population density by administrative units
4. Generate thematic maps with proper symbology
5. Export results in multiple formats

## Testing

Run the setup tests to verify installation:
```bash
python tests/test_setup.py
```

## Output Files

- `LGA_Settlement_Count.shp` - LGA boundaries with settlement counts
- `LGA_Final_Data.shp` - Final dataset with population and density
- `Nigeria_Geospatial_Data.gpkg` - GeoPackage database
- `Nigeria_Tabular_Data.csv` - Tabular export of results
- `Nigeria_Analysis.qgz` - QGIS project file
- `Nigeria_Population_Density_Map.png` - Final thematic map

## Requirements

- Python 3.8+
- GeoPandas and spatial libraries
- GDAL/OGR (via OSGeo4W)
- Matplotlib for visualization