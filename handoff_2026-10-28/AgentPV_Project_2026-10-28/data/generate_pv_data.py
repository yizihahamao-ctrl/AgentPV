"""PV system data generation with fault injection"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import pvlib
from pvlib.pvsystem import PVSystem
from pvlib.location import Location
from pvlib.modelchain import ModelChain

class PVDataGenerator:
    """Generate synthetic PV system data with 7 fault classes"""
    
    FAULT_CLASSES = {
        0: "normal",
        1: "partial_shading",
        2: "soiling",
        3: "bypass_diode_fault",
        4: "string_disconnection",
        5: "inverter_fault",
        6: "degradation"
    }
    
    def __init__(self, seed=42):
        np.random.seed(seed)
        self.location = Location(40.7128, -74.0060, tz='America/New_York', altitude=10)
        self.system = PVSystem(
            surface_tilt=30,
            surface_azimuth=180,
            module_parameters={'pdc0': 300, 'gamma_pdc': -0.004},
            inverter_parameters={'pdc0': 300, 'eta_inv_nom': 0.96},
            temperature_model_parameters={'u_c': 29.0, 'u_v': 0.0}
        )
    
    def generate_normal(self, n_samples=5000):
        """Generate normal operation data"""
        data = []
        for i in range(n_samples):
            # Simulate diurnal pattern
            hour = np.random.uniform(6, 18)
            dni = 800 * np.sin(np.pi * (hour - 6) / 12) + np.random.normal(0, 50)
            dni = max(0, dni)
            
            power = self.system.pvwatts_dc(dni, temp_cell=25) * 0.96
            current = power / 400  # Assume 400V system
            voltage = 400
            
            data.append({
                'timestamp': datetime.now() + timedelta(hours=hour),
                'irradiance': dni,
                'temperature': 25 + np.random.normal(0, 5),
                'voltage': voltage + np.random.normal(0, 5),
                'current': current + np.random.normal(0, 0.5),
                'power': power + np.random.normal(0, 10),
                'fault_class': 0,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_partial_shading(self, n_samples=5000):
        """Partial shading fault - reduced power with oscillation"""
        data = []
        for i in range(n_samples):
            hour = np.random.uniform(6, 18)
            base_power = 600 * np.sin(np.pi * (hour - 6) / 12)
            # Shading reduces power and adds oscillation
            shading_factor = np.random.uniform(0.3, 0.7)
            oscillation = 50 * np.sin(2 * np.pi * hour / 3)
            power = base_power * shading_factor + oscillation + np.random.normal(0, 30)
            power = max(0, power)
            
            data.append({
                'timestamp': datetime.now() + timedelta(hours=hour),
                'irradiance': 800 * np.sin(np.pi * (hour - 6) / 12),
                'temperature': 30 + np.random.normal(0, 5),
                'voltage': 380 + np.random.normal(0, 15),
                'current': power / 380,
                'power': power,
                'fault_class': 1,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_soiling(self, n_samples=5000):
        """Soiling fault - progressive power reduction"""
        data = []
        for i in range(n_samples):
            soiling_factor = np.random.uniform(0.6, 0.9)
            base_power = np.random.uniform(300, 700)
            power = base_power * soiling_factor + np.random.normal(0, 20)
            
            data.append({
                'timestamp': datetime.now() + timedelta(days=np.random.randint(0, 365)),
                'irradiance': np.random.uniform(200, 1000),
                'temperature': 35 + np.random.normal(0, 8),
                'voltage': 395 + np.random.normal(0, 8),
                'current': power / 395,
                'power': power,
                'fault_class': 2,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_bypass_diode_fault(self, n_samples=5000):
        """Bypass diode fault - step change in I-V curve"""
        data = []
        for i in range(n_samples):
            # Characterized by voltage spikes and power drops
            base_power = np.random.uniform(200, 500)
            voltage_spike = np.random.choice([0, 50, 100], p=[0.7, 0.2, 0.1])
            power = base_power * 0.7 + np.random.normal(0, 15)
            
            data.append({
                'timestamp': datetime.now() + timedelta(hours=np.random.uniform(0, 24)),
                'irradiance': np.random.uniform(400, 900),
                'temperature': 40 + np.random.normal(0, 6),
                'voltage': 350 + voltage_spike + np.random.normal(0, 20),
                'current': power / 350,
                'power': power,
                'fault_class': 3,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_string_disconnection(self, n_samples=5000):
        """String disconnection - significant power loss"""
        data = []
        for i in range(n_samples):
            # Loss of one or more strings
            remaining_strings = np.random.choice([0.5, 0.66, 0.75, 1.0], p=[0.3, 0.3, 0.2, 0.2])
            base_power = np.random.uniform(500, 800)
            power = base_power * remaining_strings
            
            data.append({
                'timestamp': datetime.now() + timedelta(hours=np.random.uniform(6, 18)),
                'irradiance': np.random.uniform(500, 1000),
                'temperature': 30 + np.random.normal(0, 5),
                'voltage': 340 + np.random.normal(0, 10),
                'current': power / 340,
                'power': power,
                'fault_class': 4,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_inverter_fault(self, n_samples=5000):
        """Inverter fault - clipping and harmonics"""
        data = []
        for i in range(n_samples):
            # Severe power limitation
            max_power = np.random.uniform(100, 300)
            power = min(np.random.uniform(0, 500), max_power) + np.random.normal(0, 20)
            
            data.append({
                'timestamp': datetime.now() + timedelta(hours=np.random.uniform(6, 18)),
                'irradiance': np.random.uniform(300, 800),
                'temperature': 45 + np.random.normal(0, 10),
                'voltage': 320 + np.random.normal(0, 25),
                'current': power / 320,
                'power': max(0, power),
                'fault_class': 5,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_degradation(self, n_samples=5000):
        """Degradation - long-term efficiency loss"""
        data = []
        for i in range(n_samples):
            age_years = np.random.uniform(5, 20)
            degradation_rate = 0.005  # 0.5% per year
            efficiency_factor = 1 - degradation_rate * age_years
            
            base_power = np.random.uniform(400, 700)
            power = base_power * efficiency_factor + np.random.normal(0, 15)
            
            data.append({
                'timestamp': datetime.now() + timedelta(days=365 * age_years),
                'irradiance': np.random.uniform(400, 900),
                'temperature': 28 + np.random.normal(0, 6),
                'voltage': 390 + np.random.normal(0, 12),
                'current': power / 390,
                'power': max(0, power),
                'fault_class': 6,
                'system_type': 'PV'
            })
        return pd.DataFrame(data)
    
    def generate_all(self, samples_per_class=5000):
        """Generate all fault classes"""
        dfs = []
        for fault_id in range(7):  # 0 to 6
            method = getattr(self, f"generate_{self.FAULT_CLASSES[fault_id].replace('-', '_')}")
            df = method(samples_per_class)
            dfs.append(df)
        
        return pd.concat(dfs, ignore_index=True)