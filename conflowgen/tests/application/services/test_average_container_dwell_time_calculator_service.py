import datetime
import unittest
from collections import defaultdict
from unittest import mock

from conflowgen.application.services.average_container_dwell_time_calculator_service import (
    AverageContainerDwellTimeCalculatorService,
)
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement


def _nested_defaultdict(depth, leaf_factory):
    if depth == 1:
        return defaultdict(leaf_factory)
    return defaultdict(lambda: _nested_defaultdict(depth - 1, leaf_factory))


class TestAverageContainerDwellTimeCalculatorService(unittest.TestCase):
    def test_returns_distribution_weighted_average(self):
        start_date = datetime.date(2025, 1, 1)
        end_date = datetime.date(2025, 1, 31)
        inbound_capacity = mock.Mock(
            containers=defaultdict(float, {ModeOfTransport.train: 2})
        )
        mode_distribution = _nested_defaultdict(2, float)
        mode_distribution[ModeOfTransport.train][ModeOfTransport.feeder] = 0.25
        mode_distribution[ModeOfTransport.train][ModeOfTransport.truck] = 0.75
        length_distribution = defaultdict(
            float, {ContainerLength.twenty_feet: 1}
        )
        storage_distribution = _nested_defaultdict(2, float)
        storage_distribution[ContainerLength.twenty_feet][
            StorageRequirement.standard
        ] = 1
        dwell_time_distributions = _nested_defaultdict(
            3, lambda: mock.Mock(average=0)
        )
        dwell_time_distributions[ModeOfTransport.train][ModeOfTransport.feeder][
            StorageRequirement.standard
        ].average = 10
        dwell_time_distributions[ModeOfTransport.train][ModeOfTransport.truck][
            StorageRequirement.standard
        ].average = 30

        with mock.patch.multiple(
            "conflowgen.application.services.average_container_dwell_time_calculator_service",
            InboundAndOutboundVehicleCapacityCalculatorService=mock.Mock(
                get_inbound_capacity_of_vehicles=mock.Mock(
                    return_value=inbound_capacity
                )
            ),
            ModeOfTransportDistributionManager=mock.Mock(
                return_value=mock.Mock(
                    get_mode_of_transport_distribution=mock.Mock(
                        return_value=mode_distribution
                    )
                )
            ),
            ContainerLengthDistributionManager=mock.Mock(
                return_value=mock.Mock(
                    get_container_length_distribution=mock.Mock(
                        return_value=length_distribution
                    )
                )
            ),
            StorageRequirementDistributionManager=mock.Mock(
                return_value=mock.Mock(
                    get_storage_requirement_distribution=mock.Mock(
                        return_value=storage_distribution
                    )
                )
            ),
            ContainerDwellTimeDistributionRepository=mock.Mock(
                return_value=mock.Mock(
                    get_distributions=mock.Mock(
                        return_value=dwell_time_distributions
                    )
                )
            ),
        ):
            result = AverageContainerDwellTimeCalculatorService.get_average_container_dwell_time(
                start_date, end_date
            )

            inbound_capacity.containers[ModeOfTransport.truck] = 2
            mode_distribution[ModeOfTransport.truck][ModeOfTransport.feeder] = 1
            dwell_time_distributions[ModeOfTransport.truck][ModeOfTransport.feeder][
                StorageRequirement.standard
            ].average = 40
            all_modes = AverageContainerDwellTimeCalculatorService.get_average_container_dwell_time(
                start_date, end_date
            )
            scheduled_only = AverageContainerDwellTimeCalculatorService.get_average_container_dwell_time(
                start_date, end_date, delivering_vehicle_types=ModeOfTransport.get_scheduled_vehicles()
            )

        self.assertEqual(result, 25)
        self.assertEqual(all_modes, 32.5)
        self.assertEqual(scheduled_only, 25)
