import importlib
import unittest

from conflowgen import comparisons


class TestComparisonImports(unittest.TestCase):
    def test_public_imports_and_report_registry(self):
        expected_reports = []
        for module_name, class_name in (
            ("quay_side_throughput", "QuaySideThroughput"),
            ("truck_gate_throughput", "TruckGateThroughput"),
            ("rail_gate_throughput", "RailGateThroughput"),
            ("yard_capacity", "YardCapacity"),
            ("yard_throughput", "YardThroughput"),
        ):
            with self.subTest(comparison=module_name):
                for suffix, class_suffix in (("_comparison", "Comparison"), ("_comparison_report", "ComparisonReport")):
                    module = importlib.import_module(f"conflowgen.comparisons.{module_name}{suffix}")
                    public_name = class_name + class_suffix
                    concrete_class = getattr(module, public_name)
                    self.assertIs(getattr(comparisons, public_name), concrete_class)
                    self.assertEqual(concrete_class.__module__, module.__name__)
                    if class_suffix == "ComparisonReport":
                        expected_reports.append(concrete_class)
        self.assertEqual(list(comparisons.reports), expected_reports)
