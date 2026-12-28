
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.vehicle import (
    AbstractLargeScheduledVehicle,
    LargeScheduledVehicle,
)


class LargeScheduledVehicleRepository:
    @staticmethod
    def load_all_vehicles() -> dict[
        ModeOfTransport, list[type[AbstractLargeScheduledVehicle]]
    ]:
        result = {}
        for vehicle_type in ModeOfTransport.get_scheduled_vehicles():
            large_schedule_vehicle_as_subtype = (
                AbstractLargeScheduledVehicle.map_mode_of_transport_to_class(
                    vehicle_type
                )
            )
            result[vehicle_type] = list(
                large_schedule_vehicle_as_subtype.select()
                .join(LargeScheduledVehicle)
                .order_by(large_schedule_vehicle_as_subtype.id)
            )
        return result
