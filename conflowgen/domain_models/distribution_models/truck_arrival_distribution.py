from peewee import DoubleField

from conflowgen.domain_models.base_model import BaseModel


class TruckArrivalDistribution(BaseModel):
    """The truck arrival distribution (both inbound and outbound journeys)"""

    hour_in_the_week = DoubleField(null=False, primary_key=True, unique=True)
    fraction = DoubleField(null=False)

    def __repr__(self):
        return (
            f"<TruckArrivalDistribution hour in the week: {self.hour_in_the_week}; "
            f"fraction: {self.fraction}>"
        )
