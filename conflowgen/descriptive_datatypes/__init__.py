from __future__ import annotations

import datetime
import enum
import typing

from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport


class TransshipmentAndHinterlandSplit(typing.NamedTuple):
    """
    This tuple keeps track of how much of the capacity is transshipment (i.e., dropped off and picked up by a vessel)
    and how much is hinterland (i.e., either dropped off or picked up by a vehicle that is not a vessel, e.g., a train
    or a truck).
    """

    transshipment_capacity: float
    hinterland_capacity: float


class HinterlandModalSplit(typing.NamedTuple):
    """
    This tuple keeps track of how much of the capacity that is either coming from or is destined to the hinterland is
    transported and by which vehicle type.
    """

    train_capacity: float
    barge_capacity: float
    truck_capacity: float


class ContainerVolume(typing.NamedTuple):
    """
    Several KPIs at container terminals can be both expressed in boxes and TEU.
    """

    #: The container volume expressed in TEU
    teu: float

    #: The container volume expressed in number of boxes
    containers: float


class InboundAndOutboundContainerVolume(typing.NamedTuple):
    """
    Note both the inbound and outbound container volume.
    """

    #: The container volume transported by vehicles on their inbound journey
    inbound: ContainerVolume

    #: The container volume transported by vehicles on their outbound journey
    outbound: ContainerVolume


class ContainerVolumeByVehicleType(typing.NamedTuple):
    """
    Several KPIs at container terminals can be both expressed in boxes per hour and TEU per hour (or a different time
    range).
    """

    #: The container volume expressed in TEU
    teu: dict[ModeOfTransport, float]

    #: The container volume expressed in number of boxes
    containers: dict[ModeOfTransport, float] | None


class OutboundUsedAndMaximumCapacity(typing.NamedTuple):
    """
    This tuple keeps track of how much each vehicle type transports on the outbound journey and what the maximum
    capacity is.
    """

    #: The container volume that is actually transported, summarized by vehicle type.
    used: ContainerVolumeByVehicleType

    #: The container volume that could be transported if all capacities had been used, summarized by vehicle type.
    maximum: ContainerVolumeByVehicleType


class ContainerVolumeFromOriginToDestination(typing.NamedTuple):
    """
    Several KPIs at container terminals can be both expressed in boxes per hour and TEU per hour (or a different time
    range).
    """

    #: The container volume expressed in number of boxes
    containers: dict[ModeOfTransport, dict[ModeOfTransport, float]]

    #: The container volume expressed in TEU
    teu: dict[ModeOfTransport, dict[ModeOfTransport, float]]


class VehicleIdentifier(typing.NamedTuple):
    """
    A vehicle identifier is a composition of the vehicle type, its service name, and the actual vehicle name
    """

    #: The vehicle identifier as it is used in the CSV export.
    id: int | None

    #: The vehicle type, e.g., 'deep_sea_vessel' or 'truck'.
    mode_of_transport: ModeOfTransport

    #: The service name, such as the name of the container service the vessel operates in. Not set for trucks.
    service_name: str | None

    #: The name of the vehicle if given. Not set for trucks.
    vehicle_name: str | None

    #: The time of arrival of the vehicle at the terminal.
    vehicle_arrival_time: datetime.datetime


class UsedYardCapacityOverTime(typing.NamedTuple):
    """
    Represents yard capacity in TEU and number of boxes.
    """

    #: The yard capacity expressed in TEU
    teu: dict[datetime.datetime, float]

    #: The yard capacity expressed in number of boxes
    containers: dict[datetime.datetime, int]


class ContainersTransportedByTruck(typing.NamedTuple):
    """
    Represents the containers moved by trucks.
    """

    #: The number of containers moved on the inbound journey
    inbound: float

    #: The number of containers moved on the outbound journey
    outbound: float


class AreaThroughput(typing.NamedTuple):
    """
    Throughput of a single terminal area, expressed in both containers and TEU.
    """

    #: The throughput expressed in number of containers (boxes)
    containers: float

    #: The throughput expressed in TEU
    teu: float


class DirectionalThroughput(typing.NamedTuple):
    """Throughput split into inbound and outbound movements."""

    inbound: AreaThroughput
    outbound: AreaThroughput


class YardThroughputByFlowDirection(typing.NamedTuple):
    """Yard throughput split by container flow direction."""

    import_flow: AreaThroughput
    export_flow: AreaThroughput
    transshipment_flow: AreaThroughput
    undefined: AreaThroughput


class TerminalThroughputAnalysisResult(typing.NamedTuple):
    """Throughput of the four terminal areas, split into chart-ready categories."""

    quayside: DirectionalThroughput
    yard: YardThroughputByFlowDirection
    truck_gate: DirectionalThroughput
    rail_gate: DirectionalThroughput


class TerminalThroughputComparison(typing.NamedTuple):
    """
    Compares the throughput of the four main terminal areas: quayside, yard, truck gate, and rail gate.
    All values are scaled to the selected period (e.g., daily, monthly).
    """

    quayside: AreaThroughput
    yard: AreaThroughput
    truck_gate: AreaThroughput
    rail_gate: AreaThroughput


class FlowDirection(enum.Enum):
    """
    Represents the flow direction based on the terminology of
    *Handbook of Terminal Planning*, edited by Jürgen W. Böse (https://link.springer.com/book/10.1007/978-3-030-39990-0)
    """

    import_flow = "import"

    export_flow = "export"

    transshipment_flow = "transshipment"

    undefined = "undefined"

    def __str__(self) -> str:
        # noinspection PyTypeChecker
        return f"{self.value}"
