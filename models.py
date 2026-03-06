from dataclasses import dataclass


@dataclass
class Driver:
    driver_id: int
    name: str
    node: str
    rating: float = 4.8
    available: bool = True


@dataclass
class Rider:
    rider_id: int
    name: str
    node: str


class State:
    def __init__(self) -> None:
        self.drivers = {}
        self.riders = {}
        self.locations = {}
        self.graph = {}
        self.trip_history = []
        self.driver_counter = 0
        self.rider_counter = 0
        self.last_quote = None
        self.last_trip = None
        self.last_notice = ""
        self.last_status = "ok"
        self.active_ride = None


state = State()
