# Run with: python manage.py test routes
from django.test import SimpleTestCase
from .risk import classify_weather

class RiskBoundaryTests(SimpleTestCase):
    def test_wind_boundaries(self):
        self.assertEqual(classify_weather(24.99, 0, 0, 10000)["wind_level"], "Low")
        self.assertEqual(classify_weather(25, 0, 0, 10000)["wind_level"], "Moderate")
        self.assertEqual(classify_weather(35, 0, 0, 10000)["wind_level"], "High")
        self.assertEqual(classify_weather(45, 0, 0, 10000)["wind_level"], "Severe")
        self.assertEqual(classify_weather(55, 0, 0, 10000)["level"], "No Travel")

    def test_rain_and_snow(self):
        self.assertEqual(classify_weather(0, .10, 0, 10000)["rain_level"], "Moderate")
        self.assertEqual(classify_weather(0, .50, 0, 10000)["rain_level"], "Severe")
        self.assertEqual(classify_weather(0, 0, .5, 10000)["snow_level"], "Moderate")

    def test_load_rules(self):
        self.assertEqual(classify_weather(45, 0, 0, 30001)["level"], "No Travel")
        self.assertEqual(classify_weather(35, 0, 0, 40001)["level"], "Severe")
