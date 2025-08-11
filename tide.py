# tide.py
import pandas as pd
from datetime import datetime, timedelta, timezone
import urllib.error

def get_tide_data():
    # Use 2 hours ago to ensure data is available
    query_time = datetime.now(timezone.utc) - timedelta(hours=2)
    time_str = query_time.isoformat().replace("+00:00", "Z")

    url_template = (
        "https://erddap.marine.ie/erddap/tabledap/IrishNationalTideGaugeNetwork.csv"
        "?time%%2CWater_Level_LAT%%2CWater_Level_OD_Malin"
        "&time%%3E=%s"
        "&station_id=%%22Buncranna%%22"
    )
    url = url_template % time_str

    try:
        # Read CSV and skip units row
        df = pd.read_csv(url, skiprows=[1])

        # Parse datetime column
        df["time"] = pd.to_datetime(df["time"], format="%Y-%m-%dT%H:%M:%SZ", utc=True)

        # Sort and get latest row
        latest = df.sort_values(by="time", ascending=False).head(1).reset_index(drop=True)

        return {
            "time": latest.at[0, "time"],
            "Water_Level_LAT": latest.at[0, "Water_Level_LAT"],
            "Water_Level_OD_Malin": latest.at[0, "Water_Level_OD_Malin"]
        }

    except urllib.error.HTTPError as e:
        print(f"HTTP Error fetching tide data: {e}")
        print("URL tried:", url)
        return {
            "time": "N/A",
            "Water_Level_LAT": "N/A",
            "Water_Level_OD_Malin": "N/A"
        }
    except Exception as e:
        print("Unexpected error:", e)
        return {
            "time": "N/A",
            "Water_Level_LAT": "N/A",
            "Water_Level_OD_Malin": "N/A"
        }


if __name__ == "__main__":
    data = get_tide_data()
    print(f"Time: {data['time']}")
    print(f"Water Level (LAT): {data['Water_Level_LAT']} m")
    print(f"Water Level (OD Malin): {data['Water_Level_OD_Malin']} m")
