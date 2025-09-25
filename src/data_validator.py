"""
DataValidator class for data quality assurance
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Union
from datetime import datetime
import re

try:
    from .interfaces import DataValidatorInterface
    from .models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_StateBoundary,
        GRID3_Settlement
    )
except ImportError:
    # For direct execution
    from interfaces import DataValidatorInterface
    from models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_StateBoundary,
        GRID3_Settlement
    )


class DataValidator(DataValidatorInterface):
    """
    Validates data quality for Nigerian geospatial datasets
    """
    
    # Nigeria bounding box coordinates
    NIGERIA_BOUNDS = {
        'min_lat': 4.0,
        'max_lat': 14.0,
        'min_lon': 2.5,
        'max_lon': 15.0
    }
    
    # Valid Nigerian state codes and names
    VALID_STATES = {
        'AB': 'Abia', 'AD': 'Adamawa', 'AK': 'Akwa Ibom', 'AN': 'Anambra',
        'BA': 'Bauchi', 'BY': 'Bayelsa', 'BE': 'Benue', 'BO': 'Borno',
        'CR': 'Cross River', 'DE': 'Delta', 'EB': 'Ebonyi', 'ED': 'Edo',
        'EK': 'Ekiti', 'EN': 'Enugu', 'FC': 'FCT', 'GO': 'Gombe',
        'IM': 'Imo', 'JI': 'Jigawa', 'KD': 'Kaduna', 'KN': 'Kano',
        'KT': 'Katsina', 'KE': 'Kebbi', 'KO': 'Kogi', 'KW': 'Kwara',
        'LA': 'Lagos', 'NA': 'Nasarawa', 'NI': 'Niger', 'OG': 'Ogun',
        'ON': 'Ondo', 'OS': 'Osun', 'OY': 'Oyo', 'PL': 'Plateau',
        'RI': 'Rivers', 'SO': 'Sokoto', 'TA': 'Taraba', 'YO': 'Yobe',
        'ZA': 'Zamfara'
    }
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize DataValidator with optional logger"""
        self.logger = logger or self._setup_logger()
        self.validation_results = {}
        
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
    
    def validate_coordinates(self, df: pd.DataFrame, lat_col: str, lon_col: str) -> Dict[str, Any]:
        """
        Validate coordinate data for Nigeria bounds
        
        Args:
            df: DataFrame containing coordinate data
            lat_col: Name of latitude column
            lon_col: Name of longitude column
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_records': len(df),
            'valid_coordinates': 0,
            'invalid_coordinates': 0,
            'missing_coordinates': 0,
            'out_of_bounds': 0,
            'issues': []
        }
        
        try:
            # Check if columns exist
            if lat_col not in df.columns:
                results['issues'].append(f"Latitude column '{lat_col}' not found")
                return results
            
            if lon_col not in df.columns:
                results['issues'].append(f"Longitude column '{lon_col}' not found")
                return results
            
            # Check for missing coordinates
            missing_lat = df[lat_col].isna() | (df[lat_col] == 0)
            missing_lon = df[lon_col].isna() | (df[lon_col] == 0)
            missing_coords = missing_lat | missing_lon
            results['missing_coordinates'] = missing_coords.sum()
            
            # Check coordinate bounds for Nigeria
            valid_lat = (df[lat_col] >= self.NIGERIA_BOUNDS['min_lat']) & \
                       (df[lat_col] <= self.NIGERIA_BOUNDS['max_lat'])
            valid_lon = (df[lon_col] >= self.NIGERIA_BOUNDS['min_lon']) & \
                       (df[lon_col] <= self.NIGERIA_BOUNDS['max_lon'])
            
            valid_coords = valid_lat & valid_lon & ~missing_coords
            results['valid_coordinates'] = valid_coords.sum()
            
            # Out of bounds coordinates
            out_of_bounds = (~valid_lat | ~valid_lon) & ~missing_coords
            results['out_of_bounds'] = out_of_bounds.sum()
            
            # Invalid coordinates (not numeric)
            try:
                pd.to_numeric(df[lat_col], errors='coerce')
                pd.to_numeric(df[lon_col], errors='coerce')
            except Exception as e:
                results['issues'].append(f"Non-numeric coordinates found: {e}")
            
            results['invalid_coordinates'] = len(df) - results['valid_coordinates'] - \
                                           results['missing_coordinates'] - results['out_of_bounds']
            
            # Add percentage calculations
            if results['total_records'] > 0:
                results['valid_percentage'] = (results['valid_coordinates'] / results['total_records']) * 100
                results['missing_percentage'] = (results['missing_coordinates'] / results['total_records']) * 100
                results['out_of_bounds_percentage'] = (results['out_of_bounds'] / results['total_records']) * 100
            
            self.logger.info(f"Coordinate validation: {results['valid_coordinates']}/{results['total_records']} "
                           f"({results.get('valid_percentage', 0):.1f}%) valid coordinates")
            
        except Exception as e:
            results['issues'].append(f"Error validating coordinates: {e}")
            self.logger.error(f"Coordinate validation error: {e}")
        
        return results
    
    def validate_required_fields(self, df: pd.DataFrame, required_fields: List[str]) -> Dict[str, Any]:
        """
        Validate that required fields are present and not null
        
        Args:
            df: DataFrame to validate
            required_fields: List of required field names
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_records': len(df),
            'missing_fields': [],
            'null_counts': {},
            'completeness_percentage': {},
            'issues': []
        }
        
        try:
            for field in required_fields:
                if field not in df.columns:
                    results['missing_fields'].append(field)
                    results['issues'].append(f"Required field '{field}' is missing")
                else:
                    # Count null/empty values
                    null_count = df[field].isna().sum()
                    empty_count = (df[field] == '').sum() if df[field].dtype == 'object' else 0
                    total_missing = null_count + empty_count
                    
                    results['null_counts'][field] = total_missing
                    
                    if len(df) > 0:
                        completeness = ((len(df) - total_missing) / len(df)) * 100
                        results['completeness_percentage'][field] = completeness
                        
                        if completeness < 90:  # Flag fields with less than 90% completeness
                            results['issues'].append(f"Field '{field}' has low completeness: {completeness:.1f}%")
            
            self.logger.info(f"Required fields validation: {len(required_fields) - len(results['missing_fields'])}"
                           f"/{len(required_fields)} fields present")
            
        except Exception as e:
            results['issues'].append(f"Error validating required fields: {e}")
            self.logger.error(f"Required fields validation error: {e}")
        
        return results
    
    def validate_data_types(self, df: pd.DataFrame, type_mapping: Dict[str, type]) -> Dict[str, Any]:
        """
        Validate data types
        
        Args:
            df: DataFrame to validate
            type_mapping: Dictionary mapping column names to expected types
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_fields': len(type_mapping),
            'correct_types': 0,
            'incorrect_types': [],
            'conversion_errors': {},
            'issues': []
        }
        
        try:
            for column, expected_type in type_mapping.items():
                if column not in df.columns:
                    results['issues'].append(f"Column '{column}' not found for type validation")
                    continue
                
                try:
                    # Check if conversion is possible
                    if expected_type == int:
                        # Try to convert to numeric, allowing for NaN
                        converted = pd.to_numeric(df[column], errors='coerce')
                        conversion_errors = converted.isna().sum() - df[column].isna().sum()
                    elif expected_type == float:
                        converted = pd.to_numeric(df[column], errors='coerce')
                        conversion_errors = converted.isna().sum() - df[column].isna().sum()
                    elif expected_type == str:
                        # String conversion usually doesn't fail
                        conversion_errors = 0
                    elif expected_type == datetime:
                        converted = pd.to_datetime(df[column], errors='coerce')
                        conversion_errors = converted.isna().sum() - df[column].isna().sum()
                    else:
                        conversion_errors = 0
                    
                    if conversion_errors > 0:
                        results['conversion_errors'][column] = conversion_errors
                        results['incorrect_types'].append(column)
                        results['issues'].append(f"Column '{column}': {conversion_errors} values cannot be converted to {expected_type.__name__}")
                    else:
                        results['correct_types'] += 1
                        
                except Exception as e:
                    results['issues'].append(f"Error validating type for column '{column}': {e}")
            
            self.logger.info(f"Data type validation: {results['correct_types']}/{results['total_fields']} "
                           f"fields have correct types")
            
        except Exception as e:
            results['issues'].append(f"Error in data type validation: {e}")
            self.logger.error(f"Data type validation error: {e}")
        
        return results
    
    def validate_state_names(self, df: pd.DataFrame, state_col: str) -> Dict[str, Any]:
        """
        Validate Nigerian state names
        
        Args:
            df: DataFrame containing state data
            state_col: Name of state column
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_records': len(df),
            'valid_states': 0,
            'invalid_states': 0,
            'unknown_states': [],
            'state_distribution': {},
            'issues': []
        }
        
        try:
            if state_col not in df.columns:
                results['issues'].append(f"State column '{state_col}' not found")
                return results
            
            # Get unique states and their counts
            state_counts = df[state_col].value_counts()
            results['state_distribution'] = state_counts.to_dict()
            
            # Validate against known Nigerian states
            valid_state_names = set(self.VALID_STATES.values())
            valid_state_codes = set(self.VALID_STATES.keys())
            
            for state in state_counts.index:
                if pd.isna(state) or state == '':
                    continue
                    
                state_str = str(state).strip()
                
                # Check if it's a valid state name or code
                if (state_str in valid_state_names or 
                    state_str.upper() in valid_state_codes or
                    any(state_str.lower() in valid_name.lower() for valid_name in valid_state_names)):
                    results['valid_states'] += state_counts[state]
                else:
                    results['invalid_states'] += state_counts[state]
                    results['unknown_states'].append(state_str)
            
            if results['total_records'] > 0:
                results['valid_percentage'] = (results['valid_states'] / results['total_records']) * 100
            
            self.logger.info(f"State validation: {results['valid_states']}/{results['total_records']} "
                           f"({results.get('valid_percentage', 0):.1f}%) valid states")
            
            if results['unknown_states']:
                self.logger.warning(f"Unknown states found: {results['unknown_states'][:10]}")  # Show first 10
            
        except Exception as e:
            results['issues'].append(f"Error validating states: {e}")
            self.logger.error(f"State validation error: {e}")
        
        return results
    
    def validate_population_data(self, population_records: List[GeoPoDe_PopulationRecord]) -> Dict[str, Any]:
        """
        Validate GeoPoDe population data
        
        Args:
            population_records: List of population records
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_records': len(population_records),
            'valid_records': 0,
            'issues': [],
            'population_stats': {},
            'geographic_coverage': {}
        }
        
        try:
            if not population_records:
                results['issues'].append("No population records to validate")
                return results
            
            # Convert to DataFrame for easier analysis
            data = []
            for record in population_records:
                data.append({
                    'state': record.state,
                    'lga': record.lga,
                    'population_total': record.population_total,
                    'latitude': record.latitude,
                    'longitude': record.longitude
                })
            
            df = pd.DataFrame(data)
            
            # Validate coordinates
            coord_results = self.validate_coordinates(df, 'latitude', 'longitude')
            results['coordinate_validation'] = coord_results
            
            # Validate states
            state_results = self.validate_state_names(df, 'state')
            results['state_validation'] = state_results
            
            # Validate population values
            valid_population = (df['population_total'] > 0) & (df['population_total'] < 50000000)  # Reasonable bounds
            results['valid_population_count'] = valid_population.sum()
            
            # Population statistics
            results['population_stats'] = {
                'total_population': df['population_total'].sum(),
                'mean_population': df['population_total'].mean(),
                'median_population': df['population_total'].median(),
                'min_population': df['population_total'].min(),
                'max_population': df['population_total'].max()
            }
            
            # Geographic coverage
            results['geographic_coverage'] = {
                'unique_states': df['state'].nunique(),
                'unique_lgas': df['lga'].nunique(),
                'states_list': df['state'].unique().tolist()
            }
            
            # Overall validity
            results['valid_records'] = (coord_results['valid_coordinates'] + 
                                      state_results['valid_states'] + 
                                      results['valid_population_count']) // 3
            
            self.logger.info(f"Population data validation completed: {results['valid_records']}/{results['total_records']} valid records")
            
        except Exception as e:
            results['issues'].append(f"Error validating population data: {e}")
            self.logger.error(f"Population validation error: {e}")
        
        return results
    
    def validate_health_facilities(self, facility_records: List[GRID3_HealthFacility]) -> Dict[str, Any]:
        """
        Validate GRID3 health facility data
        
        Args:
            facility_records: List of health facility records
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_records': len(facility_records),
            'valid_records': 0,
            'issues': [],
            'facility_stats': {},
            'geographic_coverage': {}
        }
        
        try:
            if not facility_records:
                results['issues'].append("No health facility records to validate")
                return results
            
            # Convert to DataFrame
            data = []
            for record in facility_records:
                data.append({
                    'state': record.state,
                    'lga': record.lga,
                    'facility_name': record.facility_name,
                    'facility_level': record.facility_level,
                    'ownership': record.ownership,
                    'latitude': record.latitude,
                    'longitude': record.longitude
                })
            
            df = pd.DataFrame(data)
            
            # Validate coordinates
            coord_results = self.validate_coordinates(df, 'latitude', 'longitude')
            results['coordinate_validation'] = coord_results
            
            # Validate states
            state_results = self.validate_state_names(df, 'state')
            results['state_validation'] = state_results
            
            # Validate required fields
            required_fields = ['facility_name', 'facility_level', 'ownership']
            field_results = self.validate_required_fields(df, required_fields)
            results['field_validation'] = field_results
            
            # Facility statistics
            results['facility_stats'] = {
                'facility_types': df['facility_level'].value_counts().to_dict(),
                'ownership_types': df['ownership'].value_counts().to_dict(),
                'facilities_per_state': df['state'].value_counts().to_dict()
            }
            
            # Geographic coverage
            results['geographic_coverage'] = {
                'states_covered': df['state'].nunique(),
                'lgas_covered': df['lga'].nunique(),
                'states_list': df['state'].unique().tolist()
            }
            
            self.logger.info(f"Health facility validation completed: {len(facility_records)} facilities across "
                           f"{results['geographic_coverage']['states_covered']} states")
            
        except Exception as e:
            results['issues'].append(f"Error validating health facilities: {e}")
            self.logger.error(f"Health facility validation error: {e}")
        
        return results
    
    def validate_settlements(self, settlement_records: List[GRID3_Settlement]) -> Dict[str, Any]:
        """
        Validate GRID3 settlement data
        
        Args:
            settlement_records: List of settlement records
            
        Returns:
            Dict[str, Any]: Validation results
        """
        results = {
            'total_records': len(settlement_records),
            'valid_records': 0,
            'issues': [],
            'settlement_stats': {},
            'geographic_coverage': {}
        }
        
        try:
            if not settlement_records:
                results['issues'].append("No settlement records to validate")
                return results
            
            # Sample for large datasets to avoid memory issues
            sample_size = min(10000, len(settlement_records))
            sample_records = settlement_records[:sample_size]
            
            # Convert to DataFrame
            data = []
            for record in sample_records:
                data.append({
                    'state': record.state,
                    'lga': record.lga,
                    'name': record.name,
                    'settlement_type': record.settlement_type,
                    'latitude': record.latitude,
                    'longitude': record.longitude
                })
            
            df = pd.DataFrame(data)
            
            # Validate coordinates
            coord_results = self.validate_coordinates(df, 'latitude', 'longitude')
            results['coordinate_validation'] = coord_results
            
            # Validate states
            state_results = self.validate_state_names(df, 'state')
            results['state_validation'] = state_results
            
            # Settlement statistics (from full dataset)
            all_states = [record.state for record in settlement_records if record.state]
            all_lgas = [record.lga for record in settlement_records if record.lga]
            all_types = [record.settlement_type for record in settlement_records if record.settlement_type]
            
            results['settlement_stats'] = {
                'settlement_types': pd.Series(all_types).value_counts().to_dict(),
                'settlements_per_state': pd.Series(all_states).value_counts().to_dict()
            }
            
            # Geographic coverage
            results['geographic_coverage'] = {
                'states_covered': len(set(all_states)),
                'lgas_covered': len(set(all_lgas)),
                'unique_settlement_types': len(set(all_types))
            }
            
            self.logger.info(f"Settlement validation completed: {len(settlement_records)} settlements across "
                           f"{results['geographic_coverage']['states_covered']} states "
                           f"(validated sample of {sample_size})")
            
        except Exception as e:
            results['issues'].append(f"Error validating settlements: {e}")
            self.logger.error(f"Settlement validation error: {e}")
        
        return results
    
    def generate_validation_report(self, validation_results: Dict[str, Any]) -> str:
        """
        Generate a comprehensive validation report
        
        Args:
            validation_results: Dictionary containing all validation results
            
        Returns:
            str: Formatted validation report
        """
        report = []
        report.append("=" * 60)
        report.append("DATA VALIDATION REPORT")
        report.append("=" * 60)
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        for data_type, results in validation_results.items():
            report.append(f"{data_type.upper()} VALIDATION")
            report.append("-" * 40)
            
            if 'total_records' in results:
                report.append(f"Total Records: {results['total_records']:,}")
            
            if 'coordinate_validation' in results:
                coord = results['coordinate_validation']
                report.append(f"Valid Coordinates: {coord['valid_coordinates']:,} "
                            f"({coord.get('valid_percentage', 0):.1f}%)")
                if coord['out_of_bounds'] > 0:
                    report.append(f"Out of Bounds: {coord['out_of_bounds']:,}")
            
            if 'state_validation' in results:
                state = results['state_validation']
                report.append(f"Valid States: {state['valid_states']:,} "
                            f"({state.get('valid_percentage', 0):.1f}%)")
            
            if 'geographic_coverage' in results:
                geo = results['geographic_coverage']
                report.append(f"Geographic Coverage: {geo.get('states_covered', 0)} states, "
                            f"{geo.get('lgas_covered', 0)} LGAs")
            
            if 'issues' in results and results['issues']:
                report.append("Issues:")
                for issue in results['issues'][:5]:  # Show first 5 issues
                    report.append(f"  - {issue}")
                if len(results['issues']) > 5:
                    report.append(f"  ... and {len(results['issues']) - 5} more issues")
            
            report.append("")
        
        return "\n".join(report)


if __name__ == "__main__":
    # Test the DataValidator
    validator = DataValidator()
    
    print("Testing DataValidator...")
    
    # Test coordinate validation with sample data
    print("\n1. Testing coordinate validation...")
    sample_coords = pd.DataFrame({
        'lat': [6.5244, 9.0579, 0.0, 25.0, None],  # Mix of valid, invalid, missing
        'lon': [3.3792, 7.4951, 0.0, 50.0, None]
    })
    
    coord_results = validator.validate_coordinates(sample_coords, 'lat', 'lon')
    print(f"Coordinate validation results: {coord_results}")
    
    # Test required fields validation
    print("\n2. Testing required fields validation...")
    sample_data = pd.DataFrame({
        'name': ['A', 'B', '', None, 'E'],
        'value': [1, 2, 3, None, 5],
        'category': ['X', 'Y', 'Z', 'W', '']
    })
    
    field_results = validator.validate_required_fields(sample_data, ['name', 'value', 'missing_field'])
    print(f"Required fields results: {field_results}")
    
    # Test state validation
    print("\n3. Testing state validation...")
    sample_states = pd.DataFrame({
        'state': ['Lagos', 'Kano', 'Invalid State', 'Ogun', 'LA']
    })
    
    state_results = validator.validate_state_names(sample_states, 'state')
    print(f"State validation results: {state_results}")
    
    print("\nDataValidator test completed!")