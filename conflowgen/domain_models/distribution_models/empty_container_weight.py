from peewee import CompositeKey, IntegerField

from conflowgen.domain_models.base_model import BaseModel
from conflowgen.domain_models.field_types.container_length import ContainerLengthField


class EmptyContainerWeight(BaseModel):
    """Fixed weight category assigned to empty containers of a given length."""

    container_length = ContainerLengthField(null=False)
    weight_category = IntegerField(null=False)

    class Meta:
        primary_key = CompositeKey("container_length")
