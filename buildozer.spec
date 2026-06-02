[app]
title = النظام الوطني لتوقع الأزمات
package.name = crisisforecast
package.domain = org.syria.crisis
source.dir = .
source.include_exts = py,png,jpg,kv,json,txt,md
version = 0.1.0
requirements = python3,kivy==2.3.0,requests,arabic-reshaper,python-bidi,urllib3,certifi,charset-normalizer,idna
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 35
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a
# ضع مفتاح NASA FIRMS هنا إن رغبت قبل البناء:
# android.add_src = 
# p4a.extra_args = --env NASA_FIRMS_API_KEY=YOUR_KEY

[buildozer]
log_level = 2
warn_on_root = 0
