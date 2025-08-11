# data_fetcher.py

from datetime import datetime

def fetch_data(current_time: datetime, data_type: str) -> dict:
    # Simulated real-time data
    if data_type == "tide":
        return {
            "tide_height": "2.45 m",
            "tide_predicted": "2.40 m",
            "tide_actual": "2.50 m"
        }
    elif data_type == "weather":
        return {
            "temp": 18.6,
            "humidity": 72,
            "pressure": 1013,
            "wind_speed": 14,
            "wind_dir": "NW"
        }
    else:
        raise ValueError("Invalid data_type provided.")
