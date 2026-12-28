"""Battery energy storage system data generation"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

class BatteryDataGenerator:
    """Generate synthetic BESS data with 5 fault classes"""
    
    FAULT_CLASSES = {
        0: "normal",
        1: "capacity_fade",
        2: "resistance_increase",
        3: "thermal_anomaly",
        4: "cell_imbalance"
    }
    
    def __init__(self, seed=42):
        np.random.seed(seed)
        self.nominal_capacity = 100  # Ah
        self.nominal_voltage = 48  # V
        self.nominal_resistance = 0.05  # ohms
    
    def generate_normal(self, n_samples=5000):
        """Normal battery operation"""
        data = []
        for i in range(n_samples):
            soc = np.random.uniform(20, 95)
            current = np.random.uniform(-50, 50)  # positive discharge, negative charge
            voltage = self.nominal_voltage - current * self.nominal_resistance
            temperature = 25 + np.random.normal(0, 3)
            
            data.append({
                'timestamp': datetime.now() + timedelta(minutes=np.random.randint(0, 1440)),
                'voltage': voltage + np.random.normal(0, 0.5),
                'current': current + np.random.normal(0, 1),
                'soc': soc + np.random.normal(0, 1),
                'temperature': temperature,
                'internal_resistance': self.nominal_resistance + np.random.normal(0, 0.005),
                'capacity': self.nominal_capacity + np.random.normal(0, 2),
                'fault_class': 0,
                'system_type': 'BESS'
            })
        return pd.DataFrame(data)
    
    def generate_capacity_fade(self, n_samples=5000):
        """Gradual capacity loss fault"""
        data = []
        for i in range(n_samples):
            cycle_count = np.random.uniform(500, 3000)
            fade_factor = 1 - (cycle_count / 3000) * 0.3  # 30% max fade
            capacity = self.nominal_capacity * fade_factor + np.random.normal(0, 2)
            
            soc = np.random.uniform(20, 95)
            current = np.random.uniform(-40, 40)
            voltage = self.nominal_voltage * 0.95 - current * self.nominal_resistance
            
            data.append({
                'timestamp': datetime.now() + timedelta(minutes=np.random.randint(0, 1440)),
                'voltage': voltage + np.random.normal(0, 0.8),
                'current': current + np.random.normal(0, 1),
                'soc': soc + np.random.normal(0, 2),
                'temperature': 28 + np.random.normal(0, 4),
                'internal_resistance': self.nominal_resistance + np.random.normal(0, 0.01),
                'capacity': max(50, capacity),
                'fault_class': 1,
                'system_type': 'BESS'
            })
        return pd.DataFrame(data)
    
    def generate_resistance_increase(self, n_samples=5000):
        """Internal resistance increase fault"""
        data = []
        for i in range(n_samples):
            resistance_multiplier = np.random.uniform(1.5, 3.0)
            resistance = self.nominal_resistance * resistance_multiplier
            
            current = np.random.uniform(-30, 30)
            voltage_drop = abs(current) * resistance
            voltage = self.nominal_voltage - voltage_drop
            
            data.append({
                'timestamp': datetime.now() + timedelta(minutes=np.random.randint(0, 1440)),
                'voltage': voltage + np.random.normal(0, 0.6),
                'current': current + np.random.normal(0, 0.8),
                'soc': np.random.uniform(10, 90) + np.random.normal(0, 2),
                'temperature': 30 + np.random.normal(0, 5),
                'internal_resistance': resistance + np.random.normal(0, 0.01),
                'capacity': self.nominal_capacity * 0.9 + np.random.normal(0, 3),
                'fault_class': 2,
                'system_type': 'BESS'
            })
        return pd.DataFrame(data)
    
    def generate_thermal_anomaly(self, n_samples=5000):
        """Thermal anomaly/running hot fault"""
        data = []
        for i in range(n_samples):
            temp_rise = np.random.uniform(10, 25)
            temperature = 30 + temp_rise + np.random.normal(0, 3)
            
            current = np.random.uniform(-20, 60)  # Higher discharge currents
            resistance = self.nominal_resistance * (1 + 0.01 * (temperature - 25))
            
            data.append({
                'timestamp': datetime.now() + timedelta(minutes=np.random.randint(0, 1440)),
                'voltage': self.nominal_voltage - abs(current) * resistance + np.random.normal(0, 0.7),
                'current': current + np.random.normal(0, 1),
                'soc': np.random.uniform(30, 90) + np.random.normal(0, 3),
                'temperature': min(65, temperature),
                'internal_resistance': resistance + np.random.normal(0, 0.01),
                'capacity': self.nominal_capacity * 0.85 + np.random.normal(0, 3),
                'fault_class': 3,
                'system_type': 'BESS'
            })
        return pd.DataFrame(data)
    
    def generate_cell_imbalance(self, n_samples=5000):
        """Cell voltage imbalance fault"""
        data = []
        for i in range(n_samples):
            imbalance_mv = np.random.uniform(50, 200)  # millivolts
            voltage_variation = imbalance_mv / 1000 * 4  # 4 cells in series
            voltage = self.nominal_voltage + np.random.choice([-1, 1]) * voltage_variation/2
            
            data.append({
                'timestamp': datetime.now() + timedelta(minutes=np.random.randint(0, 1440)),
                'voltage': voltage + np.random.normal(0, 0.5),
                'current': np.random.uniform(-30, 30) + np.random.normal(0, 1),
                'soc': np.random.uniform(15, 85) + np.random.normal(0, 4),
                'temperature': 27 + np.random.normal(0, 3),
                'internal_resistance': self.nominal_resistance + np.random.normal(0, 0.008),
                'capacity': self.nominal_capacity * 0.92 + np.random.normal(0, 3),
                'fault_class': 4,
                'system_type': 'BESS'
            })
        return pd.DataFrame(data)
    
    def generate_all(self, samples_per_class=5000):
        """Generate all battery fault classes"""
        dfs = []
        for fault_id in range(5):  # 0 to 4
            method = getattr(self, f"generate_{self.FAULT_CLASSES[fault_id].replace('-', '_')}")
            df = method(samples_per_class)
            dfs.append(df)
        
        return pd.concat(dfs, ignore_index=True)