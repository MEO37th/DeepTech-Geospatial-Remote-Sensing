"""
Base interfaces and abstract classes for the Nigeria Population Analysis system
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import pandas as pd
import geopandas as gpd
from pathlib import Path

try:
    from .models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_StateBoundary,
        GRID3_Settlement,
        LGA_AnalysisResult
    )
except ImportError:
    from models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_StateBoundary,
        GRID3_Settlement,
        LGA_AnalysisResult
    )


class DataImporterInterface(ABC):
    """Abstract interface for data import operations"""
    
    @abstractmethod
    def import_geopode_population(self, file_path: Path) -> List[GeoPoDe_PopulationRecord]:
        """Import GeoPoDe population data from Excel file"""
        pass
    
    @abstractmethod
    def import_grid3_health_facilities(self, file_path: Path) -> List[GRID3_HealthFacility]:
        """Import GRID3 health facilities from CSV file"""
        pass
    
    @abstractmethod
    def import_grid3_boundaries(self, file_path: Path) -> List[GRID3_StateBoundary]:
        """Import GRID3 state boundaries from CSV file"""
        pass
    
    @abstractmethod
    def import_grid3_settlements(self, shapefile_dir: Path) -> List[GRID3_Settlement]:
        """Import GRID3 settlements from shapefile directory"""
        pass


class DataProcessorInterface(ABC):
    """Abstract interface for data processing operations"""
    
    @abstractmethod
    def standardize_coordinates(self, data: gpd.GeoDataFrame, target_crs: str) -> gpd.GeoDataFrame:
        """Standardize coordinate system for spatial data"""
        pass
    
    @abstractmethod
    def validate_geometry(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Validate and repair geometries"""
        pass
    
    @abstractmethod
    def calculate_area(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Calculate area in square kilometers"""
        pass


class SpatialAnalyzerInterface(ABC):
    """Abstract interface for spatial analysis operations"""
    
    @abstractmethod
    def spatial_join(self, left_gdf: gpd.GeoDataFrame, right_gdf: gpd.GeoDataFrame, 
                    how: str = "inner", predicate: str = "intersects") -> gpd.GeoDataFrame:
        """Perform spatial join between two GeoDataFrames"""
        pass
    
    @abstractmethod
    def count_points_in_polygons(self, polygons: gpd.GeoDataFrame, 
                                points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """Count points within each polygon"""
        pass
    
    @abstractmethod
    def calculate_population_density(self, gdf: gpd.GeoDataFrame, 
                                   population_col: str, area_col: str) -> gpd.GeoDataFrame:
        """Calculate population density"""
        pass


class MapGeneratorInterface(ABC):
    """Abstract interface for map generation"""
    
    @abstractmethod
    def create_choropleth_map(self, gdf: gpd.GeoDataFrame, column: str, 
                             title: str, colormap: str = "YlOrRd", 
                             classes: int = 7) -> Any:
        """Create a choropleth map"""
        pass
    
    @abstractmethod
    def add_map_elements(self, ax: Any, title: str, add_legend: bool = True, 
                        add_scalebar: bool = True, add_north_arrow: bool = True) -> Any:
        """Add essential map elements"""
        pass
    
    @abstractmethod
    def export_map(self, figure: Any, output_path: Path, dpi: int = 300) -> None:
        """Export map to file"""
        pass


class DataExporterInterface(ABC):
    """Abstract interface for data export operations"""
    
    @abstractmethod
    def export_to_shapefile(self, gdf: gpd.GeoDataFrame, output_path: Path) -> None:
        """Export GeoDataFrame to shapefile"""
        pass
    
    @abstractmethod
    def export_to_geopackage(self, gdf: gpd.GeoDataFrame, output_path: Path, 
                            layer_name: str = "data") -> None:
        """Export GeoDataFrame to GeoPackage"""
        pass
    
    @abstractmethod
    def export_to_csv(self, df: pd.DataFrame, output_path: Path) -> None:
        """Export DataFrame to CSV"""
        pass


class DataValidatorInterface(ABC):
    """Abstract interface for data validation"""
    
    @abstractmethod
    def validate_coordinates(self, df: pd.DataFrame, lat_col: str, lon_col: str) -> Dict[str, Any]:
        """Validate coordinate data"""
        pass
    
    @abstractmethod
    def validate_required_fields(self, df: pd.DataFrame, required_fields: List[str]) -> Dict[str, Any]:
        """Validate that required fields are present and not null"""
        pass
    
    @abstractmethod
    def validate_data_types(self, df: pd.DataFrame, type_mapping: Dict[str, type]) -> Dict[str, Any]:
        """Validate data types"""
        pass