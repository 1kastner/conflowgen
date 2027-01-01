import datetime
import unittest
from unittest.mock import patch

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import (
    AreaThroughput,
    ContainerVolumeByVehicleType,
    OutboundUsedAndMaximumCapacity,
    TerminalThroughputComparison,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.previews.terminal_throughput_preview import TerminalThroughputPreview


class TestTerminalThroughputPreview(unittest.TestCase):
    def setUp(self):
        DataSummariesCache.reset_cache()

    @patch("conflowgen.previews.terminal_throughput_preview.ContainerLengthDistributionRepository.get_teu_factor")
    @patch("conflowgen.previews.terminal_throughput_preview.InboundAndOutboundVehicleCapacityPreview")
    def test_yard_counts_all_inbound_containers_once(self, capacity_preview, get_teu_factor):
        get_teu_factor.return_value = 2.0
        inbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.feeder: 100, ModeOfTransport.train: 20, ModeOfTransport.truck: 25},
            containers=None,
        )
        outbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.feeder: 70, ModeOfTransport.train: 30, ModeOfTransport.truck: 40},
            containers=None,
        )
        capacity_preview.return_value.get_inbound_capacity_of_vehicles.return_value = inbound
        capacity_preview.return_value.get_outbound_capacity_of_vehicles.return_value = (
            OutboundUsedAndMaximumCapacity(used=outbound, maximum=outbound)
        )
        preview = TerminalThroughputPreview(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 11),
            transportation_buffer=0.2,
        )

        self.assertEqual(
            TerminalThroughputComparison(
                quayside=AreaThroughput(8.5, 17),
                yard=AreaThroughput(7.25, 14.5),
                truck_gate=AreaThroughput(3.25, 6.5),
                rail_gate=AreaThroughput(2.5, 5),
            ),
            preview.get_throughput_comparison(),
        )
        self.assertEqual(
            AreaThroughput(50.75, 101.5),
            preview.get_throughput_comparison(period="week").yard,
        )

    @patch("conflowgen.previews.terminal_throughput_preview.ContainerLengthDistributionRepository.get_teu_factor")
    @patch("conflowgen.previews.terminal_throughput_preview.InboundAndOutboundVehicleCapacityPreview")
    def test_invalid_period_is_rejected_before_calculating(self, capacity_preview, get_teu_factor):
        preview = TerminalThroughputPreview(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 11),
            transportation_buffer=0.2,
        )

        with self.assertRaisesRegex(ValueError, "Invalid period 'invalid'"):
            preview.get_throughput_comparison(period="invalid")

        get_teu_factor.assert_not_called()
        capacity_preview.return_value.get_inbound_capacity_of_vehicles.assert_not_called()
