import unittest
from foodOnline_main.geo import coordinates, distance_km, search_radius

class GeoTests(unittest.TestCase):
    def test_distance(self):
        self.assertAlmostEqual(distance_km((0,0),(0,1)),111.195,places=2)
        self.assertEqual(distance_km((52,4),(52,4)),0)
    def test_invalid(self):
        for lat, lon in [("nan",0),(91,0),(0,181),(None,0)]:
            self.assertIsNone(coordinates(lat,lon))
        for value in ["nan","inf","-1","1001",None]:
            self.assertIsNone(search_radius(value))
    def test_coordinates(self):
        self.assertEqual(coordinates("52.37","4.89"),(52.37,4.89))
        self.assertEqual(search_radius("15"),15)
