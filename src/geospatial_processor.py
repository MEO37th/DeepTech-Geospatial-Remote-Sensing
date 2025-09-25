"""
GeospatialProcessor for coordinate operations and spatial transformations
"""

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, Polygon
from shapely.ops import transform
import pyproj
from pyproj import CRS, Transformer
import logging
from typing import Optional, Union, Tuple
import numpy as np

try:
    from .interfaces import DataProcessorInterface
    from .config import CRS_WGS84, CRS_NIGERIA_UTM
except ImportError:
    from interfaces import DataProcessorInterface
    from config import CRS_WGS84, CRS_NIGERIA_UTM


class GeospatialProcessor(DataProcessorInterface):
    """
    Handles coordinate transformations, geometry validation, and spatial operations
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize GeospatialProcessor"""
        self.logger = logger or self._setup_logger()
        self.wgs84_crs = CRS.from_epsg(4326)  # WGS84
        self.utm_crs = CRS.from_epsg(32632)   # UTM Zone 32N for Nigeria
        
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
    
    def standardize_coordinates(self, data: gpd.GeoDataFrame, target_crs: str = CRS_WGS84) -> gpd.GeoDataFrame:
        """
        Standardize coordinate system for spatial data
        
        Args:
            data: GeoDataFrame to standardize
            target_crs: Target coordinate reference system
            
        Returns:
            gpd.GeoDataFrame: Data with standardized CRS
        """
        try:
            if data.crs is None:
                self.logger.warning("No CRS defined, assuming WGS84")
                data = data.set_crs(self.wgs84_crs)
            
            if data.crs != target_crs:
                self.logger.info(f"Transforming from {data.crs} to {target_crs}")
                data = data.to_crs(target_crs)
            
            return data
            
        except Exception as e:
            self.logger.error(f"Error standardizing coordinates: {e}")
            return data
    
    def validate_geometry(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Validate and repair geometries
        
        Args:
            gdf: GeoDataFrame with geometries to validate
            
        Returns:
            gpd.GeoDataFrame: Data with validated geometries
        """
        try:
            original_count = len(gdf)
            
            # Check for invalid geometries
            invalid_mask = ~gdf.geometry.is_valid
            invalid_count = invalid_mask.sum()
            
            if invalid_count > 0:
                self.logger.warning(f"Found {invalid_count} invalid geometries, attempting repair")
                
                # Attempt to repair invalid geometries using buffer(0)
                gdf.loc[invalid_mask, 'geometry'] = gdf.loc[invalid_mask, 'geometry'].buffer(0)
                
                # Check again after repair
                still_invalid = ~gdf.geometry.is_valid
                still_invalid_count = still_invalid.sum()
                
                if still_invalid_count > 0:
                    self.logger.warning(f"Could not repair {still_invalid_count} geometries, removing them")
                    gdf = gdf[~still_invalid]
                else:
                    self.logger.info(f"Successfully repaired {invalid_count} geometries")
            
            # Remove null geometries
            null_geom_mask = gdf.geometry.isnull()
            null_count = null_geom_mask.sum()
            
            if null_count > 0:
                self.logger.warning(f"Removing {null_count} records with null geometries")
                gdf = gdf[~null_geom_mask]
            
            final_count = len(gdf)
            if final_count < original_count:
                self.logger.info(f"Geometry validation: {original_count} -> {final_count} records")
            
            return gdf
            
        except Exception as e:
            self.logger.error(f"Error validating geometries: {e}")
            return gdf
    
    def calculate_area(self, gdf: gpd.GeoDataFrame, area_column: str = 'Area_sqkm') -> gpd.GeoDataFrame:
        """
        Calculate area in square kilometers
        
        Args:
            gdf: GeoDataFrame with polygon geometries
            area_column: Name of column to store area values
            
        Returns:
            gpd.GeoDataFrame: Data with area calculations
        """
        try:
            # Ensure we're working with a copy
            result_gdf = gdf.copy()
            
            # Convert to UTM for accurate area calculation
            if result_gdf.crs != self.utm_crs:
                self.logger.info("Converting to UTM for area calculation")
                utm_gdf = result_gdf.to_crs(self.utm_crs)
            else:
                utm_gdf = result_gdf
            
            # Calculate area in square meters, then convert to square kilometers
            areas_sqm = utm_gdf.geometry.area
            areas_sqkm = areas_sqm / 1_000_000  # Convert to km²
            
            # Add area column to original GeoDataFrame
            result_gdf[area_column] = areas_sqkm
            
            self.logger.info(f"Calculated areas: min={areas_sqkm.min():.2f} km², "
                           f"max={areas_sqkm.max():.2f} km², mean={areas_sqkm.mean():.2f} km²")
            
            return result_gdf
            
        except Exception as e:
            self.logger.error(f"Error calculating area: {e}")
            return gdf
    
    def create_points_from_coordinates(self, df: pd.DataFrame, 
                                     lat_col: str = 'latitude', 
                                     lon_col: str = 'longitude') -> gpd.GeoDataFrame:
        """
        Create point geometries from latitude/longitude coordinates
        
        Args:
            df: DataFrame with coordinate columns
            lat_col: Name of latitude column
            lon_col: Name of longitude column
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with point geometries
        """
        try:
            # Filter out invalid coordinates
            valid_coords = (
                df[lat_col].notna() & 
                df[lon_col].notna() & 
                (df[lat_col] != 0) & 
                (df[lon_col] != 0)
            )
            
            valid_df = df[valid_coords].copy()
            
            if len(valid_df) == 0:
                self.logger.warning("No valid coordinates found")
                return gpd.GeoDataFrame(df)
            
            # Create point geometries
            geometry = [Point(lon, lat) for lon, lat in zip(valid_df[lon_col], valid_df[lat_col])]
            
            # Create GeoDataFrame
            gdf = gpd.GeoDataFrame(valid_df, geometry=geometry, crs=self.wgs84_crs)
            
            self.logger.info(f"Created {len(gdf)} point geometries from coordinates")
            
            return gdf
            
        except Exception as e:
            self.logger.error(f"Error creating points from coordinates: {e}")
            return gpd.GeoDataFrame(df)
    
    def reproject_to_utm(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Reproject GeoDataFrame to UTM Zone 32N (suitable for Nigeria)
        
        Args:
            gdf: GeoDataFrame to reproject
            
        Returns:
            gpd.GeoDataFrame: Reprojected GeoDataFrame
        """
        try:
            if gdf.crs == self.utm_crs:
                return gdf
            
            utm_gdf = gdf.to_crs(self.utm_crs)
            self.logger.info(f"Reprojected to UTM Zone 32N: {len(utm_gdf)} features")
            
            return utm_gdf
            
        except Exception as e:
            self.logger.error(f"Error reprojecting to UTM: {e}")
            return gdf
    
    def reproject_to_wgs84(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Reproject GeoDataFrame to WGS84
        
        Args:
            gdf: GeoDataFrame to reproject
            
        Returns:
            gpd.GeoDataFrame: Reprojected GeoDataFrame
        """
        try:
            if gdf.crs == self.wgs84_crs:
                return gdf
            
            wgs84_gdf = gdf.to_crs(self.wgs84_crs)
            self.logger.info(f"Reprojected to WGS84: {len(wgs84_gdf)} features")
            
            return wgs84_gdf
            
        except Exception as e:
            self.logger.error(f"Error reprojecting to WGS84: {e}")
            return gdf
    
    def calculate_centroids(self, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Calculate centroids of polygon geometries
        
        Args:
            gdf: GeoDataFrame with polygon geometries
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with centroid geometries
        """
        try:
            result_gdf = gdf.copy()
            result_gdf['geometry'] = result_gdf.geometry.centroid
            
            self.logger.info(f"Calculated centroids for {len(result_gdf)} features")
            
            return result_gdf
            
        except Exception as e:
            self.logger.error(f"Error calculating centroids: {e}")
            return gdf
    
    def buffer_geometries(self, gdf: gpd.GeoDataFrame, 
                         distance: float, 
                         distance_unit: str = 'meters') -> gpd.GeoDataFrame:
        """
        Create buffer around geometries
        
        Args:
            gdf: GeoDataFrame with geometries
            distance: Buffer distance
            distance_unit: Unit of distance ('meters' or 'degrees')
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with buffered geometries
        """
        try:
            result_gdf = gdf.copy()
            
            if distance_unit == 'meters':
                # Convert to UTM for accurate distance buffering
                if result_gdf.crs != self.utm_crs:
                    result_gdf = result_gdf.to_crs(self.utm_crs)
                
                result_gdf['geometry'] = result_gdf.geometry.buffer(distance)
                
                # Convert back to original CRS if needed
                if gdf.crs != self.utm_crs:
                    result_gdf = result_gdf.to_crs(gdf.crs)
            else:
                # Buffer in degrees (for WGS84)
                result_gdf['geometry'] = result_gdf.geometry.buffer(distance)
            
            self.logger.info(f"Created {distance} {distance_unit} buffer around {len(result_gdf)} features")
            
            return result_gdf
            
        except Exception as e:
            self.logger.error(f"Error creating buffer: {e}")
            return gdf
    
    def get_bounds(self, gdf: gpd.GeoDataFrame) -> Tuple[float, float, float, float]:
        """
        Get bounding box of GeoDataFrame
        
        Args:
            gdf: GeoDataFrame
            
        Returns:
            Tuple[float, float, float, float]: (minx, miny, maxx, maxy)
        """
        try:
            bounds = gdf.total_bounds
            self.logger.info(f"Bounds: ({bounds[0]:.6f}, {bounds[1]:.6f}, {bounds[2]:.6f}, {bounds[3]:.6f})")
            return tuple(bounds)
            
        except Exception as e:
            self.logger.error(f"Error getting bounds: {e}")
            return (0.0, 0.0, 0.0, 0.0)


if __name__ == "__main__":
    # Test the GeospatialProcessor
    processor = GeospatialProcessor()
    
    print("Testing GeospatialProcessor...")
    
    # Test with sample data
    print("\n1. Testing coordinate standardization...")
    
    # Create sample GeoDataFrame
    sample_data = {
        'name': ['Point A', 'Point B', 'Point C'],
        'value': [1, 2, 3]
    }
    
    # Create points in WGS84
    points = [Point(3.3792, 6.5244), Point(7.4951, 9.0579), Point(8.5919, 12.0022)]
    sample_gdf = gpd.GeoDataFrame(sample_data, geometry=points, crs='EPSG:4326')
    
    print(f"Original CRS: {sample_gdf.crs}")
    
    # Test coordinate standardization
    standardized = processor.standardize_coordinates(sample_gdf)
    print(f"Standardized CRS: {standardized.crs}")
    
    # Test area calculation (create simple polygons)
    print("\n2. Testing area calculation...")
    
    # Create sample polygons
    poly1 = Polygon([(3.0, 6.0), (4.0, 6.0), (4.0, 7.0), (3.0, 7.0)])
    poly2 = Polygon([(7.0, 9.0), (8.0, 9.0), (8.0, 10.0), (7.0, 10.0)])
    
    poly_data = {
        'name': ['Polygon A', 'Polygon B'],
        'type': ['Urban', 'Rural']
    }
    
    poly_gdf = gpd.GeoDataFrame(poly_data, geometry=[poly1, poly2], crs='EPSG:4326')
    
    with_area = processor.calculate_area(poly_gdf)
    print(f"Areas calculated: {with_area['Area_sqkm'].tolist()}")
    
    # Test geometry validation
    print("\n3. Testing geometry validation...")
    validated = processor.validate_geometry(poly_gdf)
    print(f"Validation completed: {len(validated)} valid geometries")
    
    # Test coordinate point creation
    print("\n4. Testing point creation from coordinates...")
    coord_df = pd.DataFrame({
        'name': ['Lagos', 'Abuja', 'Kano'],
        'latitude': [6.5244, 9.0579, 12.0022],
        'longitude': [3.3792, 7.4951, 8.5919]
    })
    
    points_gdf = processor.create_points_from_coordinates(coord_df)
    print(f"Created {len(points_gdf)} points from coordinates")
    
    print("\nGeospatialProcessor test completed!")