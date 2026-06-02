# -*- coding: utf-8 -*-
from __future__ import annotations

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except Exception:
    arabic_reshaper = None
    get_display = None

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

from crisis_logic import (
    GOVERNORATES,
    analyze_crisis_risk,
    format_analysis_for_share,
    get_current_weather,
    get_live_earthquakes_syria,
    init_database,
    list_reports,
    save_report,
)


COLORS = {
    "bg": (0.95, 0.98, 1, 1),
    "card": (1, 1, 1, 1),
    "primary": (0.02, 0.45, 0.40, 1),
    "primary2": (0.04, 0.61, 0.52, 1),
    "danger": (0.85, 0.12, 0.12, 1),
    "text": (0.05, 0.12, 0.22, 1),
    "muted": (0.35, 0.40, 0.48, 1),
}


def ar(text: object) -> str:
    s = str(text)
    if arabic_reshaper and get_display:
        try:
            return get_display(arabic_reshaper.reshape(s))
        except Exception:
            return s
    return s


class BaseScreen(Screen):
    def root(self) -> BoxLayout:
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        root.canvas.before.clear()
        return root

    def title(self, text: str) -> Label:
        return Label(
            text=ar(text),
            size_hint_y=None,
            height=dp(48),
            font_size="22sp",
            bold=True,
            color=COLORS["text"],
            halign="right",
            valign="middle",
        )

    def label(self, text: str, height: int = 34, size: str = "16sp", color="text") -> Label:
        lbl = Label(
            text=ar(text),
            size_hint_y=None,
            height=dp(height),
            font_size=size,
            color=COLORS[color],
            halign="right",
            valign="middle",
        )
        lbl.bind(size=lambda instance, _: setattr(instance, "text_size", instance.size))
        return lbl

    def btn(self, text: str, callback, bg="primary") -> Button:
        b = Button(
            text=ar(text),
            size_hint_y=None,
            height=dp(46),
            background_color=COLORS[bg],
            color=(1, 1, 1, 1),
            font_size="16sp",
            bold=True,
        )
        b.bind(on_press=callback)
        return b

    def go(self, name: str):
        self.manager.current = name


class LoginScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(Label(text="🇸🇾", font_size="54sp", size_hint_y=None, height=dp(80)))
        root.add_widget(self.title("النظام الوطني لتوقع الأزمات"))
        root.add_widget(self.label("نسخة موبايل قابلة للبناء والمشاركة", 36, "15sp", "muted"))
        self.username = TextInput(text="user", hint_text=ar("اسم المستخدم"), multiline=False, size_hint_y=None, height=dp(48), halign="right")
        self.password = TextInput(text="user123", hint_text=ar("كلمة المرور"), password=True, multiline=False, size_hint_y=None, height=dp(48), halign="right")
        root.add_widget(self.username)
        root.add_widget(self.password)
        root.add_widget(self.btn("دخول", self.login))
        root.add_widget(self.label("تجريبي: user / user123 أو admin / admin123", 50, "14sp", "muted"))
        self.add_widget(root)

    def login(self, *_):
        user = self.username.text.strip()
        pwd = self.password.text.strip()
        if (user, pwd) in [("user", "user123"), ("admin", "admin123")]:
            self.go("dashboard")
        else:
            self.password.text = ""
            Clipboard.copy("بيانات الدخول التجريبية: user / user123")


class DashboardScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("لوحة القيادة"))
        root.add_widget(self.label("اختر الخدمة المطلوبة من التطبيق", 40, "16sp", "muted"))
        root.add_widget(self.btn("🔮 توقع أزمة", lambda *_: self.go("predict")))
        root.add_widget(self.btn("🌦️ تنبؤات الطقس", lambda *_: self.go("weather")))
        root.add_widget(self.btn("🌍 الكوارث الطبيعية", lambda *_: self.go("disasters")))
        root.add_widget(self.btn("📝 تقديم بلاغ", lambda *_: self.go("report")))
        root.add_widget(self.btn("📋 البلاغات المحفوظة", lambda *_: self.go("reports")))
        root.add_widget(self.btn("ℹ️ عن التطبيق", lambda *_: self.go("about")))
        root.add_widget(self.btn("خروج", lambda *_: self.go("login"), bg="danger"))
        self.add_widget(root)


class PredictScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("توقع أزمة"))
        self.gov = Spinner(text=ar("دمشق"), values=[ar(x) for x in GOVERNORATES.keys()], size_hint_y=None, height=dp(48))
        self.gov.bind(text=self.update_districts)
        self.district = Spinner(text=ar("المزة"), values=[ar(x) for x in GOVERNORATES["دمشق"]["districts"]], size_hint_y=None, height=dp(48))
        root.add_widget(self.label("المحافظة"))
        root.add_widget(self.gov)
        root.add_widget(self.label("المنطقة"))
        root.add_widget(self.district)
        root.add_widget(self.btn("تحليل وتوقع", self.analyze))
        self.result = self.label("اضغط زر التحليل لعرض النتيجة", 260, "16sp", "text")
        root.add_widget(self.result)
        root.add_widget(self.btn("نسخ / مشاركة النتيجة", self.share))
        root.add_widget(self.btn("رجوع", lambda *_: self.go("dashboard")))
        self.last_share = ""
        self.add_widget(root)

    def real_gov(self) -> str:
        displayed = self.gov.text
        for gov in GOVERNORATES:
            if ar(gov) == displayed or gov == displayed:
                return gov
        return "دمشق"

    def real_district(self) -> str:
        displayed = self.district.text
        for d in GOVERNORATES[self.real_gov()]["districts"]:
            if ar(d) == displayed or d == displayed:
                return d
        return GOVERNORATES[self.real_gov()]["districts"][0]

    def update_districts(self, *_):
        gov = self.real_gov()
        vals = [ar(x) for x in GOVERNORATES[gov]["districts"]]
        self.district.values = vals
        self.district.text = vals[0]

    def analyze(self, *_):
        self.result.text = ar("جاري جلب البيانات وتحليل المؤشرات...")
        Clock.schedule_once(lambda dt: self._analyze_now(), 0.1)

    def _analyze_now(self):
        res = analyze_crisis_risk(self.real_gov(), self.real_district())
        self.last_share = format_analysis_for_share(res)
        self.result.text = ar(self.last_share)

    def share(self, *_):
        Clipboard.copy(self.last_share or "لا توجد نتيجة بعد")
        self.result.text = ar((self.last_share or "لا توجد نتيجة بعد") + "\n\nتم نسخ النص ويمكن لصقه في واتساب أو البريد.")


class WeatherScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("تنبؤات الطقس"))
        self.gov = Spinner(text=ar("دمشق"), values=[ar(x) for x in GOVERNORATES.keys()], size_hint_y=None, height=dp(48))
        root.add_widget(self.gov)
        root.add_widget(self.btn("عرض الطقس", self.show_weather))
        self.out = self.label("", 260, "17sp")
        root.add_widget(self.out)
        root.add_widget(self.btn("رجوع", lambda *_: self.go("dashboard")))
        self.add_widget(root)

    def gov_name(self):
        for gov in GOVERNORATES:
            if ar(gov) == self.gov.text or gov == self.gov.text:
                return gov
        return "دمشق"

    def show_weather(self, *_):
        w = get_current_weather(self.gov_name())
        self.out.text = ar(f"المحافظة: {self.gov_name()}\nالحالة: {w['condition']}\nالحرارة: {w['temp']}°C\nالرطوبة: {w['humidity']}%\nالرياح: {w['wind']} كم/س\nمؤشر خطر الطقس: {w['weather_risk']}%")


class DisastersScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("الكوارث الطبيعية"))
        root.add_widget(self.btn("تحديث الزلازل القريبة", self.load))
        self.out = self.label("اضغط تحديث لجلب بيانات USGS", 360, "15sp")
        root.add_widget(self.out)
        root.add_widget(self.btn("رجوع", lambda *_: self.go("dashboard")))
        self.add_widget(root)

    def load(self, *_):
        eqs = get_live_earthquakes_syria(12)
        if not eqs:
            self.out.text = ar("لا توجد زلازل مرصودة حالياً ضمن نطاق سوريا أو تعذر الاتصال.")
            return
        lines = ["آخر الزلازل ضمن نطاق سوريا:"]
        for e in eqs:
            lines.append(f"• {e['time']} | قوة {e['mag']} | {e['place']}")
        self.out.text = ar("\n".join(lines))


class ReportScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("تقديم بلاغ"))
        self.gov = Spinner(text=ar("دمشق"), values=[ar(x) for x in GOVERNORATES.keys()], size_hint_y=None, height=dp(48))
        self.kind = Spinner(text=ar("طقس شديد"), values=[ar(x) for x in ["طقس شديد", "فيضان", "حريق", "زلزال", "ضرر بنية تحتية", "أخرى"]], size_hint_y=None, height=dp(48))
        self.details = TextInput(hint_text=ar("اكتب تفاصيل البلاغ"), multiline=True, size_hint_y=None, height=dp(120), halign="right")
        root.add_widget(self.gov)
        root.add_widget(self.kind)
        root.add_widget(self.details)
        root.add_widget(self.btn("حفظ البلاغ", self.save))
        self.msg = self.label("", 80, "15sp")
        root.add_widget(self.msg)
        root.add_widget(self.btn("رجوع", lambda *_: self.go("dashboard")))
        self.add_widget(root)

    def _gov(self):
        for gov in GOVERNORATES:
            if ar(gov) == self.gov.text or gov == self.gov.text:
                return gov
        return "دمشق"

    def save(self, *_):
        gov = self._gov()
        district = GOVERNORATES[gov]["districts"][0]
        kind = self.kind.text[::-1] if False else self.kind.text
        details = self.details.text.strip() or "بدون تفاصيل"
        res = analyze_crisis_risk(gov, district)
        save_report(gov, district, kind, details, res["score"])
        self.msg.text = ar("تم حفظ البلاغ محلياً داخل التطبيق.")
        self.details.text = ""


class ReportsScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("البلاغات المحفوظة"))
        scroll = ScrollView()
        box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        box.bind(minimum_height=box.setter("height"))
        rows = list_reports(30)
        if not rows:
            box.add_widget(self.label("لا توجد بلاغات محفوظة بعد.", 80))
        for created, gov, district, kind, risk, details in rows:
            box.add_widget(self.label(f"{created}\n{gov} / {district}\n{kind} - خطر {risk}%\n{details}", 120, "14sp"))
        scroll.add_widget(box)
        root.add_widget(scroll)
        root.add_widget(self.btn("رجوع", lambda *_: self.go("dashboard")))
        self.add_widget(root)


class AboutScreen(BaseScreen):
    def on_pre_enter(self):
        self.clear_widgets()
        root = self.root()
        root.add_widget(self.title("عن التطبيق"))
        root.add_widget(self.label(
            "هذه نسخة موبايل أولية من النظام الوطني لتوقع الأزمات.\n"
            "تعرض مؤشرات الطقس والزلازل والحرائق عند توفر مفاتيح الربط، وتحفظ البلاغات محلياً، وتسمح بنسخ نتيجة التحليل لمشاركتها.\n\n"
            "ملاحظة مهمة: النتائج تقديرية وليست بديلاً عن بيانات الجهات الرسمية أو غرف العمليات.",
            320,
            "16sp",
        ))
        root.add_widget(self.btn("رجوع", lambda *_: self.go("dashboard")))
        self.add_widget(root)


class CrisisMobileApp(App):
    title = "النظام الوطني لتوقع الأزمات"

    def build(self):
        init_database()
        sm = ScreenManager()
        sm.add_widget(LoginScreen(name="login"))
        sm.add_widget(DashboardScreen(name="dashboard"))
        sm.add_widget(PredictScreen(name="predict"))
        sm.add_widget(WeatherScreen(name="weather"))
        sm.add_widget(DisastersScreen(name="disasters"))
        sm.add_widget(ReportScreen(name="report"))
        sm.add_widget(ReportsScreen(name="reports"))
        sm.add_widget(AboutScreen(name="about"))
        return sm


if __name__ == "__main__":
    CrisisMobileApp().run()
