from django.test import SimpleTestCase
from .risk import classify_weather

class RiskEngineTests(SimpleTestCase):
    def test_wind_load_rules(self):
        self.assertEqual(classify_weather(55, 0, 0, 1000)["level"], "No Travel")
        self.assertEqual(classify_weather(50, 0, 0, 30001)["level"], "No Travel")
        self.assertEqual(classify_weather(40, 0, 0, 40001)["level"], "Severe")
    def test_weather_thresholds(self):
        self.assertEqual(classify_weather(24.9, 0, 0, 0)["level"], "Low")
        self.assertEqual(classify_weather(25, 0, 0, 0)["level"], "Moderate")
        self.assertEqual(classify_weather(35, 0, 0, 0)["level"], "High")
        self.assertEqual(classify_weather(45, 0, 0, 0)["level"], "Severe")
