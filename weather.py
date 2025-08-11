# weather.py
import pandas as pd
from datetime import datetime, timedelta, timezone
import urllib.error

def get_weather_data():
    # Use 2 hours ago to ensure data exists
    query_time = datetime.now(timezone.utc) - timedelta(hours=2)
    time_str = query_time.isoformat().replace("+00:00", "Z")

    url_template = (
        "https://erddap.marine.ie/erddap/tabledap/intgn_weatherancillary.csv"
        "?time%%2Cair_Pressure%%2Cair_temperature%%2Chumidity%%2Cwind_direction"
        "%%2Cwind_gust%%2Cwind_speed"
        "&instrument_id=%%22Buncranna%%20Weather%%22"
        "&time%%3E=%s"
    )
    url = url_template % time_str

    try:
        # Read CSV while skipping the 2nd line (units), which ERDDAP includes
        df = pd.read_csv(url, skiprows=[1])

        # Convert 'time' column explicitly using format
        df["time"] = pd.to_datetime(df["time"], format="%Y-%m-%dT%H:%M:%SZ", utc=True)

        # Rename columns for consistency
        df.rename(columns={
            "air_Pressure": "pressure_msl",
            "air_temperature": "temperature_2m",
            "humidity": "relative_humidity_2m",
            "wind_direction": "wind_direction_10m",
            "wind_gust": "wind_gusts_10m",
            "wind_speed": "wind_speed_10m"
        }, inplace=True)

        # Sort by time and keep only the latest row
        df = df.sort_values(by="time", ascending=False).head(1)

        return df

    except urllib.error.HTTPError as e:
        print(f"HTTP Error fetching weather data: {e}")
        print("URL tried:", url)
        return pd.DataFrame()
    except Exception as e:
        print("Unexpected error:", e)
        return pd.DataFrame()


if __name__ == "__main__":
    df = get_weather_data()
    if not df.empty:
        print("Latest Weather Data:")
        print(df)
    else:
        print("No data available.")
