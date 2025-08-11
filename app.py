import json
from datetime import datetime, timedelta, timezone
import hashlib
import pandas as pd
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_security import Security, SQLAlchemyUserDatastore, UserMixin, RoleMixin, login_required
from flask_security.utils import hash_password
import uuid
import pytz
import ephem
import math
from weather import get_weather_data
from tide import get_tide_data
from flask_security.signals import user_registered

class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (pd.Timestamp, datetime)):
            return obj.isoformat()
        return super().default(obj)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///harboursafe.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

app.config.update({
    'SECURITY_PASSWORD_SALT': 'super-secret-salt',
    'SECURITY_REGISTERABLE': True,
    'SECURITY_RECOVERABLE': False,
    'SECURITY_TRACKABLE': False,
    'SECURITY_SEND_REGISTER_EMAIL': False,
    'SECURITY_POST_LOGIN_VIEW': '/',
    'SECURITY_POST_LOGOUT_VIEW': '/login',
    'SECURITY_POST_REGISTER_VIEW': '/',
    'SECURITY_LOGIN_USER_TEMPLATE': 'login.html',
    'SECURITY_REGISTER_USER_TEMPLATE': 'register.html',
})

app.config.update({
    'REMEMBER_COOKIE_DURATION': 3600,
    'SESSION_COOKIE_SECURE': True,
    'SESSION_COOKIE_HTTPONLY': True,
    'SESSION_COOKIE_SAMESITE': 'Lax',
})

db = SQLAlchemy(app)
app.json_encoder = CustomJSONEncoder

roles_users = db.Table('roles_users',
    db.Column('user_id', db.Integer(), db.ForeignKey('user.id')),
    db.Column('role_id', db.Integer(), db.ForeignKey('role.id'))
)

class Role(db.Model, RoleMixin):
    id = db.Column(db.Integer(), primary_key=True)
    name = db.Column(db.String(80), unique=True)

class User(db.Model, UserMixin):
    id = db.Column(db.Integer(), primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean(), default=True)
    fs_uniquifier = db.Column(db.String(255), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    roles = db.relationship('Role', secondary=roles_users, backref=db.backref('users', lazy='dynamic'))

user_datastore = SQLAlchemyUserDatastore(db, User, Role)

# Email hashing for login
original_find_user = user_datastore.find_user
def find_user_with_hashed_email(**kwargs):
    email = kwargs.get('email')
    if email:
        kwargs['email'] = hashlib.sha256(email.encode('utf-8')).hexdigest()
    return original_find_user(**kwargs)
user_datastore.find_user = find_user_with_hashed_email

security = Security(app, user_datastore)

def hash_email(email: str) -> str:
    return hashlib.sha256(email.encode('utf-8')).hexdigest()

@user_registered.connect_via(app)
def hash_email_on_register(sender, user, **extra):
    user.email = hash_email(user.email)
    db.session.commit()

def get_historical_tide_data(hours=6):
    now = datetime.now(timezone.utc)
    start_time = now - timedelta(hours=hours)
    start_str = start_time.isoformat().replace("+00:00", "Z")
    url = (
        "https://erddap.marine.ie/erddap/tabledap/IrishNationalTideGaugeNetwork.csv"
        "?time%2CWater_Level_LAT%2CWater_Level_OD_Malin"
        f"&time%3E={start_str}"
        "&station_id=%22Buncranna%22"
    )
    try:
        df = pd.read_csv(url, skiprows=[1])
        df["time"] = pd.to_datetime(df["time"], format="%Y-%m-%dT%H:%M:%SZ", utc=True)
        df = df.sort_values("time")
        return df
    except Exception as e:
        print(f"Error fetching historical tide data: {e}")
        return pd.DataFrame()

def get_historical_weather_data(hours=6):
    now = datetime.now(timezone.utc)
    start_time = now - timedelta(hours=hours)
    start_str = start_time.isoformat().replace("+00:00", "Z")
    url = (
        "https://erddap.marine.ie/erddap/tabledap/intgn_weatherancillary.csv"
        "?time%2Cair_Pressure%2Cair_temperature%2Chumidity%2Cwind_direction"
        "%2Cwind_gust%2Cwind_speed"
        "&instrument_id=%22Buncranna%20Weather%22"
        f"&time%3E={start_str}"
    )
    try:
        df = pd.read_csv(url, skiprows=[1])
        df["time"] = pd.to_datetime(df["time"], format="%Y-%m-%dT%H:%M:%SZ", utc=True)
        df = df.rename(columns={
            "air_Pressure": "pressure_msl",
            "air_temperature": "temperature_2m",
            "humidity": "relative_humidity_2m",
            "wind_direction": "wind_direction_10m",
            "wind_gust": "wind_gusts_10m",
            "wind_speed": "wind_speed_10m"
        })
        df["wind_speed_10m"] *= 1.94384
        df["wind_gusts_10m"] *= 1.94384
        df = df.sort_values("time")
        return df
    except Exception as e:
        print(f"Error fetching historical weather data: {e}")
        return pd.DataFrame()

@app.route('/')
@login_required
def dashboard():
    now_utc = datetime.now(pytz.UTC)
    result = fetch_live_data(now_utc)
    tide_df = get_historical_tide_data()
    weather_df = get_historical_weather_data()
    tide_graph_data = {
        "times": tide_df["time"].dt.strftime("%H:%M").tolist() if not tide_df.empty else [],
        "levels_lat": tide_df["Water_Level_LAT"].tolist() if not tide_df.empty else [],
        "levels_od": tide_df["Water_Level_OD_Malin"].tolist() if not tide_df.empty else []
    }
    tide_table_data = tide_df.to_dict('records') if not tide_df.empty else []
    weather_graph_data = {
        "times": weather_df["time"].dt.strftime("%H:%M").tolist() if not weather_df.empty else [],
        "temperatures": weather_df["temperature_2m"].tolist() if not weather_df.empty else [],
        "humidities": weather_df["relative_humidity_2m"].tolist() if not weather_df.empty else [],
        "pressures": weather_df["pressure_msl"].tolist() if not weather_df.empty else [],
        "wind_speeds": weather_df["wind_speed_10m"].tolist() if not weather_df.empty else [],
        "wind_directions": weather_df["wind_direction_10m"].tolist() if not weather_df.empty else [],
        "wind_gusts": weather_df["wind_gusts_10m"].tolist() if not weather_df.empty else []
    }
    weather_table_data = weather_df.to_dict('records') if not weather_df.empty else []
    mapped_result = {
        "water_level_lat": result.get("Water_Level_LAT", "N/A"),
        "water_level_od_malin": result.get("Water_Level_OD_Malin", "N/A"),
        "temp": result["temperature"],
        "humidity": result["humidity"],
        "pressure": result["pressure"],
        "wind_speed": result["wind_speed"],
        "wind_gust": result["wind_gust"],
        "wind_dir_degrees": result.get("wind_dir_degrees", "N/A"),
        "wind_dir_compass": result.get("wind_direction_10m", "N/A"),
        "beaufort": get_beaufort_scale(result["wind_speed"]),
        "sunrise_today": result["sunrise_today"],
        "sunset_today": result["sunset_today"],
        "sunrise_tomorrow": result["sunrise_tomorrow"],
        "sunset_tomorrow": result["sunset_tomorrow"],
        "moonrise_today": result["moonrise_today"],
        "moonset_today": result["moonset_today"],
        "moonrise_tomorrow": result["moonrise_tomorrow"],
        "moonset_tomorrow": result["moonset_tomorrow"],
        "moon_phase": result["moon_phase"],
    }
    return render_template(
        "dashboard.html",
        username="Ahoy there!",
        result=mapped_result,
        local_time=now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        tide_graph_data=json.dumps(tide_graph_data, cls=CustomJSONEncoder),
        weather_graph_data=json.dumps(weather_graph_data, cls=CustomJSONEncoder),
        tide_table_data=tide_table_data,
        weather_table_data=weather_table_data
    )

@app.route('/logout')
def logout():
    return redirect(url_for('security.logout'))

def deg_to_compass(deg):
    directions = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
    return directions[int((deg + 22.5) % 360 / 45)] if deg is not None else "N/A"

def get_moon_phase_name(phase_number):
    if phase_number < 0.05 or phase_number > 0.95:
        return "New Moon"
    elif phase_number < 0.2:
        return "Waxing Crescent"
    elif phase_number < 0.3:
        return "First Quarter"
    elif phase_number < 0.45:
        return "Waxing Gibbous"
    elif phase_number < 0.55:
        return "Full Moon"
    elif phase_number < 0.7:
        return "Waning Gibbous"
    elif phase_number < 0.8:
        return "Last Quarter"
    else:
        return "Waning Crescent"

def safe_round(value, digits=2):
    try:
        if isinstance(value, pd.Series):
            value = value.iloc[0]
        return round(float(value), digits)
    except (TypeError, ValueError):
        return "N/A"

def get_sun_moon_times(lat, lon, date, tz):
    obs = ephem.Observer()
    obs.lat = str(lat)
    obs.long = str(lon)
    obs.date = date
    try:
        sunrise = obs.previous_rising(ephem.Sun())
        sunset = obs.next_setting(ephem.Sun())
        moonrise = obs.previous_rising(ephem.Moon())
        moonset = obs.next_setting(ephem.Moon())
        moon = ephem.Moon(obs)
        moon_phase = moon.moon_phase
        sunrise_local = ephem.localtime(sunrise).astimezone(tz)
        sunset_local = ephem.localtime(sunset).astimezone(tz)
        moonrise_local = ephem.localtime(moonrise).astimezone(tz) if moonrise else None
        moonset_local = ephem.localtime(moonset).astimezone(tz) if moonset else None
        return (
            sunrise_local.strftime("%H:%M"),
            sunset_local.strftime("%H:%M"),
            moonrise_local.strftime("%H:%M") if moonrise_local else "No moonrise",
            moonset_local.strftime("%H:%M") if moonset_local else "No moonset",
            moon_phase
        )
    except Exception as e:
        print(f"Error in astronomical calculations: {e}")
        return "N/A", "N/A", "N/A", "N/A", "N/A"

def get_beaufort_scale(knots):
    try:
        knots = float(knots)
    except (TypeError, ValueError):
        return "N/A"
    if knots < 1:
        return "0 (Calm)"
    elif knots < 4:
        return "1 (Light Air)"
    elif knots < 7:
        return "2 (Light Breeze)"
    elif knots < 11:
        return "3 (Gentle Breeze)"
    elif knots < 16:
        return "4 (Moderate Breeze)"
    elif knots < 22:
        return "5 (Fresh Breeze)"
    elif knots < 28:
        return "6 (Strong Breeze)"
    elif knots < 34:
        return "7 (Near Gale)"
    elif knots < 41:
        return "8 (Gale)"
    elif knots < 48:
        return "9 (Strong Gale)"
    elif knots < 56:
        return "10 (Storm)"
    elif knots < 64:
        return "11 (Violent Storm)"
    else:
        return "12 (Hurricane)"

def fetch_live_data(selected_dt):
    lat, lon = 55.1333, -7.45
    tz = pytz.timezone('Europe/Dublin')
    local_dt = selected_dt.astimezone(tz)
    try:
        tide_data = get_tide_data()
    except Exception as e:
        print(f"[ERROR] Tide API: {e}")
        tide_data = {
            "Water_Level_LAT": "N/A",
            "Water_Level_OD_Malin": "N/A"
        }
    today = local_dt.date()
    (sunrise_today, sunset_today, moonrise_today, moonset_today, moon_phase_num) = get_sun_moon_times(lat, lon, today, tz)
    tomorrow = today + timedelta(days=1)
    (sunrise_tomorrow, sunset_tomorrow, moonrise_tomorrow, moonset_tomorrow, _) = get_sun_moon_times(lat, lon, tomorrow, tz)
    moon_phase_name = get_moon_phase_name(moon_phase_num) if moon_phase_num != "N/A" else "N/A"
    try:
        weather = get_weather_data()
        temperature = safe_round(weather["temperature_2m"])
        humidity = safe_round(weather["relative_humidity_2m"])
        pressure = safe_round(weather["pressure_msl"])
        wind_speed = safe_round(weather["wind_speed_10m"]) * 1.94384
        wind_gust = safe_round(weather["wind_gusts_10m"]) * 1.94384
        wind_speed = round(wind_speed, 2)
        wind_gust = round(wind_gust, 2)
        try:
            wind_dir = weather["wind_direction_10m"]
            if isinstance(wind_dir, pd.Series):
                wind_dir = wind_dir.iloc[0]
            wind_dir_degrees = float(wind_dir)
            wind_dir_compass = deg_to_compass(wind_dir_degrees)
        except (TypeError, ValueError):
            wind_dir_degrees = "N/A"
            wind_dir_compass = weather.get("wind_direction_10m", "N/A")
    except Exception as e:
        print(f"[ERROR] Weather API: {e}")
        temperature = humidity = pressure = wind_speed = wind_gust = "N/A"
        wind_dir_degrees = "N/A"
        wind_dir_compass = "N/A"
    return {
        "Water_Level_LAT": tide_data.get("Water_Level_LAT", "N/A"),
        "Water_Level_OD_Malin": tide_data.get("Water_Level_OD_Malin", "N/A"),
        "temperature": temperature,
        "humidity": humidity,
        "pressure": pressure,
        "wind_speed": wind_speed,
        "wind_gust": wind_gust,
        "wind_dir_degrees": wind_dir_degrees,
        "wind_direction_10m": wind_dir_compass,
        "sunrise_today": sunrise_today,
        "sunset_today": sunset_today,
        "sunrise_tomorrow": sunrise_tomorrow,
        "sunset_tomorrow": sunset_tomorrow,
        "moonrise_today": moonrise_today,
        "moonset_today": moonset_today,
        "moonrise_tomorrow": moonrise_tomorrow,
        "moonset_tomorrow": moonset_tomorrow,
        "moon_phase": moon_phase_name
    }

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
