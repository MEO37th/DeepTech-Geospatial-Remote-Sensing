"""
PopulationAnalyzer class for demographic analysis using GeoPoDe population data
"""

import pandas as pd
import geopandas as gpd
import numpy as np
import logging
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path

try:
    from .geospatial_processor import GeospatialProcessor
    from .models import GeoPoDe_PopulationRecord, LGA_AnalysisResult
except ImportError:
    from geospatial_processor import GeospatialProcessor
    from models import GeoPoDe_PopulationRecord, LGA_AnalysisResult


class PopulationAnalyzer:
    """
    Analyzes population data for Nigerian LGAs using GeoPoDe datasets
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize PopulationAnalyzer with optional logger"""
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
    
    def calculate_lga_areas(self, lga_boundaries_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Calculate area in square kilometers for LGA polygons
        
        Args:
            lga_boundaries_gdf: GeoDataFrame with LGA boundary polygons
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with Area_sqkm field added
        """
        try:
            if lga_boundaries_gdf.empty:
                self.logger.warning("Empty LGA boundaries GeoDataFrame provided")
                return lga_boundaries_gdf
            
            # Use the geospatial processor to calculate areas
            lga_with_areas = self.processor.calculate_area(lga_boundaries_gdf, 'Area_sqkm')
            
            self.logger.info(f"Calculated areas for {len(lga_with_areas)} LGAs")
            
            # Log area statistics
            if 'Area_sqkm' in lga_with_areas.columns:
                total_area = lga_with_areas['Area_sqkm'].sum()
                mean_area = lga_with_areas['Area_sqkm'].mean()
                min_area = lga_with_areas['Area_sqkm'].min()
                max_area = lga_with_areas['Area_sqkm'].max()
                
                self.logger.info(f"Area statistics - Total: {total_area:,.0f} km², "
                               f"Mean: {mean_area:,.0f} km², Range: {min_area:,.0f}-{max_area:,.0f} km²")
            
            return lga_with_areas
            
        except Exception as e:
            self.logger.error(f"Error calculating LGA areas: {e}")
            return lga_boundaries_gdf
    
    def aggregate_population_by_lga(self, population_records: List[GeoPoDe_PopulationRecord]) -> pd.DataFrame:
        """
        Aggregate population data by LGA
        
        Args:
            population_records: List of GeoPoDe population records
            
        Returns:
            pd.DataFrame: Aggregated population data by LGA
        """
        try:
            if not population_records:
                self.logger.warning("No population records provided")
                return pd.DataFrame()
            
            # Convert to DataFrame
            pop_data = []
            for record in population_records:
                pop_data.append({
                    'state_name': record.state,
                    'lga_name': record.lga,
                    'population_total': record.population_total,
                    'location_id': record.location_id
                })
            
            pop_df = pd.DataFrame(pop_data)
            
            # Aggregate by state and LGA
            aggregated = pop_df.groupby(['state_name', 'lga_name']).agg({
                'population_total': 'sum',
                'location_id': 'count'  # Count of records per LGA
            }).reset_index()
            
            # Rename count column
            aggregated = aggregated.rename(columns={'location_id': 'record_count'})
            
            self.logger.info(f"Aggregated population data for {len(aggregated)} LGAs across "
                           f"{aggregated['state_name'].nunique()} states")
            
            # Log population statistics
            total_pop = aggregated['population_total'].sum()
            mean_pop = aggregated['population_total'].mean()
            min_pop = aggregated['population_total'].min()
            max_pop = aggregated['population_total'].max()
            
            self.logger.info(f"Population statistics - Total: {total_pop:,}, "
                           f"Mean per LGA: {mean_pop:,.0f}, Range: {min_pop:,}-{max_pop:,}")
            
            return aggregated
            
        except Exception as e:
            self.logger.error(f"Error aggregating population by LGA: {e}")
            return pd.DataFrame()
    
    def calculate_population_density(self, lga_gdf: gpd.GeoDataFrame, 
                                   population_col: str = 'population_total',
                                   area_col: str = 'Area_sqkm') -> gpd.GeoDataFrame:
        """
        Calculate population density (population per square kilometer)
        
        Args:
            lga_gdf: GeoDataFrame with LGA data including population and area
            population_col: Name of population column
            area_col: Name of area column
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with Pop_Density field added
        """
        try:
            if lga_gdf.empty:
                return lga_gdf
            
            # Check required columns
            if population_col not in lga_gdf.columns:
                self.logger.error(f"Population column '{population_col}' not found")
                return lga_gdf
            
            if area_col not in lga_gdf.columns:
                self.logger.error(f"Area column '{area_col}' not found")
                return lga_gdf
            
            lga_with_density = lga_gdf.copy()
            
            # Calculate density, handling division by zero
            lga_with_density['Pop_Density'] = np.where(
                lga_with_density[area_col] > 0,
                lga_with_density[population_col] / lga_with_density[area_col],
                0
            )
            
            # Log density statistics
            density_stats = lga_with_density['Pop_Density'].describe()
            self.logger.info(f"Population density calculated for {len(lga_with_density)} LGAs")
            self.logger.info(f"Density statistics (people/km²) - Mean: {density_stats['mean']:.1f}, "
                           f"Median: {density_stats['50%']:.1f}, Max: {density_stats['max']:.1f}")
            
            # Identify high and low density areas
            high_density_threshold = density_stats['75%']  # Top 25%
            low_density_threshold = density_stats['25%']   # Bottom 25%
            
            high_density_count = (lga_with_density['Pop_Density'] >= high_density_threshold).sum()
            low_density_count = (lga_with_density['Pop_Density'] <= low_density_threshold).sum()
            
            self.logger.info(f"High density LGAs (≥{high_density_threshold:.1f} people/km²): {high_density_count}")
            self.logger.info(f"Low density LGAs (≤{low_density_threshold:.1f} people/km²): {low_density_count}")
            
            return lga_with_density
            
        except Exception as e:
            self.logger.error(f"Error calculating population density: {e}")
            return lga_gdf
    
    def create_population_statistics(self, lga_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """
        Create comprehensive population statistics
        
        Args:
            lga_gdf: GeoDataFrame with population and density data
            
        Returns:
            Dict[str, Any]: Dictionary of population statistics
        """
        try:
            if lga_gdf.empty:
                return {}
            
            stats = {}
            
            # Basic counts
            stats['total_lgas'] = len(lga_gdf)
            stats['total_states'] = lga_gdf['state_name'].nunique() if 'state_name' in lga_gdf.columns else 0
            
            # Population statistics
            if 'population_total' in lga_gdf.columns:
                pop_stats = lga_gdf['population_total'].describe()
                stats['population'] = {
                    'total': int(lga_gdf['population_total'].sum()),
                    'mean_per_lga': float(pop_stats['mean']),
                    'median_per_lga': float(pop_stats['50%']),
                    'min_per_lga': int(pop_stats['min']),
                    'max_per_lga': int(pop_stats['max']),
                    'std_per_lga': float(pop_stats['std'])
                }
            
            # Area statistics
            if 'Area_sqkm' in lga_gdf.columns:
                area_stats = lga_gdf['Area_sqkm'].describe()
                stats['area'] = {
                    'total_sqkm': float(lga_gdf['Area_sqkm'].sum()),
                    'mean_per_lga': float(area_stats['mean']),
                    'median_per_lga': float(area_stats['50%']),
                    'min_per_lga': float(area_stats['min']),
                    'max_per_lga': float(area_stats['max'])
                }
            
            # Density statistics
            if 'Pop_Density' in lga_gdf.columns:
                density_stats = lga_gdf['Pop_Density'].describe()
                stats['density'] = {
                    'mean_people_per_sqkm': float(density_stats['mean']),
                    'median_people_per_sqkm': float(density_stats['50%']),
                    'min_people_per_sqkm': float(density_stats['min']),
                    'max_people_per_sqkm': float(density_stats['max']),
                    'std_people_per_sqkm': float(density_stats['std'])
                }
                
                # Density categories
                high_density = lga_gdf['Pop_Density'] >= density_stats['75%']
                medium_density = (lga_gdf['Pop_Density'] >= density_stats['25%']) & \
                               (lga_gdf['Pop_Density'] < density_stats['75%'])
                low_density = lga_gdf['Pop_Density'] < density_stats['25%']
                
                stats['density_categories'] = {
                    'high_density_lgas': int(high_density.sum()),
                    'medium_density_lgas': int(medium_density.sum()),
                    'low_density_lgas': int(low_density.sum()),
                    'high_density_threshold': float(density_stats['75%']),
                    'low_density_threshold': float(density_stats['25%'])
                }
            
            # State-level aggregation
            if 'state_name' in lga_gdf.columns and 'population_total' in lga_gdf.columns:
                state_pop = lga_gdf.groupby('state_name')['population_total'].sum().sort_values(ascending=False)
                stats['top_states_by_population'] = state_pop.head(10).to_dict()
                
                if 'Pop_Density' in lga_gdf.columns:
                    state_density = lga_gdf.groupby('state_name')['Pop_Density'].mean().sort_values(ascending=False)
                    stats['top_states_by_density'] = state_density.head(10).to_dict()
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Error creating population statistics: {e}")
            return {}
    
    def identify_population_hotspots(self, lga_gdf: gpd.GeoDataFrame, 
                                   density_threshold: Optional[float] = None) -> gpd.GeoDataFrame:
        """
        Identify population hotspots (high density areas)
        
        Args:
            lga_gdf: GeoDataFrame with population density data
            density_threshold: Minimum density to be considered a hotspot (optional)
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame containing only hotspot LGAs
        """
        try:
            if lga_gdf.empty or 'Pop_Density' not in lga_gdf.columns:
                return gpd.GeoDataFrame()
            
            # Set threshold if not provided (use 75th percentile)
            if density_threshold is None:
                density_threshold = lga_gdf['Pop_Density'].quantile(0.75)
            
            # Filter hotspots
            hotspots = lga_gdf[lga_gdf['Pop_Density'] >= density_threshold].copy()
            
            # Add hotspot ranking
            hotspots = hotspots.sort_values('Pop_Density', ascending=False)
            hotspots['hotspot_rank'] = range(1, len(hotspots) + 1)
            
            self.logger.info(f"Identified {len(hotspots)} population hotspots "
                           f"(density ≥ {density_threshold:.1f} people/km²)")
            
            if len(hotspots) > 0:
                top_hotspot = hotspots.iloc[0]
                self.logger.info(f"Top hotspot: {top_hotspot.get('lga_name', 'Unknown')} "
                               f"({top_hotspot['Pop_Density']:.1f} people/km²)")
            
            return hotspots
            
        except Exception as e:
            self.logger.error(f"Error identifying population hotspots: {e}")
            return gpd.GeoDataFrame()
    
    def create_lga_analysis_results(self, lga_gdf: gpd.GeoDataFrame) -> List[LGA_AnalysisResult]:
        """
        Create LGA analysis result objects from processed data
        
        Args:
            lga_gdf: GeoDataFrame with complete LGA analysis data
            
        Returns:
            List[LGA_AnalysisResult]: List of analysis result objects
        """
        try:
            if lga_gdf.empty:
                return []
            
            results = []
            
            for _, row in lga_gdf.iterrows():
                result = LGA_AnalysisResult(
                    lga_name=str(row.get('lga_name', '')),
                    state_name=str(row.get('state_name', '')),
                    population_total=int(row.get('population_total', 0)),
                    area_sqkm=float(row.get('Area_sqkm', 0)),
                    pop_density=float(row.get('Pop_Density', 0)),
                    settlement_count=int(row.get('Settlement_Count', 0)),
                    health_facility_count=int(row.get('Health_Facility_Count', 0)),
                    geometry=row.get('geometry')
                )
                results.append(result)
            
            self.logger.info(f"Created {len(results)} LGA analysis result objects")
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error creating LGA analysis results: {e}")
            return []
    
    def generate_population_report(self, lga_gdf: gpd.GeoDataFrame) -> str:
        """
        Generate a comprehensive population analysis report
        
        Args:
            lga_gdf: GeoDataFrame with complete population analysis
            
        Returns:
            str: Formatted report text
        """
        try:
            stats = self.create_population_statistics(lga_gdf)
            
            report = []
            report.append("=" * 60)
            report.append("NIGERIA POPULATION ANALYSIS REPORT")
            report.append("=" * 60)
            report.append(f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
            report.append("")
            
            # Overview
            report.append("OVERVIEW")
            report.append("-" * 30)
            report.append(f"Total LGAs analyzed: {stats.get('total_lgas', 0):,}")
            report.append(f"States covered: {stats.get('total_states', 0)}")
            
            if 'population' in stats:
                pop = stats['population']
                report.append(f"Total population: {pop['total']:,}")
                report.append(f"Average population per LGA: {pop['mean_per_lga']:,.0f}")
            
            if 'area' in stats:
                area = stats['area']
                report.append(f"Total area: {area['total_sqkm']:,.0f} km²")
                report.append(f"Average area per LGA: {area['mean_per_lga']:,.0f} km²")
            
            report.append("")
            
            # Population Density Analysis
            if 'density' in stats:
                report.append("POPULATION DENSITY ANALYSIS")
                report.append("-" * 30)
                density = stats['density']
                report.append(f"Average density: {density['mean_people_per_sqkm']:.1f} people/km²")
                report.append(f"Median density: {density['median_people_per_sqkm']:.1f} people/km²")
                report.append(f"Highest density: {density['max_people_per_sqkm']:.1f} people/km²")
                report.append(f"Lowest density: {density['min_people_per_sqkm']:.1f} people/km²")
                
                if 'density_categories' in stats:
                    cat = stats['density_categories']
                    report.append("")
                    report.append("Density Categories:")
                    report.append(f"  High density LGAs: {cat['high_density_lgas']} "
                                f"(≥{cat['high_density_threshold']:.1f} people/km²)")
                    report.append(f"  Medium density LGAs: {cat['medium_density_lgas']}")
                    report.append(f"  Low density LGAs: {cat['low_density_lgas']} "
                                f"(≤{cat['low_density_threshold']:.1f} people/km²)")
                
                report.append("")
            
            # Top States
            if 'top_states_by_population' in stats:
                report.append("TOP STATES BY POPULATION")
                report.append("-" * 30)
                for i, (state, pop) in enumerate(stats['top_states_by_population'].items(), 1):
                    report.append(f"{i:2d}. {state}: {pop:,}")
                report.append("")
            
            if 'top_states_by_density' in stats:
                report.append("TOP STATES BY AVERAGE DENSITY")
                report.append("-" * 30)
                for i, (state, density) in enumerate(stats['top_states_by_density'].items(), 1):
                    report.append(f"{i:2d}. {state}: {density:.1f} people/km²")
                report.append("")
            
            return "\n".join(report)
            
        except Exception as e:
            self.logger.error(f"Error generating population report: {e}")
            return "Error generating report"


if __name__ == "__main__":
    # Test the PopulationAnalyzer
    analyzer = PopulationAnalyzer()
    
    print("Testing PopulationAnalyzer...")
    
    # Create sample data for testing
    print("\n1. Creating sample LGA data...")
    sample_lga_data = {
        'lga_name': ['Lagos Island', 'Kano Municipal', 'Abuja Municipal'],
        'state_name': ['Lagos', 'Kano', 'FCT'],
        'population_total': [500000, 800000, 1200000]
    }
    
    # Create sample geometries (simplified rectangles)
    from shapely.geometry import box
    geometries = [
        box(3.3, 6.4, 3.5, 6.6),  # Lagos Island
        box(8.4, 11.9, 8.7, 12.1),  # Kano Municipal  
        box(7.3, 8.9, 7.6, 9.1)   # Abuja Municipal
    ]
    
    sample_gdf = gpd.GeoDataFrame(sample_lga_data, geometry=geometries, crs='EPSG:4326')
    
    # Test area calculation
    print("\n2. Testing area calculation...")
    lga_with_areas = analyzer.calculate_lga_areas(sample_gdf)
    print(f"Areas calculated: {lga_with_areas['Area_sqkm'].tolist()}")
    
    # Test density calculation
    print("\n3. Testing density calculation...")
    lga_with_density = analyzer.calculate_population_density(lga_with_areas)
    print(f"Densities calculated: {lga_with_density['Pop_Density'].tolist()}")
    
    # Test statistics
    print("\n4. Testing statistics generation...")
    stats = analyzer.create_population_statistics(lga_with_density)
    print(f"Statistics keys: {list(stats.keys())}")
    
    # Test hotspot identification
    print("\n5. Testing hotspot identification...")
    hotspots = analyzer.identify_population_hotspots(lga_with_density)
    print(f"Hotspots identified: {len(hotspots)}")
    
    print("\nPopulationAnalyzer test completed!")