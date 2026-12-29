from __future__ import annotations

import logging
import random
import time

from conflowgen.application.models.random_seed_store import RandomSeedStore


class RandomSeedStoreRepository:
    random_seed_offset = 0

    def __init__(self):
        self.logger = logging.getLogger("conflowgen")

    def get_random_seed(
        self, seed_name: str, log_loading_process: bool = False
    ) -> float:
        random_seed: float
        random_seed_store = RandomSeedStore.get_or_none(
            RandomSeedStore.name == seed_name
        )
        if random_seed_store is not None:
            if random_seed_store.is_random:
                # there is a previous seed but we are told to overwrite it
                previous_seed = random_seed_store.random_seed
                random_seed = self._get_random_seed()
                random_seed_store.random_seed = random_seed
                random_seed_store.save()
                if log_loading_process:
                    self.logger.debug(
                        "Replace seed %s with %s for '%s' for the new round.",
                        previous_seed,
                        random_seed,
                        seed_name,
                    )
            else:
                # there is a previous seed and we should re-use it
                random_seed = random_seed_store.random_seed
                if log_loading_process:
                    self.logger.debug("Re-use seed %s for '%s'", random_seed, seed_name)
        else:
            # there is no previous seed available, enter the current seed and return its value
            random_seed = self._get_random_seed()
            RandomSeedStore.create(
                name=seed_name, random_seed=random_seed, is_random=True
            )
            if log_loading_process:
                self.logger.debug("Randomly set seed %s for '%s'", random_seed, seed_name)
        return random_seed

    @classmethod
    def _get_random_seed(cls) -> int:
        cls.random_seed_offset += 1
        return int(time.time_ns() + cls.random_seed_offset)

    def fix_random_seed(
        self,
        seed_name: str,
        random_seed: int | None,
        log_loading_process: bool = False,
    ) -> None:
        if random_seed is None:
            random_seed = self._get_random_seed()
        random_seed_store = RandomSeedStore.get_or_none(
            RandomSeedStore.name == seed_name
        )
        if random_seed_store is None:
            random_seed_store = RandomSeedStore.create(
                name=seed_name, is_random=False, random_seed=random_seed
            )
        else:
            random_seed_store.random_seed = random_seed
            random_seed_store.is_random = False
        if log_loading_process:
            self.logger.debug("Set seed %s for '%s'", random_seed, seed_name)
        random_seed_store.save()


_random_seed_store_repository = RandomSeedStoreRepository()


def get_initialised_random_object(
    seed_name: str, log_loading_process: bool = True, seed: int | None = None
) -> random.Random:
    """If a seed is passed, it takes precedence over the seed store, which then remains untouched."""
    if seed is not None:
        # Mix in the name so that the different consumers do not draw identical sequences
        return random.Random(x=f"{seed}:{seed_name}")
    random_seed = RandomSeedStoreRepository().get_random_seed(
        seed_name, log_loading_process=log_loading_process
    )
    seeded_random = random.Random(x=random_seed)
    return seeded_random
