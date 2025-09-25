"""
DataImporter class for importing GeoPoDe and GRID3 data formats
"""

import pandas as pd
import geopandas as gpd
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
from datetime import datetime
import numpy as np

try:
    from .interfaces import DataImporterInterface
    from .models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_StateBoundary,
        GRID3_Settlement
    )
    from .config import (
        RAW_DATA_DIR,
        GEOPODE_POPULATION_FILE,
        GRID3_HEALTH_FACILITIES_FILE,
        GRID3_STATE_BOUNDARIES_FILE,
        GRID3_SETTLEMENTS_DIR,
        CRS_WGS84
    )
except ImportError:
    # For direct execution
    from interfaces import DataImporterInterface
    from models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_StateBoundary,
        GRID3_Settlement
    )
    from config import (
        RAW_DATA_DIR,
        GEOPODE_POPULATION_FILE,
        GRID3_HEALTH_FACILITIES_FILE,
        GRID3_STATE_BOUNDARIES_FILE,
        GRID3_SETTLEMENTS_DIR,
        CRS_WGS84
    )


class DataImporter(DataImporterInterface):
    """
    Imports GeoPoDe and GRID3 data formats into standardized data structures
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize DataImporter with optional logger"""
        self.logger = logger or self._setup_logger()
        
    def _setup_logger(self) -> logging.Logger:
        """Setup basic logger if none provided"""
        logger = logging.getLogger(__name__)
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger
    
    def _safe_datetime_parse(self, date_str: Union[str, pd.Timestamp, None]) -> Optional[datetime]:
        """Safely parse datetime strings"""
        if pd.isna(date_str) or date_str is None:
            return None
        
        if isinstance(date_str, pd.Timestamp):
            return date_str.to_pydatetime()
        
        try:
            # Try common date formats
            for fmt in ['%Y-%m-%d', '%m/%d/%Y %I:%M:%S %p', '%Y-%m-%d %H:%M:%S']:
                try:
                    return datetime.strptime(str(date_str), fmt)
                except ValueError:
                    continue
            
            # If no format works, try pandas parsing
            return pd.to_datetime(date_str).to_pydatetime()
            
        except Exception as e:
            self.logger.warning(f"Could not parse date '{date_str}': {e}")
            return None
    
    def import_geopode_population(self, file_path: Optional[Path] = None) -> List[GeoPoDe_PopulationRecord]:
        """
        Import GeoPoDe population data from Excel file
        
        Args:
            file_path: Path to Excel file (defaults to configured path)
            
        Returns:
            List[GeoPoDe_PopulationRecord]: List of population records
        """
        if file_path is None:
            file_path = RAW_DATA_DIR / GEOPODE_POPULATION_FILE
        
        try:
            self.logger.info(f"Importing GeoPoDe population data from: {file_path}")
            
            # Read Excel file, skipping header rows
            df = pd.read_excel(file_path, skiprows=4)  # Skip the first 4 header rows
            
            self.logger.info(f"Loaded {len(df)} records from GeoPoDe Excel file")
            self.logger.info(f"Columns: {list(df.columns)}")
            
            # Clean up column names
            df.columns = df.columns.str.strip()
            
            records = []
            
            for idx, row in df.iterrows():
                try:
                    # Skip rows that don't have valid data
                    if pd.isna(row.iloc[0]) or str(row.iloc[0]).strip() == '':
                        continue
                    
                    # Map Excel columns to our data model
                    # Assuming the structure: State code, State name, LGA code, LGA name, Population, etc.
                    state_code = str(row.iloc[0]) if not pd.isna(row.iloc[0]) else ''
                    state_name = str(row.iloc[1]) if len(row) > 1 and not pd.isna(row.iloc[1]) else ''
                    lga_code = str(row.iloc[2]) if len(row) > 2 and not pd.isna(row.iloc[2]) else ''
                    lga_name = str(row.iloc[3]) if len(row) > 3 and not pd.isna(row.iloc[3]) else ''
                    
                    # Try to get population from various possible columns
                    population = 0
                    for col_idx in range(4, min(len(row), 9)):  # Check columns 4-8 for population data
                        try:
                            if not pd.isna(row.iloc[col_idx]):
                                pop_val = str(row.iloc[col_idx]).replace(',', '').strip()
                                if pop_val.isdigit():
                                    population = int(pop_val)
                                    break
                        except:
                            continue
                    
                    record = GeoPoDe_PopulationRecord(
                        location_id=f"GEOPODE_{state_code}_{lga_code}" if lga_code else f"GEOPODE_{idx}",
                        state=state_name,
                        lga=lga_name,
                        population_total=population,
                        latitude=0.0,  # GeoPoDe data may not have coordinates
                        longitude=0.0,  # GeoPoDe data may not have coordinates
                        data_source="GeoPoDe",
                        collection_date=datetime(2025, 9, 18)  # Based on filename date
                    )
                    
                    # Only add records with valid state and population data
                    if state_name and population > 0:
                        records.append(record)
                    
                except Exception as e:
                    self.logger.warning(f"Error processing row {idx}: {e}")
                    continue
            
            self.logger.info(f"Successfully imported {len(records)} GeoPoDe population records")
            return records
            
        except Exception as e:
            self.logger.error(f"Error importing GeoPoDe population data: {e}")
            return []
    
    def import_grid3_health_facilities(self, file_path: Optional[Path] = None) -> List[GRID3_HealthFacility]:
        """
        Import GRID3 health facilities from CSV file
        
        Args:
            file_path: Path to CSV file (defaults to configured path)
            
        Returns:
            List[GRID3_HealthFacility]: List of health facility records
        """
        if file_path is None:
            file_path = RAW_DATA_DIR / GRID3_HEALTH_FACILITIES_FILE
        
        try:
            self.logger.info(f"Importing GRID3 health facilities from: {file_path}")
            
            # Read CSV file
            df = pd.read_csv(file_path)
            
            self.logger.info(f"Loaded {len(df)} health facility records")
            
            records = []
            
            for idx, row in df.iterrows():
                try:
                    record = GRID3_HealthFacility(
                        objectid=int(row.get('OBJECTID', 0)),
                        globalid=str(row.get('globalid', '')),
                        nhfr_uid=str(row.get('nhfr_uid', '')),
                        nhfr_facility_code=str(row.get('nhfr_facility_code', '')),
                        country=str(row.get('country', 'Nigeria')),
                        iso=str(row.get('iso', 'NGA')),
                        state=str(row.get('state', '')),
                        lga=str(row.get('lga', '')),
                        lga_name_disagreement=int(row.get('lga_name_disagreement', 0)),
                        ward=str(row.get('ward', '')),
                        ward_name_disagreement=int(row.get('ward_name_disagreement', 0)),
                        facility_name=str(row.get('facility_name', '')),
                        facility_name_source=str(row.get('facility_name_source', '')),
                        ownership=str(row.get('ownership', '')),
                        ownership_type=str(row.get('ownership_type', '')),
                        facility_level=str(row.get('facility_level', '')),
                        facility_level_option=str(row.get('facility_level_option', '')),
                        latitude=float(row.get('latitude', 0.0)),
                        longitude=float(row.get('longitude', 0.0)),
                        geocoordinates_source=str(row.get('geocoordinates_source', '')),
                        last_updated=self._safe_datetime_parse(row.get('last_updated')),
                        x=float(row.get('x', 0.0)),
                        y=float(row.get('y', 0.0))
                    )
                    records.append(record)
                    
                except Exception as e:
                    self.logger.warning(f"Error processing health facility row {idx}: {e}")
                    continue
            
            self.logger.info(f"Successfully imported {len(records)} GRID3 health facility records")
            return records
            
        except Exception as e:
            self.logger.error(f"Error importing GRID3 health facilities: {e}")
            return []
    
    def import_grid3_boundaries(self, file_path: Optional[Path] = None) -> List[GRID3_StateBoundary]:
        """
        Import GRID3 state boundaries from CSV file
        
        Args:
            file_path: Path to CSV file (defaults to configured path)
            
        Returns:
            List[GRID3_StateBoundary]: List of state boundary records
        """
        if file_path is None:
            file_path = RAW_DATA_DIR / GRID3_STATE_BOUNDARIES_FILE
        
        try:
            self.logger.info(f"Importing GRID3 state boundaries from: {file_path}")
            
            # Read CSV file
            df = pd.read_csv(file_path)
            
            self.logger.info(f"Loaded {len(df)} state boundary records")
            
            records = []
            
            for idx, row in df.iterrows():
                try:
                    record = GRID3_StateBoundary(
                        fid=int(row.get('FID', 0)),
                        globalid=str(row.get('globalid', '')),
                        uniq_id=int(row.get('uniq_id', 0)),
                        timestamp=self._safe_datetime_parse(row.get('timestamp')),
                        editor=str(row.get('editor', '')),
                        statename=str(row.get('statename', '')),
                        statecode=str(row.get('statecode', '')),
                        capcity=str(row.get('capcity', '')),  # Note: keeping original spelling
                        source=str(row.get('source', '')),
                        geozone=str(row.get('geozone', '')),
                        shape_area=float(row.get('Shape__Area', 0.0)),
                        shape_length=float(row.get('Shape__Length', 0.0)),
                        geometry=None  # Will be populated when loading as GeoDataFrame
                    )
                    records.append(record)
                    
                except Exception as e:
                    self.logger.warning(f"Error processing boundary row {idx}: {e}")
                    continue
            
            self.logger.info(f"Successfully imported {len(records)} GRID3 state boundary records")
            return records
            
        except Exception as e:
            self.logger.error(f"Error importing GRID3 state boundaries: {e}")
            return []
    
    def import_grid3_settlements(self, shapefile_dir: Optional[Path] = None) -> List[GRID3_Settlement]:
        """
        Import GRID3 settlements from shapefile directory
        
        Args:
            shapefile_dir: Path to shapefile directory (defaults to configured path)
            
        Returns:
            List[GRID3_Settlement]: List of settlement records
        """
        if shapefile_dir is None:
            shapefile_dir = RAW_DATA_DIR / GRID3_SETTLEMENTS_DIR
        
        try:
            self.logger.info(f"Importing GRID3 settlements from: {shapefile_dir}")
            
            # Find the .shp file in the directory
            shp_files = list(shapefile_dir.glob("*.shp"))
            if not shp_files:
                raise FileNotFoundError(f"No shapefile found in {shapefile_dir}")
            
            shp_file = shp_files[0]
            self.logger.info(f"Reading shapefile: {shp_file}")
            
            # Read shapefile using geopandas
            gdf = gpd.read_file(shp_file)
            
            self.logger.info(f"Loaded {len(gdf)} settlement records")
            self.logger.info(f"Columns: {list(gdf.columns)}")
            
            records = []
            
            for idx, row in gdf.iterrows():
                try:
                    # Extract coordinates from geometry
                    if row.geometry and hasattr(row.geometry, 'x'):
                        longitude = row.geometry.x
                        latitude = row.geometry.y
                    else:
                        longitude = 0.0
                        latitude = 0.0
                    
                    # Map shapefile columns to our data model based on actual GRID3 structure
                    record = GRID3_Settlement(
                        settlement_id=str(row.get('set_id', f'SETTLEMENT_{idx}')),
                        name=str(row.get('set_name', '')),
                        settlement_type=str(row.get('source', '')),  # Using source as settlement type
                        state=str(row.get('statename', '')),
                        lga=str(row.get('lganame', '')),
                        population_estimate=None,  # Not available in this shapefile
                        latitude=latitude,
                        longitude=longitude,
                        geometry=row.geometry
                    )
                    records.append(record)
                    
                except Exception as e:
                    self.logger.warning(f"Error processing settlement row {idx}: {e}")
                    continue
            
            self.logger.info(f"Successfully imported {len(records)} GRID3 settlement records")
            return records
            
        except Exception as e:
            self.logger.error(f"Error importing GRID3 settlements: {e}")
            return []
    
    def import_all_data(self) -> Dict[str, List[Any]]:
        """
        Import all data sources
        
        Returns:
            Dict[str, List[Any]]: Dictionary containing all imported data
        """
        self.logger.info("Starting import of all data sources...")
        
        results = {
            'population': self.import_geopode_population(),
            'health_facilities': self.import_grid3_health_facilities(),
            'state_boundaries': self.import_grid3_boundaries(),
            'settlements': self.import_grid3_settlements()
        }
        
        # Log summary
        total_records = sum(len(records) for records in results.values())
        self.logger.info(f"Import completed. Total records imported: {total_records}")
        
        for data_type, records in results.items():
            self.logger.info(f"  {data_type}: {len(records)} records")
        
        return results
    
    def get_data_summary(self) -> Dict[str, Dict[str, Any]]:
        """
        Get summary statistics of imported data
        
        Returns:
            Dict[str, Dict[str, Any]]: Summary statistics for each data type
        """
        summary = {}
        
        try:
            # Population data summary
            pop_data = self.import_geopode_population()
            if pop_data:
                summary['population'] = {
                    'count': len(pop_data),
                    'states': len(set(record.state for record in pop_data if record.state)),
                    'lgas': len(set(record.lga for record in pop_data if record.lga)),
                    'total_population': sum(record.population_total for record in pop_data)
                }
            
            # Health facilities summary
            health_data = self.import_grid3_health_facilities()
            if health_data:
                summary['health_facilities'] = {
                    'count': len(health_data),
                    'states': len(set(record.state for record in health_data if record.state)),
                    'facility_types': len(set(record.facility_level for record in health_data if record.facility_level)),
                    'ownership_types': len(set(record.ownership for record in health_data if record.ownership))
                }
            
            # State boundaries summary
            boundary_data = self.import_grid3_boundaries()
            if boundary_data:
                summary['state_boundaries'] = {
                    'count': len(boundary_data),
                    'states': [record.statename for record in boundary_data if record.statename]
                }
            
            # Settlements summary
            settlement_data = self.import_grid3_settlements()
            if settlement_data:
                summary['settlements'] = {
                    'count': len(settlement_data),
                    'states': len(set(record.state for record in settlement_data if record.state)),
                    'settlement_types': len(set(record.settlement_type for record in settlement_data if record.settlement_type))
                }
            
        except Exception as e:
            self.logger.error(f"Error generating data summary: {e}")
        
        return summary


if __name__ == "__main__":
    # Test the DataImporter
    importer = DataImporter()
    
    print("Testing DataImporter...")
    
    # Test individual imports
    print("\n1. Testing GRID3 health facilities import...")
    health_facilities = importer.import_grid3_health_facilities()
    print(f"Imported {len(health_facilities)} health facilities")
    if health_facilities:
        print(f"Sample facility: {health_facilities[0].facility_name} in {health_facilities[0].state}")
    
    print("\n2. Testing GRID3 state boundaries import...")
    boundaries = importer.import_grid3_boundaries()
    print(f"Imported {len(boundaries)} state boundaries")
    if boundaries:
        print(f"Sample state: {boundaries[0].statename} ({boundaries[0].statecode})")
    
    print("\n3. Testing GRID3 settlements import...")
    settlements = importer.import_grid3_settlements()
    print(f"Imported {len(settlements)} settlements")
    if settlements:
        print(f"Sample settlement: {settlements[0].name} in {settlements[0].state}")
    
    print("\n4. Testing GeoPoDe population import...")
    population = importer.import_geopode_population()
    print(f"Imported {len(population)} population records")
    
    print("\n5. Getting data summary...")
    summary = importer.get_data_summary()
    for data_type, stats in summary.items():
        print(f"{data_type}: {stats}")
    
    print("\nDataImporter test completed!")