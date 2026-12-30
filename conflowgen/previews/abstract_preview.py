from __future__ import annotations

import abc
import datetime

from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport


class AbstractPreview(abc.ABC):
    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        *args,
        **kwargs,
    ):
        """
        Args:
            start_date: The earliest day to consider for scheduled vehicles
            end_date: The latest day to consider for scheduled vehicles
        """
        self.start_date: datetime.date | None = None
        self.end_date: datetime.date | None = None
        assert start_date < end_date
        self.start_date = start_date
        self.end_date = end_date

    def update(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        *args,
        **kwargs,
    ) -> None:
        """
        A preview needs to be updated if the user has input new data since the initialization of this class.

        Args:
            start_date: The earliest day to consider for scheduled vehicles
            end_date: The latest day to consider for scheduled vehicles
        """
        assert start_date < end_date

        self.start_date = start_date
        self.end_date = end_date

    @abc.abstractmethod
    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ],
    ) -> None:
        """
        This allows to see the effect of different mode of transport distributions on this preview.

        Args:
            mode_of_transport_distribution: A mode of transport distribution to try out
        """
        return


class AbstractPreviewWithTransportationBuffer(AbstractPreview):
    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
        *args,
        **kwargs,
    ):
        super().__init__(start_date=start_date, end_date=end_date)
        self.transportation_buffer: float | None = None
        self.update(
            start_date=start_date,
            end_date=end_date,
            transportation_buffer=transportation_buffer,
        )

    def update(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
        *args,
        **kwargs,
    ) -> None:
        super().update(start_date=start_date, end_date=end_date)
        assert -1 < transportation_buffer
        self.transportation_buffer = transportation_buffer
