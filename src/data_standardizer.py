"""
DataStandardizer class for format conversion and data normalization
"""

import pandas as pd
import geopandas as gpd
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
import sqlite3
from datetime import datetime

try:
    from .config import (
        PROCESSED_DATA_DIR,
        CRS_WGS84,
        NIGERIA_GEOSPATIAL_DATA_FILE,
        NIGERIA_TABULAR_DATA_FILE
    )
    from .geospatial_processor import GeospatialProcessor
except ImportError:
    from config import (
        PROCESSED_DATA_DIR,
        CRS_WGS84,
        NIGERIA_GEOSPATIAL_DATA_FILE,
        NIGERIA_TABULAR_DATA_FILE
    )
    from geospatial_processor import GeospatialProcessor


class DataStandardizer:
    """
    Handles data format conversion and standardization for Nigerian geospatial datasets
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize DataStandardizer with optional logger"""
        self.logger = logger or self._setup_logger()
        self.processor = GeospatialProcessor(logger)
        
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
    
    def standardize_column_names(self, df: pd.DataFrame, column_mapping: Dict[str, str]) -> pd.DataFrame:
        """
        Standardize column names using provided mapping
        
        Args:
            df: DataFrame to standardize
            column_mapping: Dictionary mapping old names to new names
            
        Returns:
            pd.DataFrame: DataFrame with standardized column names
        """
        try:
            df_standardized = df.copy()
            
            # Apply column mapping
            for old_name, new_name in column_mapping.items():
                if old_name in df_standardized.columns:
                    df_standardized = df_standardized.rename(columns={old_name: new_name})
                    self.logger.debug(f"Renamed column: {old_name} -> {new_name}")
            
            # Clean column names (remove spaces, special characters)
            cleaned_columns = {}
            for col in df_standardized.columns:
                clean_col = str(col).strip().replace(' ', '_').replace('-', '_')
                clean_col = ''.join(c for c in clean_col if c.isalnum() or c == '_')
                if clean_col != col:
                    cleaned_columns[col] = clean_col
            
            if cleaned_columns:
                df_standardized = df_standardized.rename(columns=cleaned_columns)
                self.logger.info(f"Cleaned {len(cleaned_columns)} column names")
            
            return df_standardized
            
        except Exception as e:
            self.logger.error(f"Error standardizing column names: {e}")
            return df
    
    def normalize_state_names(self, df: pd.DataFrame, state_column: str) -> pd.DataFrame:
        """
        Normalize Nigerian state names to standard format
        
        Args:
            df: DataFrame containing state names
            state_column: Name of the state column
            
        Returns:
            pd.DataFrame: DataFrame with normalized state names
        """
        try:
            if state_column not in df.columns:
                self.logger.warning(f"State column '{state_column}' not found")
                return df
            
            df_normalized = df.copy()
            
            # State name normalization mapping
            state_mapping = {
                'fct': 'FCT',
                'federal capital territory': 'FCT',
                'cross river': 'Cross River',
                'akwa ibom': 'Akwa Ibom',
                'rivers': 'Rivers',
                'bayelsa': 'Bayelsa',
                'delta': 'Delta',
                'edo': 'Edo',
                'ondo': 'Ondo',
                'ekiti': 'Ekiti',
                'osun': 'Osun',
                'oyo': 'Oyo',
                'ogun': 'Ogun',
                'lagos': 'Lagos',
                'kwara': 'Kwara',
                'kogi': 'Kogi',
                'benue': 'Benue',
                'plateau': 'Plateau',
                'nasarawa': 'Nasarawa',
                'niger': 'Niger',
                'kaduna': 'Kaduna',
                'kebbi': 'Kebbi',
                'sokoto': 'Sokoto',
                'zamfara': 'Zamfara',
                'katsina': 'Katsina',
                'kano': 'Kano',
                'jigawa': 'Jigawa',
                'bauchi': 'Bauchi',
                'gombe': 'Gombe',
                'yobe': 'Yobe',
                'borno': 'Borno',
                'adamawa': 'Adamawa',
                'taraba': 'Taraba',
                'enugu': 'Enugu',
                'ebonyi': 'Ebonyi',
                'anambra': 'Anambra',
                'imo': 'Imo',
                'abia': 'Abia'
            }
            
            # Apply normalization
            def normalize_state(state_name):
                if pd.isna(state_name):
                    return state_name
                
                state_str = str(state_name).strip().lower()
                return state_mapping.get(state_str, str(state_name).strip().title())
            
            df_normalized[state_column] = df_normalized[state_column].apply(normalize_state)
            
            self.logger.info(f"Normalized state names in column '{state_column}'")
            
            return df_normalized
            
        except Exception as e:
            self.logger.error(f"Error normalizing state names: {e}")
            return df
    
    def convert_to_geopackage(self, data_dict: Dict[str, gpd.GeoDataFrame], 
                             output_path: Optional[Path] = None) -> Path:
        """
        Convert multiple GeoDataFrames to GeoPackage format
        
        Args:
            data_dict: Dictionary of layer_name -> GeoDataFrame
            output_path: Output file path (optional)
            
        Returns:
            Path: Path to created GeoPackage file
        """
        try:
            if output_path is None:
                output_path = PROCESSED_DATA_DIR / NIGERIA_GEOSPATIAL_DATA_FILE
            
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Remove existing file if it exists
            if output_path.exists():
                output_path.unlink()
            
            layers_written = 0
            
            for layer_name, gdf in data_dict.items():
                if gdf.empty:
                    self.logger.warning(f"Skipping empty layer: {layer_name}")
                    continue
                
                # Ensure geometry column exists and is valid
                if 'geometry' not in gdf.columns:
                    self.logger.warning(f"No geometry column in layer: {layer_name}")
                    continue
                
                # Standardize CRS
                gdf_standardized = self.processor.standardize_coordinates(gdf, CRS_WGS84)
                
                # Validate geometries
                gdf_validated = self.processor.validate_geometry(gdf_standardized)
                
                if gdf_validated.empty:
                    self.logger.warning(f"No valid geometries in layer: {layer_name}")
                    continue
                
                # Write to GeoPackage
                gdf_validated.to_file(output_path, layer=layer_name, driver="GPKG")
                layers_written += 1
                
                self.logger.info(f"Written layer '{layer_name}': {len(gdf_validated)} features")
            
            self.logger.info(f"GeoPackage created: {output_path} ({layers_written} layers)")
            
            return output_path
            
        except Exception as e:
            self.logger.error(f"Error creating GeoPackage: {e}")
            raise
    
    def convert_to_shapefile(self, gdf: gpd.GeoDataFrame, output_path: Path) -> Path:
        """
        Convert GeoDataFrame to Shapefile format
        
        Args:
            gdf: GeoDataFrame to convert
            output_path: Output shapefile path
            
        Returns:
            Path: Path to created shapefile
        """
        try:
            if gdf.empty:
                self.logger.warning("Empty GeoDataFrame provided for shapefile conversion")
                return output_path
            
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Standardize CRS
            gdf_standardized = self.processor.standardize_coordinates(gdf, CRS_WGS84)
            
            # Validate geometries
            gdf_validated = self.processor.validate_geometry(gdf_standardized)
            
            # Truncate column names for shapefile compatibility (10 character limit)
            gdf_truncated = gdf_validated.copy()
            column_mapping = {}
            
            for col in gdf_truncated.columns:
                if col != 'geometry' and len(col) > 10:
                    truncated = col[:10]
                    # Ensure uniqueness
                    counter = 1
                    while truncated in column_mapping.values():
                        truncated = col[:8] + f"{counter:02d}"
                        counter += 1
                    column_mapping[col] = truncated
            
            if column_mapping:
                gdf_truncated = gdf_truncated.rename(columns=column_mapping)
                self.logger.info(f"Truncated {len(column_mapping)} column names for shapefile compatibility")
            
            # Write shapefile
            gdf_truncated.to_file(output_path, driver="ESRI Shapefile")
            
            self.logger.info(f"Shapefile created: {output_path} ({len(gdf_truncated)} features)")
            
            return output_path
            
        except Exception as e:
            self.logger.error(f"Error creating shapefile: {e}")
            raise
    
    def convert_to_csv(self, df: pd.DataFrame, output_path: Optional[Path] = None, 
                      include_geometry: bool = False) -> Path:
        """
        Convert DataFrame to CSV format
        
        Args:
            df: DataFrame to convert
            output_path: Output CSV path (optional)
            include_geometry: Whether to include geometry as WKT
            
        Returns:
            Path: Path to created CSV file
        """
        try:
            if output_path is None:
                output_path = PROCESSED_DATA_DIR / NIGERIA_TABULAR_DATA_FILE
            
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            df_export = df.copy()
            
            # Handle geometry column
            if isinstance(df, gpd.GeoDataFrame) and 'geometry' in df.columns:
                if include_geometry:
                    # Convert geometry to WKT format
                    df_export['geometry_wkt'] = df_export.geometry.to_wkt()
                
                # Remove geometry column (can't be saved to CSV)
                df_export = df_export.drop(columns=['geometry'])
            
            # Convert datetime columns to strings
            for col in df_export.columns:
                if df_export[col].dtype == 'datetime64[ns]':
                    df_export[col] = df_export[col].dt.strftime('%Y-%m-%d %H:%M:%S')
            
            # Write CSV
            df_export.to_csv(output_path, index=False, encoding='utf-8')
            
            self.logger.info(f"CSV created: {output_path} ({len(df_export)} records)")
            
            return output_path
            
        except Exception as e:
            self.logger.error(f"Error creating CSV: {e}")
            raise
    
    def standardize_data_types(self, df: pd.DataFrame, type_mapping: Dict[str, str]) -> pd.DataFrame:
        """
        Standardize data types according to mapping
        
        Args:
            df: DataFrame to standardize
            type_mapping: Dictionary mapping column names to target types
            
        Returns:
            pd.DataFrame: DataFrame with standardized types
        """
        try:
            df_standardized = df.copy()
            
            for column, target_type in type_mapping.items():
                if column not in df_standardized.columns:
                    continue
                
                try:
                    if target_type == 'int':
                        df_standardized[column] = pd.to_numeric(df_standardized[column], errors='coerce').astype('Int64')
                    elif target_type == 'float':
                        df_standardized[column] = pd.to_numeric(df_standardized[column], errors='coerce')
                    elif target_type == 'string':
                        df_standardized[column] = df_standardized[column].astype(str)
                    elif target_type == 'datetime':
                        df_standardized[column] = pd.to_datetime(df_standardized[column], errors='coerce')
                    elif target_type == 'category':
                        df_standardized[column] = df_standardized[column].astype('category')
                    
                    self.logger.debug(f"Converted column '{column}' to {target_type}")
                    
                except Exception as e:
                    self.logger.warning(f"Could not convert column '{column}' to {target_type}: {e}")
            
            return df_standardized
            
        except Exception as e:
            self.logger.error(f"Error standardizing data types: {e}")
            return df
    
    def create_unified_dataset(self, population_gdf: gpd.GeoDataFrame, 
                              facilities_gdf: gpd.GeoDataFrame,
                              boundaries_gdf: gpd.GeoDataFrame,
                              settlements_gdf: gpd.GeoDataFrame) -> Dict[str, gpd.GeoDataFrame]:
        """
        Create unified, standardized datasets from all input data
        
        Args:
            population_gdf: Population data as GeoDataFrame
            facilities_gdf: Health facilities GeoDataFrame
            boundaries_gdf: Administrative boundaries GeoDataFrame
            settlements_gdf: Settlements GeoDataFrame
            
        Returns:
            Dict[str, gpd.GeoDataFrame]: Dictionary of standardized datasets
        """
        try:
            unified_data = {}
            
            # Standardize population data
            if not population_gdf.empty:
                pop_standardized = self.standardize_column_names(
                    population_gdf, 
                    {'state': 'state_name', 'lga': 'lga_name'}
                )
                pop_standardized = self.normalize_state_names(pop_standardized, 'state_name')
                unified_data['population'] = pop_standardized
                self.logger.info(f"Standardized population data: {len(pop_standardized)} records")
            
            # Standardize health facilities
            if not facilities_gdf.empty:
                facilities_standardized = self.standardize_column_names(
                    facilities_gdf,
                    {'state': 'state_name', 'lga': 'lga_name', 'facility_name': 'name'}
                )
                facilities_standardized = self.normalize_state_names(facilities_standardized, 'state_name')
                unified_data['health_facilities'] = facilities_standardized
                self.logger.info(f"Standardized health facilities: {len(facilities_standardized)} records")
            
            # Standardize boundaries
            if not boundaries_gdf.empty:
                boundaries_standardized = self.standardize_column_names(
                    boundaries_gdf,
                    {'statename': 'state_name', 'statecode': 'state_code'}
                )
                boundaries_standardized = self.normalize_state_names(boundaries_standardized, 'state_name')
                unified_data['administrative_boundaries'] = boundaries_standardized
                self.logger.info(f"Standardized boundaries: {len(boundaries_standardized)} records")
            
            # Standardize settlements
            if not settlements_gdf.empty:
                settlements_standardized = self.standardize_column_names(
                    settlements_gdf,
                    {'statename': 'state_name', 'lganame': 'lga_name', 'set_name': 'name'}
                )
                settlements_standardized = self.normalize_state_names(settlements_standardized, 'state_name')
                unified_data['settlements'] = settlements_standardized
                self.logger.info(f"Standardized settlements: {len(settlements_standardized)} records")
            
            return unified_data
            
        except Exception as e:
            self.logger.error(f"Error creating unified dataset: {e}")
            return {}
    
    def export_all_formats(self, unified_data: Dict[str, gpd.GeoDataFrame]) -> Dict[str, Path]:
        """
        Export unified data to all supported formats
        
        Args:
            unified_data: Dictionary of standardized GeoDataFrames
            
        Returns:
            Dict[str, Path]: Dictionary of format -> output path
        """
        try:
            output_paths = {}
            
            # Export to GeoPackage
            geopackage_path = self.convert_to_geopackage(unified_data)
            output_paths['geopackage'] = geopackage_path
            
            # Export main datasets to Shapefile
            for layer_name, gdf in unified_data.items():
                if not gdf.empty and 'geometry' in gdf.columns:
                    shp_path = PROCESSED_DATA_DIR / f"{layer_name}.shp"
                    self.convert_to_shapefile(gdf, shp_path)
                    output_paths[f'shapefile_{layer_name}'] = shp_path
            
            # Export combined tabular data to CSV
            combined_df = pd.DataFrame()
            
            for layer_name, gdf in unified_data.items():
                if not gdf.empty:
                    # Add layer identifier
                    df_layer = gdf.copy()
                    df_layer['data_source'] = layer_name
                    
                    # Remove geometry for CSV
                    if 'geometry' in df_layer.columns:
                        df_layer = df_layer.drop(columns=['geometry'])
                    
                    combined_df = pd.concat([combined_df, df_layer], ignore_index=True, sort=False)
            
            if not combined_df.empty:
                csv_path = self.convert_to_csv(combined_df)
                output_paths['csv'] = csv_path
            
            self.logger.info(f"Exported data to {len(output_paths)} formats")
            
            return output_paths
            
        except Exception as e:
            self.logger.error(f"Error exporting all formats: {e}")
            return {}


if __name__ == "__main__":
    # Test the DataStandardizer
    standardizer = DataStandardizer()
    
    print("Testing DataStandardizer...")
    
    # Test column name standardization
    print("\n1. Testing column standardization...")
    sample_df = pd.DataFrame({
        'State Name': ['Lagos', 'Kano'],
        'LGA-Name': ['Lagos Island', 'Kano Municipal'],
        'Population Count': [100000, 200000]
    })
    
    column_mapping = {
        'State Name': 'state_name',
        'LGA-Name': 'lga_name',
        'Population Count': 'population_total'
    }
    
    standardized = standardizer.standardize_column_names(sample_df, column_mapping)
    print(f"Original columns: {list(sample_df.columns)}")
    print(f"Standardized columns: {list(standardized.columns)}")
    
    # Test state name normalization
    print("\n2. Testing state normalization...")
    normalized = standardizer.normalize_state_names(standardized, 'state_name')
    print(f"Normalized states: {normalized['state_name'].tolist()}")
    
    print("\nDataStandardizer test completed!")