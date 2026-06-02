# -*- coding: utf-8 -*-
"""
منطق مبسط لتطبيق النظام الوطني لتوقع الأزمات - نسخة موبايل.
هذه النسخة لا تستخدم Tkinter لأنها مخصصة للهاتف عبر Kivy/Android.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import requests

APP_DIR = Path(os.environ.get("CRISIS_APP_DIR", "."))
CACHE_DIR = APP_DIR / "cache"
CACHE_DIR.mkdir(exist_ok=True)
DB_PATH = APP_DIR / "crisis_mobile.db"

GOVERNORATES: Dict[str, Dict[str, Any]] = {
    "دمشق": {"en": "Damascus", "districts": ["المزة", "القدم", "الميدان", "الشاغور", "القابون", "برزة", "جوبر", "كفر سوسة"], "coordinates": (33.5138, 36.2765)},
    "ريف دمشق": {"en": "Rif Dimashq", "districts": ["دوما", "حرستا", "داريا", "سبينة", "صحنايا", "أشرفية صحنايا", "جديدة عرطوز"], "coordinates": (33.5000, 36.3000)},
    "حلب": {"en": "Aleppo", "districts": ["السليمانية", "الجميلية", "الشهباء", "الحمدانية", "ميدان", "كلاسة"], "coordinates": (36.2021, 37.1343)},
    "حمص": {"en": "Homs", "districts": ["الوعر", "الإنشاءات", "الزبدرية", "الغوطة", "باب تدمر"], "coordinates": (34.7268, 36.7139)},
    "اللاذقية": {"en": "Latakia", "districts": ["الرمل الجنوبي", "الرمل الشمالي", "صلاح الدين", "المعلم", "المينا"], "coordinates": (35.5318, 35.7904)},
    "طرطوس": {"en": "Tartous", "districts": ["الميناء", "الروضة", "الأوزاعي", "الشيخ سعد"], "coordinates": (34.8880, 35.8864)},
    "حماة": {"en": "Hama", "districts": ["الحاضر", "المنشية", "الملعب", "المربع الجنوبي"], "coordinates": (35.1378, 36.7528)},
    "دير الزور": {"en": "Deir ez-Zor", "districts": ["الحويقة", "القصور", "الجميلية", "العمال"], "coordinates": (35.3275, 40.1400)},
    "الحسكة": {"en": "Al-Hasakah", "districts": ["الكلاسة", "الزهور", "الناصرة", "غويران"], "coordinates": (36.4833, 40.7500)},
    "الرقة": {"en": "Ar-Raqqah", "districts": ["الروضة", "المنصور", "اليرموك", "السبع بحرات"], "coordinates": (35.9500, 39.0167)},
    "إدلب": {"en": "Idlib", "districts": ["حزانو", "الكلاسة", "الخالدية", "الصوامع"], "coordinates": (35.9333, 36.6333)},
    "درعا": {"en": "Daraa", "districts": ["المنشية", "السبيل", "المخيم", "طفس"], "coordinates": (32.6167, 36.1000)},
    "السويداء": {"en": "As-Suwayda", "districts": ["المربع", "السلطان", "المزرعة", "سهوة"], "coordinates": (32.7000, 36.5667)},
    "القنيطرة": {"en": "Quneitra", "districts": ["الجلود", "القلب", "خان عرنبة", "مجدل شمس"], "coordinates": (33.1167, 35.8167)},
}

SECURITY_RISK = {
    "دمشق": 18, "ريف دمشق": 25, "حلب": 35, "حمص": 28, "اللاذقية": 18,
    "طرطوس": 15, "حماة": 28, "دير الزور": 48, "الحسكة": 45, "الرقة": 42,
    "إدلب": 55, "درعا": 35, "السويداء": 30, "القنيطرة": 32,
}
INFRA_RISK = {
    "دمشق": 22, "ريف دمشق": 30, "حلب": 45, "حمص": 38, "اللاذقية": 25,
    "طرطوس": 24, "حماة": 35, "دير الزور": 55, "الحسكة": 48, "الرقة": 52,
    "إدلب": 50, "درعا": 40, "السويداء": 34, "القنيطرة": 37,
}


def init_database() -> None:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            governorate TEXT NOT NULL,
            district TEXT NOT NULL,
            crisis_type TEXT NOT NULL,
            details TEXT NOT NULL,
            risk INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def save_cache(key: str, data: Any, ttl_seconds: int = 3600) -> None:
    try:
        with open(CACHE_DIR / f"{key}.json", "w", encoding="utf-8") as f:
            json.dump({"timestamp": time.time(), "ttl": ttl_seconds, "data": data}, f, ensure_ascii=False)
    except Exception:
        pass


def load_cache(key: str) -> Any | None:
    try:
        path = CACHE_DIR / f"{key}.json"
        if not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if time.time() - cached["timestamp"] < cached.get("ttl", 3600):
            return cached["data"]
    except Exception:
        return None
    return None


def calculate_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_current_weather(governorate: str) -> Dict[str, Any]:
    cache_key = f"weather_{governorate}"
    cached = load_cache(cache_key)
    if cached:
        return cached
    lat, lon = GOVERNORATES[governorate]["coordinates"]
    default = {"temp": 22, "humidity": 50, "wind": 10, "condition": "غير متاح", "weather_risk": 20}
    try:
        r = requests.get(f"https://wttr.in/{lat},{lon}?format=j1", timeout=12)
        r.raise_for_status()
        current = r.json().get("current_condition", [{}])[0]
        temp = int(float(current.get("temp_C", 22)))
        hum = int(float(current.get("humidity", 50)))
        wind = int(float(current.get("windspeedKmph", 10)))
        cond = current.get("weatherDesc", [{}])[0].get("value", "Clear")
        risk = 0
        risk += 35 if temp >= 40 else 25 if temp >= 35 or temp <= 3 else 10
        risk += 20 if hum >= 85 else 15 if hum <= 20 else 5
        risk += 30 if wind >= 50 else 20 if wind >= 30 else 5
        c = cond.lower()
        if "thunder" in c or "storm" in c:
            risk += 30; cond_ar = "عاصفة ⛈️"
        elif "rain" in c:
            risk += 20; cond_ar = "مطر 🌧️"
        elif "cloud" in c or "overcast" in c:
            risk += 10; cond_ar = "غائم ☁️"
        elif "sunny" in c or "clear" in c:
            risk += 5; cond_ar = "صحو ☀️"
        else:
            risk += 10; cond_ar = cond
        result = {"temp": temp, "humidity": hum, "wind": wind, "condition": cond_ar, "weather_risk": min(100, risk)}
        save_cache(cache_key, result, 300)
        return result
    except Exception:
        return default


def get_live_earthquakes_syria(limit: int = 10) -> List[Dict[str, Any]]:
    cached = load_cache("earthquakes_syria")
    if cached:
        return cached[:limit]
    try:
        url = "https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&limit=80&minmagnitude=2.0&orderby=time"
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        eqs: List[Dict[str, Any]] = []
        for eq in r.json().get("features", []):
            props = eq.get("properties", {})
            coords = eq.get("geometry", {}).get("coordinates", [0, 0, 0])
            lon, lat = coords[0], coords[1]
            if 32.0 < lat < 37.7 and 35.0 < lon < 42.8:
                eqs.append({
                    "mag": props.get("mag") or 0,
                    "place": props.get("place") or "موقع غير معروف",
                    "time": datetime.fromtimestamp((props.get("time") or 0) / 1000).strftime("%Y-%m-%d %H:%M"),
                    "lat": lat, "lon": lon,
                })
        save_cache("earthquakes_syria", eqs, 600)
        return eqs[:limit]
    except Exception:
        return []


def get_live_fires_syria(limit: int = 20) -> List[Dict[str, Any]]:
    # مفتاح NASA اختياري. ضع المفتاح في متغير بيئة NASA_FIRMS_API_KEY عند البناء أو التشغيل.
    api_key = os.environ.get("NASA_FIRMS_API_KEY", "")
    if not api_key:
        return []
    cached = load_cache("fires_syria")
    if cached:
        return cached[:limit]
    try:
        # VIIRS آخر 24 ساعة حول سوريا تقريبياً.
        url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{api_key}/VIIRS_SNPP_NRT/35,32,43,38/1"
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        lines = [x for x in r.text.splitlines() if x.strip()]
        if len(lines) < 2:
            return []
        headers = [h.strip() for h in lines[0].split(',')]
        fires = []
        for row in lines[1:]:
            cols = [c.strip() for c in row.split(',')]
            item = dict(zip(headers, cols))
            try:
                fires.append({
                    "lat": float(item.get("latitude", 0)),
                    "lon": float(item.get("longitude", 0)),
                    "brightness": item.get("bright_ti4") or item.get("brightness") or "",
                    "time": f"{item.get('acq_date','')} {item.get('acq_time','')}",
                })
            except Exception:
                continue
        save_cache("fires_syria", fires, 1800)
        return fires[:limit]
    except Exception:
        return []


def risk_level(score: int) -> str:
    if score >= 75:
        return "خطر عالٍ"
    if score >= 50:
        return "خطر متوسط"
    if score >= 25:
        return "خطر منخفض"
    return "مستقر"


def analyze_crisis_risk(governorate: str, district: str) -> Dict[str, Any]:
    weather = get_current_weather(governorate)
    gov_lat, gov_lon = GOVERNORATES[governorate]["coordinates"]

    eq_risk = 5
    nearest_eq_text = "لا توجد زلازل مؤثرة قريبة ضمن البيانات الحالية"
    nearest_distance = None
    for eq in get_live_earthquakes_syria(20):
        dist = calculate_distance_km(gov_lat, gov_lon, eq["lat"], eq["lon"])
        if nearest_distance is None or dist < nearest_distance:
            nearest_distance = dist
            nearest_eq_text = f"أقرب زلزال: {dist:.0f} كم، قوة {eq.get('mag', 0)}"
        mag = float(eq.get("mag") or 0)
        if dist <= 100:
            eq_risk = max(eq_risk, int(mag * 18))
        elif dist <= 250:
            eq_risk = max(eq_risk, int(mag * 10))
        elif dist <= 500:
            eq_risk = max(eq_risk, int(mag * 5))
    eq_risk = min(100, eq_risk)

    fire_risk = 0
    nearest_fire_text = "لم يتم ربط مفتاح NASA FIRMS أو لا توجد حرائق قريبة حالياً"
    nearest_fire_distance = None
    nearby_fires = 0
    for fire in get_live_fires_syria(40):
        dist = calculate_distance_km(gov_lat, gov_lon, fire["lat"], fire["lon"])
        if nearest_fire_distance is None or dist < nearest_fire_distance:
            nearest_fire_distance = dist
            nearest_fire_text = f"أقرب بؤرة حرارية: {dist:.0f} كم"
        if dist <= 50:
            fire_risk = max(fire_risk, 80); nearby_fires += 1
        elif dist <= 100:
            fire_risk = max(fire_risk, 50); nearby_fires += 1
        elif dist <= 200:
            fire_risk = max(fire_risk, 25)

    security = SECURITY_RISK.get(governorate, 25)
    infra = INFRA_RISK.get(governorate, 30)
    score = int(
        weather["weather_risk"] * 0.28
        + eq_risk * 0.22
        + fire_risk * 0.18
        + security * 0.17
        + infra * 0.15
    )
    score = max(0, min(100, score))

    if score >= 75:
        recommendation = "إصدار تنبيه فوري، رفع الجاهزية، والتواصل مع الجهات المحلية."
    elif score >= 50:
        recommendation = "تعزيز المراقبة، مراجعة خطط الاستجابة، وتجهيز فرق التدخل."
    elif score >= 25:
        recommendation = "متابعة المؤشرات وتحديث البيانات بشكل دوري."
    else:
        recommendation = "الوضع مستقر حالياً مع استمرار المراقبة الاعتيادية."

    return {
        "governorate": governorate,
        "district": district,
        "score": score,
        "level": risk_level(score),
        "recommendation": recommendation,
        "weather": weather,
        "earthquake_risk": eq_risk,
        "earthquake_note": nearest_eq_text,
        "fire_risk": fire_risk,
        "fire_note": nearest_fire_text,
        "security_risk": security,
        "infrastructure_risk": infra,
        "nearby_fires": nearby_fires,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


def save_report(governorate: str, district: str, crisis_type: str, details: str, risk: int) -> None:
    init_database()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO reports(created_at, governorate, district, crisis_type, details, risk) VALUES(?,?,?,?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M"), governorate, district, crisis_type, details, int(risk)),
    )
    conn.commit()
    conn.close()


def list_reports(limit: int = 30) -> List[Tuple[Any, ...]]:
    init_database()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT created_at, governorate, district, crisis_type, risk, details FROM reports ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    return rows


def format_analysis_for_share(result: Dict[str, Any]) -> str:
    w = result["weather"]
    return (
        "النظام الوطني لتوقع الأزمات - سوريا\n"
        f"المكان: {result['governorate']} / {result['district']}\n"
        f"التاريخ: {result['created_at']}\n"
        f"نسبة الخطر: {result['score']}% - {result['level']}\n"
        f"الطقس: {w['condition']}، الحرارة {w['temp']}°، الرطوبة {w['humidity']}%، الرياح {w['wind']} كم/س\n"
        f"الزلازل: {result['earthquake_note']}\n"
        f"الحرائق: {result['fire_note']}\n"
        f"التوصية: {result['recommendation']}"
    )
