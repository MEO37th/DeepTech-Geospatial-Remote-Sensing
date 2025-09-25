"""
DatabaseManager class for GeoPackage operations and spatial database management
"""

import geopandas as gpd
import pandas as pd
import sqlite3
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Tuple
from datetime import datetime
import json

try:
    from .config import (
        PROCESSED_DATA_DIR,
        NIGERIA_GEOSPATIAL_DATA_FILE,
        CRS_WGS84
    )
except ImportError:
    from config import (
        PROCESSED_DATA_DIR,
        NIGERIA_GEOSPATIAL_DATA_FILE,
        CRS_WGS84
    )


class DatabaseManager:
    """
    Manages GeoPackage database operations for Nigerian geospatial data
    """
    
    def __init__(self, db_path: Optional[Path] = None, logger: Optional[logging.Logger] = None):
        """
        Initialize DatabaseManager
        
        Args:
            db_path: Path to GeoPackage database file
            logger: Optional logger instance
        """
        self.logger = logger or self._setup_logger()
        self.db_path = db_path or (PROCESSED_DATA_DIR / NIGERIA_GEOSPATIAL_DATA_FILE)
        
        # Ensure database directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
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
    
    def create_database(self, overwrite: bool = False) -> bool:
        """
        Create a new GeoPackage database
        
        Args:
            overwrite: Whether to overwrite existing database
            
        Returns:
            bool: True if successful
        """
        try:
            if self.db_path.exists() and not overwrite:
                self.logger.info(f"Database already exists: {self.db_path}")
                return True
            
            if self.db_path.exists() and overwrite:
                self.db_path.unlink()
                self.logger.info(f"Removed existing database: {self.db_path}")
            
            # Create empty GeoPackage by creating a temporary GeoDataFrame and saving it
            temp_gdf = gpd.GeoDataFrame(
                {'id': [1], 'name': ['temp']}, 
                geometry=[gpd.points_from_xy([0], [0])[0]], 
                crs=CRS_WGS84
            )
            temp_gdf.to_file(self.db_path, layer='temp', driver='GPKG')
            
            # Remove the temporary layer
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DROP TABLE temp")
                conn.execute("DELETE FROM gpkg_contents WHERE table_name = 'temp'")
                conn.execute("DELETE FROM gpkg_geometry_columns WHERE table_name = 'temp'")
                conn.commit()
            
            self.logger.info(f"Created new GeoPackage database: {self.db_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error creating database: {e}")
            return False
    
    def list_layers(self) -> List[str]:
        """
        List all layers in the GeoPackage
        
        Returns:
            List[str]: List of layer names
        """
        try:
            if not self.db_path.exists():
                return []
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT table_name FROM gpkg_contents WHERE data_type = 'features'"
                )
                layers = [row[0] for row in cursor.fetchall()]
            
            return layers
            
        except Exception as e:
            self.logger.error(f"Error listing layers: {e}")
            return []
    
    def layer_exists(self, layer_name: str) -> bool:
        """
        Check if a layer exists in the database
        
        Args:
            layer_name: Name of the layer to check
            
        Returns:
            bool: True if layer exists
        """
        return layer_name in self.list_layers()
    
    def get_layer_info(self, layer_name: str) -> Dict[str, Any]:
        """
        Get information about a specific layer
        
        Args:
            layer_name: Name of the layer
            
        Returns:
            Dict[str, Any]: Layer information
        """
        try:
            if not self.layer_exists(layer_name):
                return {}
            
            with sqlite3.connect(self.db_path) as conn:
                # Get basic layer info
                cursor = conn.execute(
                    "SELECT * FROM gpkg_contents WHERE table_name = ?", 
                    (layer_name,)
                )
                content_info = cursor.fetchone()
                
                # Get geometry column info
                cursor = conn.execute(
                    "SELECT * FROM gpkg_geometry_columns WHERE table_name = ?", 
                    (layer_name,)
                )
                geom_info = cursor.fetchone()
                
                # Get feature count
                cursor = conn.execute(f"SELECT COUNT(*) FROM {layer_name}")
                feature_count = cursor.fetchone()[0]
                
                # Get column info
                cursor = conn.execute(f"PRAGMA table_info({layer_name})")
                columns = [row[1] for row in cursor.fetchall()]
            
            info = {
                'layer_name': layer_name,
                'feature_count': feature_count,
                'columns': columns,
                'geometry_column': geom_info[1] if geom_info else None,
                'geometry_type': geom_info[2] if geom_info else None,
                'srs_id': geom_info[3] if geom_info else None,
                'description': content_info[5] if content_info else None
            }
            
            return info
            
        except Exception as e:
            self.logger.error(f"Error getting layer info for {layer_name}: {e}")
            return {}
    
    def write_layer(self, gdf: gpd.GeoDataFrame, layer_name: str, 
                   overwrite: bool = True, description: str = None) -> bool:
        """
        Write a GeoDataFrame to the database as a layer
        
        Args:
            gdf: GeoDataFrame to write
            layer_name: Name of the layer
            overwrite: Whether to overwrite existing layer
            description: Optional layer description
            
        Returns:
            bool: True if successful
        """
        try:
            if gdf.empty:
                self.logger.warning(f"Empty GeoDataFrame provided for layer: {layer_name}")
                return False
            
            # Check if layer exists
            if self.layer_exists(layer_name) and not overwrite:
                self.logger.warning(f"Layer {layer_name} already exists and overwrite=False")
                return False
            
            # Ensure CRS is set
            if gdf.crs is None:
                gdf = gdf.set_crs(CRS_WGS84)
                self.logger.warning(f"No CRS set for layer {layer_name}, assuming WGS84")
            
            # Write to GeoPackage
            mode = 'w' if overwrite else 'a'
            gdf.to_file(self.db_path, layer=layer_name, driver='GPKG', mode=mode)
            
            # Add description if provided
            if description:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute(
                        "UPDATE gpkg_contents SET description = ? WHERE table_name = ?",
                        (description, layer_name)
                    )
                    conn.commit()
            
            self.logger.info(f"Written layer '{layer_name}': {len(gdf)} features")
            return True
            
        except Exception as e:
            self.logger.error(f"Error writing layer {layer_name}: {e}")
            return False
    
    def read_layer(self, layer_name: str, bbox: Optional[Tuple[float, float, float, float]] = None,
                  where: Optional[str] = None) -> gpd.GeoDataFrame:
        """
        Read a layer from the database
        
        Args:
            layer_name: Name of the layer to read
            bbox: Optional bounding box (minx, miny, maxx, maxy)
            where: Optional WHERE clause for filtering
            
        Returns:
            gpd.GeoDataFrame: The requested layer data
        """
        try:
            if not self.layer_exists(layer_name):
                self.logger.error(f"Layer {layer_name} does not exist")
                return gpd.GeoDataFrame()
            
            # Build query parameters
            kwargs = {'layer': layer_name}
            if bbox:
                kwargs['bbox'] = bbox
            if where:
                kwargs['where'] = where
            
            gdf = gpd.read_file(self.db_path, **kwargs)
            
            self.logger.info(f"Read layer '{layer_name}': {len(gdf)} features")
            return gdf
            
        except Exception as e:
            self.logger.error(f"Error reading layer {layer_name}: {e}")
            return gpd.GeoDataFrame()
    
    def delete_layer(self, layer_name: str) -> bool:
        """
        Delete a layer from the database
        
        Args:
            layer_name: Name of the layer to delete
            
        Returns:
            bool: True if successful
        """
        try:
            if not self.layer_exists(layer_name):
                self.logger.warning(f"Layer {layer_name} does not exist")
                return False
            
            with sqlite3.connect(self.db_path) as conn:
                # Drop the table
                conn.execute(f"DROP TABLE {layer_name}")
                
                # Remove from gpkg_contents
                conn.execute("DELETE FROM gpkg_contents WHERE table_name = ?", (layer_name,))
                
                # Remove from gpkg_geometry_columns
                conn.execute("DELETE FROM gpkg_geometry_columns WHERE table_name = ?", (layer_name,))
                
                conn.commit()
            
            self.logger.info(f"Deleted layer: {layer_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error deleting layer {layer_name}: {e}")
            return False
    
    def execute_spatial_query(self, query: str) -> pd.DataFrame:
        """
        Execute a spatial SQL query on the database
        
        Args:
            query: SQL query to execute
            
        Returns:
            pd.DataFrame: Query results
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                # Enable SpatiaLite extension for spatial operations
                conn.enable_load_extension(True)
                try:
                    conn.load_extension("mod_spatialite")
                except sqlite3.OperationalError:
                    # SpatiaLite not available, continue without spatial functions
                    pass
                
                result = pd.read_sql_query(query, conn)
            
            self.logger.info(f"Executed spatial query, returned {len(result)} rows")
            return result
            
        except Exception as e:
            self.logger.error(f"Error executing spatial query: {e}")
            return pd.DataFrame()
    
    def create_spatial_index(self, layer_name: str) -> bool:
        """
        Create a spatial index for a layer
        
        Args:
            layer_name: Name of the layer
            
        Returns:
            bool: True if successful
        """
        try:
            if not self.layer_exists(layer_name):
                self.logger.error(f"Layer {layer_name} does not exist")
                return False
            
            with sqlite3.connect(self.db_path) as conn:
                # GeoPackage automatically creates spatial indexes, but we can optimize
                conn.execute(f"CREATE INDEX IF NOT EXISTS idx_{layer_name}_geom ON {layer_name}(geom)")
                conn.commit()
            
            self.logger.info(f"Created spatial index for layer: {layer_name}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error creating spatial index for {layer_name}: {e}")
            return False
    
    def get_database_stats(self) -> Dict[str, Any]:
        """
        Get database statistics
        
        Returns:
            Dict[str, Any]: Database statistics
        """
        try:
            stats = {
                'database_path': str(self.db_path),
                'database_size_mb': self.db_path.stat().st_size / (1024 * 1024) if self.db_path.exists() else 0,
                'layers': {},
                'total_features': 0,
                'created_date': datetime.fromtimestamp(self.db_path.stat().st_ctime).isoformat() if self.db_path.exists() else None
            }
            
            layers = self.list_layers()
            for layer in layers:
                layer_info = self.get_layer_info(layer)
                stats['layers'][layer] = layer_info
                stats['total_features'] += layer_info.get('feature_count', 0)
            
            stats['layer_count'] = len(layers)
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Error getting database stats: {e}")
            return {}
    
    def backup_database(self, backup_path: Optional[Path] = None) -> Path:
        """
        Create a backup of the database
        
        Args:
            backup_path: Optional backup file path
            
        Returns:
            Path: Path to backup file
        """
        try:
            if backup_path is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = self.db_path.parent / f"{self.db_path.stem}_backup_{timestamp}.gpkg"
            
            if not self.db_path.exists():
                raise FileNotFoundError(f"Database does not exist: {self.db_path}")
            
            # Copy the database file
            import shutil
            shutil.copy2(self.db_path, backup_path)
            
            self.logger.info(f"Database backed up to: {backup_path}")
            return backup_path
            
        except Exception as e:
            self.logger.error(f"Error backing up database: {e}")
            raise
    
    def optimize_database(self) -> bool:
        """
        Optimize the database (vacuum, analyze)
        
        Returns:
            bool: True if successful
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                # Vacuum to reclaim space
                conn.execute("VACUUM")
                
                # Analyze to update statistics
                conn.execute("ANALYZE")
                
                conn.commit()
            
            self.logger.info("Database optimized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Error optimizing database: {e}")
            return False
    
    def export_layer_to_format(self, layer_name: str, output_path: Path, 
                              format_driver: str = "ESRI Shapefile") -> bool:
        """
        Export a layer to a different format
        
        Args:
            layer_name: Name of the layer to export
            output_path: Output file path
            format_driver: GDAL driver name for output format
            
        Returns:
            bool: True if successful
        """
        try:
            gdf = self.read_layer(layer_name)
            if gdf.empty:
                return False
            
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Export to specified format
            gdf.to_file(output_path, driver=format_driver)
            
            self.logger.info(f"Exported layer '{layer_name}' to {output_path} ({format_driver})")
            return True
            
        except Exception as e:
            self.logger.error(f"Error exporting layer {layer_name}: {e}")
            return False


if __name__ == "__main__":
    # Test the DatabaseManager
    db_manager = DatabaseManager()
    
    print("Testing DatabaseManager...")
    
    # Test database creation
    print("\n1. Testing database creation...")
    success = db_manager.create_database(overwrite=True)
    print(f"Database created: {success}")
    
    # Test layer operations with sample data
    print("\n2. Testing layer operations...")
    
    # Create sample GeoDataFrame
    sample_gdf = gpd.GeoDataFrame(
        {
            'name': ['Lagos', 'Abuja', 'Kano'],
            'population': [15000000, 3000000, 4000000],
            'state': ['Lagos', 'FCT', 'Kano']
        },
        geometry=gpd.points_from_xy([3.3792, 7.4951, 8.5919], [6.5244, 9.0579, 12.0022]),
        crs=CRS_WGS84
    )
    
    # Write layer
    success = db_manager.write_layer(sample_gdf, 'test_cities', description='Test cities data')
    print(f"Layer written: {success}")
    
    # List layers
    layers = db_manager.list_layers()
    print(f"Layers in database: {layers}")
    
    # Get layer info
    if layers:
        info = db_manager.get_layer_info(layers[0])
        print(f"Layer info: {info}")
    
    # Read layer back
    read_gdf = db_manager.read_layer('test_cities')
    print(f"Read layer: {len(read_gdf)} features")
    
    # Get database stats
    print("\n3. Testing database statistics...")
    stats = db_manager.get_database_stats()
    print(f"Database stats: {stats}")
    
    print("\nDatabaseManager test completed!")