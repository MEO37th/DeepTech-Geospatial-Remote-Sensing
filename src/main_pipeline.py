"""
Main analysis pipeline for Nigeria Population Analysis
"""

import logging
import sys
from pathlib import Path
from typing import Dict, Any, Optional
import pandas as pd
import geopandas as gpd
from datetime import datetime

try:
    from .data_organizer import DataOrganizer
    from .data_importer import DataImporter
    from .data_validator import DataValidator
    from .geospatial_processor import GeospatialProcessor
    from .spatial_analyzer import SpatialAnalyzer
    from .map_generator import MapGenerator
    from .config import (
        PROCESSED_DATA_DIR,
        FINAL_MAPS_DIR,
        MAP_DOCUMENTS_DIR,
        RAW_DATA_DIR,
        GRID3_LGA_BOUNDARIES_DIR,
        GRID3_LGA_BOUNDARIES_FILE,
        LGA_FINAL_DATA_FILE,
        NIGERIA_GEOSPATIAL_DATA_FILE,
        NIGERIA_TABULAR_DATA_FILE,
        NIGERIA_POPULATION_DENSITY_MAP_FILE
    )
except ImportError:
    from data_organizer import DataOrganizer
    from data_importer import DataImporter
    from data_validator import DataValidator
    from geospatial_processor import GeospatialProcessor
    from spatial_analyzer import SpatialAnalyzer
    from map_generator import MapGenerator
    from config import (
        PROCESSED_DATA_DIR,
        FINAL_MAPS_DIR,
        MAP_DOCUMENTS_DIR,
        LGA_FINAL_DATA_FILE,
        NIGERIA_GEOSPATIAL_DATA_FILE,
        NIGERIA_TABULAR_DATA_FILE,
        NIGERIA_POPULATION_DENSITY_MAP_FILE
    )


class NigeriaPopulationAnalysisPipeline:
    """
    Main pipeline for Nigeria Population Analysis
    """
    
    def __init__(self, log_level: str = "INFO"):
        """Initialize the analysis pipeline"""
        self.logger = self._setup_logger(log_level)
        
        # Initialize components
        self.organizer = DataOrganizer(self.logger)
        self.importer = DataImporter(self.logger)
        self.validator = DataValidator(self.logger)
        self.processor = GeospatialProcessor(self.logger)
        self.analyzer = SpatialAnalyzer(self.logger)
        self.map_generator = MapGenerator(self.logger)
        
        # Pipeline state
        self.pipeline_results = {}
        
    def _setup_logger(self, log_level: str) -> logging.Logger:
        """Setup pipeline logger"""
        logger = logging.getLogger("NigeriaPopulationAnalysis")
        logger.setLevel(getattr(logging, log_level.upper()))
        
        if not logger.handlers:
            # Console handler
            console_handler = logging.StreamHandler(sys.stdout)
            console_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            console_handler.setFormatter(console_formatter)
            logger.addHandler(console_handler)
            
            # File handler
            log_file = PROCESSED_DATA_DIR / "pipeline.log"
            file_handler = logging.FileHandler(log_file)
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)
        
        return logger
    
    def run_complete_analysis(self) -> Dict[str, Any]:
        """
        Run the complete analysis pipeline
        
        Returns:
            Dict[str, Any]: Pipeline results and outputs
        """
        try:
            self.logger.info("="*60)
            self.logger.info("STARTING NIGERIA POPULATION ANALYSIS PIPELINE")
            self.logger.info("="*60)
            
            start_time = datetime.now()
            
            # Step 1: Data Organization
            self.logger.info("Step 1: Organizing data...")
            org_results = self.organizer.organize_all_data()
            self.pipeline_results['organization'] = org_results
            
            if not all(org_results.values()):
                self.logger.warning("Data organization had issues, continuing anyway...")
            
            # Step 2: Data Import
            self.logger.info("Step 2: Importing all datasets...")
            all_data = self.importer.import_all_data()
            self.pipeline_results['import'] = {
                'population_count': len(all_data['population']),
                'health_facilities_count': len(all_data['health_facilities']),
                'state_boundaries_count': len(all_data['state_boundaries']),
                'settlements_count': len(all_data['settlements'])
            }
            
            # Step 3: Data Validation
            self.logger.info("Step 3: Validating data quality...")
            validation_results = self._validate_all_data(all_data)
            self.pipeline_results['validation'] = validation_results
            
            # Step 4: Spatial Analysis
            self.logger.info("Step 4: Performing spatial analysis...")
            analysis_gdf = self._perform_spatial_analysis(all_data)
            
            if analysis_gdf is None or len(analysis_gdf) == 0:
                raise Exception("Spatial analysis failed - no results generated")
            
            # Step 5: Generate Maps and Visualizations
            self.logger.info("Step 5: Generating maps and visualizations...")
            map_results = self._generate_maps(analysis_gdf)
            self.pipeline_results['maps'] = map_results
            
            # Step 6: Export Results
            self.logger.info("Step 6: Exporting results...")
            export_results = self._export_results(analysis_gdf)
            self.pipeline_results['exports'] = export_results
            
            # Step 7: Generate Summary
            self.logger.info("Step 7: Generating analysis summary...")
            summary = self._generate_summary(analysis_gdf)
            self.pipeline_results['summary'] = summary
            
            end_time = datetime.now()
            duration = end_time - start_time
            
            self.logger.info("="*60)
            self.logger.info(f"PIPELINE COMPLETED SUCCESSFULLY in {duration}")
            self.logger.info("="*60)
            
            self.pipeline_results['execution_time'] = str(duration)
            self.pipeline_results['success'] = True
            
            return self.pipeline_results
            
        except Exception as e:
            self.logger.error(f"Pipeline failed: {e}")
            self.pipeline_results['success'] = False
            self.pipeline_results['error'] = str(e)
            return self.pipeline_results
    
    def _validate_all_data(self, all_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate all imported data"""
        validation_results = {}
        
        try:
            # Validate population data
            if all_data['population']:
                validation_results['population'] = self.validator.validate_population_data(
                    all_data['population']
                )
            
            # Validate health facilities (sample for performance)
            if all_data['health_facilities']:
                sample_facilities = all_data['health_facilities'][:2000]
                validation_results['health_facilities'] = self.validator.validate_health_facilities(
                    sample_facilities
                )
            
            # Validate settlements (sample for performance)
            if all_data['settlements']:
                sample_settlements = all_data['settlements'][:5000]
                validation_results['settlements'] = self.validator.validate_settlements(
                    sample_settlements
                )
            
            # Generate validation report
            report = self.validator.generate_validation_report(validation_results)
            
            # Save validation report
            report_path = PROCESSED_DATA_DIR / "validation_report.txt"
            with open(report_path, 'w') as f:
                f.write(report)
            
            self.logger.info(f"Validation report saved to: {report_path}")
            
        except Exception as e:
            self.logger.error(f"Data validation failed: {e}")
            validation_results['error'] = str(e)
        
        return validation_results
    
    def _perform_spatial_analysis(self, all_data: Dict[str, Any]) -> Optional[gpd.GeoDataFrame]:
        """Perform spatial analysis and create final dataset"""
        try:
            # Create final analysis dataset using LGA boundaries derived from population data
            analysis_gdf = self.analyzer.create_final_analysis_dataset(
                all_data['population'],
                all_data['settlements']
            )
            
            if len(analysis_gdf) == 0:
                self.logger.warning("No analysis results generated")
                return None
            
            # Validate geometries
            analysis_gdf = self.processor.validate_geometry(analysis_gdf)
            
            # Ensure CRS is set
            if analysis_gdf.crs is None:
                analysis_gdf = analysis_gdf.set_crs('EPSG:4326')
            
            self.logger.info(f"Spatial analysis completed: {len(analysis_gdf)} LGAs analyzed")
            
            return analysis_gdf
            
        except Exception as e:
            self.logger.error(f"Spatial analysis failed: {e}")
            return None
    
    def _generate_maps(self, analysis_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """Generate maps and visualizations"""
        map_results = {}
        
        try:
            # Generate population density map
            if 'Pop_Density' in analysis_gdf.columns:
                self.logger.info("Creating population density map...")
                
                density_fig = self.map_generator.create_choropleth_map(
                    analysis_gdf,
                    'Pop_Density',
                    'Nigeria Population Density by LGA',
                    figsize=(16, 12)
                )
                
                # Export map
                map_path = FINAL_MAPS_DIR / NIGERIA_POPULATION_DENSITY_MAP_FILE
                self.map_generator.export_map(density_fig, map_path)
                
                map_results['population_density_map'] = str(map_path)
                
                # Close figure to free memory
                import matplotlib.pyplot as plt
                plt.close(density_fig)
            
            # Generate summary dashboard
            self.logger.info("Creating summary dashboard...")
            
            summary_stats = self.analyzer.get_analysis_summary(analysis_gdf)
            
            dashboard_fig = self.map_generator.create_summary_dashboard(
                analysis_gdf, summary_stats
            )
            
            # Export dashboard
            dashboard_path = FINAL_MAPS_DIR / "Nigeria_Analysis_Dashboard.png"
            self.map_generator.export_map(dashboard_fig, dashboard_path)
            
            map_results['dashboard'] = str(dashboard_path)
            
            # Close figure
            import matplotlib.pyplot as plt
            plt.close(dashboard_fig)
            
            # Generate settlement distribution map if data available
            if 'Settlement_Count' in analysis_gdf.columns:
                self.logger.info("Creating settlement distribution map...")
                
                settlement_fig = self.map_generator.create_choropleth_map(
                    analysis_gdf,
                    'Settlement_Count',
                    'Nigeria Settlement Distribution by LGA',
                    colormap='Greens',
                    figsize=(16, 12)
                )
                
                settlement_path = FINAL_MAPS_DIR / "Nigeria_Settlement_Distribution_Map.png"
                self.map_generator.export_map(settlement_fig, settlement_path)
                
                map_results['settlement_map'] = str(settlement_path)
                
                # Close figure
                plt.close(settlement_fig)
            
            self.logger.info(f"Generated {len(map_results)} maps")
            
        except Exception as e:
            self.logger.error(f"Map generation failed: {e}")
            map_results['error'] = str(e)
        
        return map_results
    
    def _export_results(self, analysis_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """Export analysis results in multiple formats"""
        export_results = {}
        
        try:
            # Export as Shapefile
            shapefile_path = PROCESSED_DATA_DIR / LGA_FINAL_DATA_FILE
            analysis_gdf.to_file(shapefile_path)
            export_results['shapefile'] = str(shapefile_path)
            self.logger.info(f"Exported shapefile: {shapefile_path}")
            
            # Export as GeoPackage
            geopackage_path = PROCESSED_DATA_DIR / NIGERIA_GEOSPATIAL_DATA_FILE
            analysis_gdf.to_file(geopackage_path, driver='GPKG')
            export_results['geopackage'] = str(geopackage_path)
            self.logger.info(f"Exported GeoPackage: {geopackage_path}")
            
            # Export as CSV (without geometry)
            csv_data = analysis_gdf.drop(columns=['geometry'])
            csv_path = PROCESSED_DATA_DIR / NIGERIA_TABULAR_DATA_FILE
            csv_data.to_csv(csv_path, index=False)
            export_results['csv'] = str(csv_path)
            self.logger.info(f"Exported CSV: {csv_path}")
            
            # Export summary statistics
            summary_stats = self.analyzer.get_analysis_summary(analysis_gdf)
            stats_path = PROCESSED_DATA_DIR / "analysis_summary.json"
            
            import json
            with open(stats_path, 'w') as f:
                # Convert numpy types to native Python types for JSON serialization
                json_stats = {}
                for key, value in summary_stats.items():
                    if isinstance(value, dict):
                        json_stats[key] = {k: float(v) if hasattr(v, 'item') else v 
                                         for k, v in value.items()}
                    else:
                        json_stats[key] = float(value) if hasattr(value, 'item') else value
                
                json.dump(json_stats, f, indent=2)
            
            export_results['summary_json'] = str(stats_path)
            self.logger.info(f"Exported summary statistics: {stats_path}")
            
        except Exception as e:
            self.logger.error(f"Export failed: {e}")
            export_results['error'] = str(e)
        
        return export_results
    
    def _generate_summary(self, analysis_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """Generate analysis summary"""
        try:
            summary = self.analyzer.get_analysis_summary(analysis_gdf)
            
            # Add additional pipeline information
            summary['pipeline_info'] = {
                'total_records_processed': len(analysis_gdf),
                'analysis_date': datetime.now().isoformat(),
                'data_sources': ['GeoPoDe', 'GRID3'],
                'output_formats': ['Shapefile', 'GeoPackage', 'CSV', 'PNG']
            }
            
            # Log key statistics
            self.logger.info("ANALYSIS SUMMARY:")
            self.logger.info(f"  Total LGAs: {summary.get('total_lgas', 0)}")
            self.logger.info(f"  Total Population: {summary.get('total_population', 0):,}")
            self.logger.info(f"  Total Settlements: {summary.get('total_settlements', 0):,}")
            self.logger.info(f"  States Covered: {summary.get('states_covered', 0)}")
            
            density_stats = summary.get('population_density_stats', {})
            if density_stats:
                self.logger.info(f"  Population Density Range: {density_stats.get('min', 0):.1f} - {density_stats.get('max', 0):.1f} people/km²")
                self.logger.info(f"  Average Population Density: {density_stats.get('mean', 0):.1f} people/km²")
            
            return summary
            
        except Exception as e:
            self.logger.error(f"Summary generation failed: {e}")
            return {'error': str(e)}


def main():
    """Main entry point for the pipeline"""
    print("Nigeria Population Analysis Pipeline")
    print("="*50)
    
    # Initialize and run pipeline
    pipeline = NigeriaPopulationAnalysisPipeline(log_level="INFO")
    
    try:
        results = pipeline.run_complete_analysis()
        
        if results.get('success', False):
            print("\n✅ Pipeline completed successfully!")
            print(f"⏱️  Execution time: {results.get('execution_time', 'Unknown')}")
            
            # Print key outputs
            if 'exports' in results:
                exports = results['exports']
                print("\n📁 Generated Files:")
                for file_type, path in exports.items():
                    if file_type != 'error':
                        print(f"   {file_type}: {path}")
            
            if 'maps' in results:
                maps = results['maps']
                print("\n🗺️  Generated Maps:")
                for map_type, path in maps.items():
                    if map_type != 'error':
                        print(f"   {map_type}: {path}")
            
        else:
            print(f"\n❌ Pipeline failed: {results.get('error', 'Unknown error')}")
            return 1
    
    except KeyboardInterrupt:
        print("\n⚠️  Pipeline interrupted by user")
        return 1
    except Exception as e:
        print(f"\n💥 Pipeline crashed: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)