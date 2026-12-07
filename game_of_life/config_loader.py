"""Load, normalize, and validate configuration for the Game of Life application."""

from __future__ import annotations

import json
import math
import os
import tomllib
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import yaml

from .event_handling import EventType

ALLOWED_BUTTON_EVENTS = frozenset({
    EventType.UI_QUIT,
    EventType.UI_STOP,
    EventType.UI_START,
})


class ConfigError(Exception):
    """Report invalid or unreadable application configuration."""


class UIEngine(StrEnum):
    """Identify a supported UI engine."""

    PYGAME = "pygame"
    TKINTER = "tkinter"


def _require_positive_int(value: int, field_name: str) -> None:
    """Require a named value to be a positive integer.

    Args:
        value: The value to validate; booleans are not accepted as integers.
        field_name: The configuration field name used in any error message.

    Returns:
        None.
    """
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ConfigError(f"{field_name} must be a positive integer")


def _require_non_negative_int(value: int, field_name: str) -> None:
    """Require a named value to be a non-negative integer.

    Args:
        value: The value to validate; booleans are not accepted as integers.
        field_name: The configuration field name used in any error message.

    Returns:
        None.
    """
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ConfigError(f"{field_name} must be a non-negative integer")


def _require_number(value: float, field_name: str) -> None:
    """Require a named value to be a finite number.

    Args:
        value: The value to validate; booleans are not accepted as numbers.
        field_name: The configuration field name used in any error message.

    Returns:
        None.
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ConfigError(f"{field_name} must be a number")
    if not math.isfinite(value):
        raise ConfigError(f"{field_name} must be finite")


@dataclass(frozen=True)
class SimulationSpec:
    """Describe initial board generation, update speed, and ruleset selection."""

    cells_x: int
    cells_y: int
    alive_probability: float
    random_seed: int
    updates_per_second: int
    ruleset: str

    def __post_init__(self) -> None:
        """Validate simulation startup settings after field assignment.

        Args:
            None.

        Returns:
            None.
        """
        _require_positive_int(self.cells_x, "simulation.cells_x")
        _require_positive_int(self.cells_y, "simulation.cells_y")
        _require_number(self.alive_probability, "simulation.alive_probability")
        if not 0.0 <= self.alive_probability <= 1.0:
            raise ConfigError("simulation.alive_probability must be between 0 and 1")
        _require_non_negative_int(self.random_seed, "simulation.random_seed")
        _require_positive_int(self.updates_per_second, "simulation.updates_per_second")
        if not isinstance(self.ruleset, str) or not self.ruleset.strip():
            raise ConfigError("simulation.ruleset must be a non-empty string")


@dataclass(frozen=True)
class WindowSpec:
    """Describe the dimensions of the application window."""

    width: int
    height: int

    def __post_init__(self) -> None:
        """Validate window dimensions after field assignment.

        Args:
            None.

        Returns:
            None.
        """
        # A dataclass-generated __init__ calls __post_init__ automatically
        # after assigning fields. Raising here prevents an invalid frozen spec
        # from ever being returned to the caller.
        _require_positive_int(self.width, "window.width")
        _require_positive_int(self.height, "window.height")


@dataclass(frozen=True)
class GridSpec:
    """Describe the pixel dimensions of the simulation grid."""

    width: int
    height: int

    def __post_init__(self) -> None:
        """Validate grid dimensions after field assignment.

        Args:
            None.

        Returns:
            None.
        """
        _require_positive_int(self.width, "grid.width")
        _require_positive_int(self.height, "grid.height")

    def cell_size(self, n_cells_x: int, n_cells_y: int) -> tuple[int, int]:
        """Return exact cell dimensions for a requested board shape.

        Args:
            n_cells_x: Number of cells along the board's x-axis.
            n_cells_y: Number of cells along the board's y-axis.

        Returns:
            Cell width and height in pixels.
        """
        _require_positive_int(n_cells_x, "n_cells_x")
        _require_positive_int(n_cells_y, "n_cells_y")
        if self.width % n_cells_x != 0 or self.height % n_cells_y != 0:
            raise ConfigError("grid dimensions must be divisible by board dimensions")
        return self.width // n_cells_x, self.height // n_cells_y


@dataclass(frozen=True)
class ButtonSpec:
    """Describe a button and the application event it publishes."""

    label: str
    width: int
    height: int
    x: int
    y: int
    event: EventType

    def __post_init__(self) -> None:
        """Validate button content, geometry, and event after field assignment.

        Args:
            None.

        Returns:
            None.
        """
        if not isinstance(self.label, str) or not self.label.strip():
            raise ConfigError("button.label must be a non-empty string")
        _require_positive_int(self.width, "button.width")
        _require_positive_int(self.height, "button.height")
        _require_non_negative_int(self.x, "button.x")
        _require_non_negative_int(self.y, "button.y")
        if self.event not in ALLOWED_BUTTON_EVENTS:
            raise ConfigError("button.event must be a UI action event")


@dataclass(frozen=True)
class SliderTemplate:
    """Describe a slider before its initial simulation speed is known."""

    x: int
    y: int
    width: int
    height: int
    min_value: float
    max_value: float
    event: EventType

    def __post_init__(self) -> None:
        """Validate slider geometry, range, and event."""
        _require_non_negative_int(self.x, "slider.x")
        _require_non_negative_int(self.y, "slider.y")
        _require_positive_int(self.width, "slider.width")
        _require_positive_int(self.height, "slider.height")
        _require_number(self.min_value, "slider.min_value")
        _require_number(self.max_value, "slider.max_value")
        if self.event is not EventType.SPEED_CHANGE:
            raise ConfigError("slider.event must be SPEED_CHANGE")
        if self.min_value <= 0:
            raise ConfigError("slider.min_value must be greater than zero")
        if self.min_value >= self.max_value:
            raise ConfigError("slider.min_value must be less than slider.max_value")


@dataclass(frozen=True)
class SliderSpec:
    """Describe a bounded slider and the event carrying its current value."""

    x: int
    y: int
    width: int
    height: int
    min_value: float
    max_value: float
    initial_value: float
    event: EventType

    def __post_init__(self) -> None:
        """Validate the slider and its initial value."""
        SliderTemplate(
            self.x, self.y, self.width, self.height,
            self.min_value, self.max_value, self.event,
        )
        _require_number(self.initial_value, "slider.initial_value")
        if not self.min_value <= self.initial_value <= self.max_value:
            raise ConfigError("slider.initial_value must be within the configured range")


def _validate_layout(
        window: WindowSpec,
        grid: GridSpec,
        controls: tuple[ButtonSpec | SliderSpec | SliderTemplate, ...],
        engine: UIEngine) -> None:
    """Validate the selected engine and the layout within the window."""
    if not isinstance(engine, UIEngine):
        raise ConfigError("engine must be a supported UI engine")
    if grid.width > window.width or grid.height > window.height:
        raise ConfigError("grid dimensions must fit inside the window")
    for control in controls:
        if control.x + control.width > window.width or control.y + control.height > window.height:
            raise ConfigError("UI controls must fit inside the window")


@dataclass(frozen=True)
class UIConfigTemplate:
    """Collect UI settings before simulation-dependent values are resolved."""

    window: WindowSpec
    grid: GridSpec
    buttons: tuple[ButtonSpec, ...] = ()
    sliders: tuple[SliderTemplate, ...] = ()
    engine: UIEngine = UIEngine.PYGAME

    def __post_init__(self) -> None:
        """Validate presentation settings without requiring simulation settings."""
        _validate_layout(self.window, self.grid, (*self.buttons, *self.sliders), self.engine)

    def compose_application(self, simulation: SimulationSpec) -> ApplicationConfig:
        """Combine presentation settings with the selected simulation.

        Args:
            simulation: Validated simulation settings.

        Returns:
            Application configuration with cross-boundary validation applied.
        """
        return ApplicationConfig(
            simulation=simulation,
            ui=UIConfig(
                window=self.window,
                grid=self.grid,
                buttons=self.buttons,
                sliders=tuple(
                    SliderSpec(
                        slider.x, slider.y, slider.width, slider.height,
                        slider.min_value, slider.max_value,
                        simulation.updates_per_second, slider.event,
                    )
                    for slider in self.sliders
                ),
                engine=self.engine,
            ),
        )


@dataclass(frozen=True)
class UIConfig:
    """Collect validated immutable specifications for constructing a UI."""

    window: WindowSpec
    grid: GridSpec
    buttons: tuple[ButtonSpec, ...] = ()
    sliders: tuple[SliderSpec, ...] = ()
    engine: UIEngine = UIEngine.PYGAME

    def __post_init__(self) -> None:
        """Validate relationships between the window, grid, and controls.

        Args:
            None.

        Returns:
            None.
        """
        _validate_layout(self.window, self.grid, (*self.buttons, *self.sliders), self.engine)


@dataclass(frozen=True)
class ApplicationConfig:
    """Collect simulation and UI specifications for application composition."""

    simulation: SimulationSpec
    ui: UIConfig

    def __post_init__(self) -> None:
        """Validate relationships between simulation and UI settings.

        Args:
            None.

        Returns:
            None.
        """
        self.ui.grid.cell_size(self.simulation.cells_x, self.simulation.cells_y)


class GameConfigAdapter:
    """Adapt a game configuration mapping to validated simulation settings."""

    @staticmethod
    def from_mapping(data: Mapping[str, Any]) -> SimulationSpec:
        """Convert a game configuration mapping to validated simulation settings.

        Args:
            data: Format-independent game configuration.

        Returns:
            Validated simulation settings.
        """
        if not isinstance(data, Mapping):
            raise ConfigError("configuration root must be a mapping")
        try:
            return SimulationSpec(
                cells_x=data['cells_x'],
                cells_y=data['cells_y'],
                alive_probability=data['alive_probability'],
                random_seed=data['random_seed'],
                updates_per_second=data['updates_per_second'],
                ruleset=data['ruleset'],
            )
        except (KeyError, TypeError) as e:
            raise ConfigError(f"Missing or incorrect game configuration field: {e}") from e


class AppConfigAdapter:
    """Adapt a format-independent mapping to validated presentation settings."""

    @staticmethod
    def from_mapping(data: Mapping[str, Any]) -> UIConfigTemplate:
        """Convert a presentation mapping to a validated UI template.

        Args:
            data: Format-independent presentation configuration.

        Returns:
            Validated UI template.
        """
        if not isinstance(data, Mapping):
            raise ConfigError("configuration root must be a mapping")
        try:
            engine_name = data.get('engine', UIEngine.PYGAME)
            try:
                engine = UIEngine(engine_name)
            except (ValueError, TypeError) as error:
                raise ConfigError(f"Unknown UI engine: {engine_name!r}") from error
            window = data['window']
            grid = data['grid']
            buttons = tuple(
                ButtonSpec(
                    label=button['label'],
                    width=button['width'],
                    height=button['height'],
                    x=button['x'],
                    y=button['y'],
                    event=AppConfigAdapter._event_type(button['event']),
                )
                for button in data.get('buttons', [])
            )
            sliders = tuple(
                SliderTemplate(
                    x=slider['x'],
                    y=slider['y'],
                    width=slider['width'],
                    height=slider['height'],
                    min_value=slider['min_value'],
                    max_value=slider['max_value'],
                    event=AppConfigAdapter._event_type(slider['event']),
                )
                for slider in data.get('sliders', [])
            )
            return UIConfigTemplate(
                window=WindowSpec(width=window['width'], height=window['height']),
                grid=GridSpec(width=grid['width'], height=grid['height']),
                buttons=buttons,
                sliders=sliders,
                engine=engine,
            )
        except (KeyError, TypeError) as error:
            raise ConfigError(f"Missing or incorrect app configuration field: {error}") from error

    @staticmethod
    def _event_type(event_name: str) -> EventType:
        """Convert a serialized event name to its enum member.

        Args:
            event_name: Name of an :class:`EventType` member.

        Returns:
            The corresponding event type.
        """
        try:
            return EventType[event_name]
        except (KeyError, TypeError) as error:
            raise ConfigError(f"Unknown event type: {event_name!r}") from error


class ApplicationConfigAdapter:
    """Adapt a legacy combined mapping to validated application settings."""

    @staticmethod
    def from_mapping(data: Mapping[str, Any]) -> ApplicationConfig:
        """Convert a legacy combined mapping to application settings.

        Args:
            data: Format-independent legacy configuration.

        Returns:
            Validated application configuration.
        """
        if not isinstance(data, Mapping):
            raise ConfigError("configuration root must be a mapping")
        simulation = GameConfigAdapter.from_mapping(data['simulation'])
        return AppConfigAdapter.from_mapping(data).compose_application(simulation)


class ConfigLoader(ABC):
    """Load one configuration syntax and adapt it to application settings."""

    def __init__(self, path: str) -> None:
        """Store the source file path.

        Args:
            path: Path to the configuration file.

        Returns:
            None.
        """
        self._path = path

    def get_config(self) -> ApplicationConfig:
        """Read, parse, and adapt the configured source file.

        Args:
            None.

        Returns:
            Validated application configuration.
        """
        try:
            return ApplicationConfigAdapter.from_mapping(self._read_mapping())
        except ConfigError:
            raise
        except (OSError, ET.ParseError, yaml.YAMLError, KeyError, TypeError, ValueError) as error:
            raise ConfigError(f"Invalid configuration in '{self._path}': {error}") from error

    @abstractmethod
    def _read_mapping(self) -> Mapping[str, Any]:
        """Parse the source format into the shared mapping representation.

        Args:
            None.

        Returns:
            Parsed configuration mapping.
        """


class JSONConfigLoader(ConfigLoader):
    """Adapt a JSON configuration file to UI specifications."""

    def _read_mapping(self) -> Mapping[str, Any]:
        """Read and parse a JSON configuration file.

        Args:
            None.

        Returns:
            Parsed configuration mapping.
        """
        with open(self._path, 'r', encoding='utf-8') as config_file:
            return json.load(config_file)


class YAMLConfigLoader(ConfigLoader):
    """Adapt a YAML configuration file to UI specifications."""

    def _read_mapping(self) -> Mapping[str, Any]:
        """Read and parse a YAML configuration file.

        Args:
            None.

        Returns:
            Parsed configuration mapping.
        """
        with open(self._path, 'r', encoding='utf-8') as config_file:
            return yaml.safe_load(config_file)


class TOMLConfigLoader(ConfigLoader):
    """Adapt a TOML configuration file to UI specifications."""

    def _read_mapping(self) -> Mapping[str, Any]:
        """Read and parse a TOML configuration file.

        Args:
            None.

        Returns:
            Parsed configuration mapping.
        """
        with open(self._path, 'rb') as config_file:
            return tomllib.load(config_file)


class XMLConfigLoader(ConfigLoader):
    """Adapt an XML configuration file to the shared mapping representation."""

    _window_fields: Mapping[str, Callable[[str], Any]] = {
        'width': int,
        'height': int,
    }
    _simulation_fields: Mapping[str, Callable[[str], Any]] = {
        'cells_x': int,
        'cells_y': int,
        'alive_probability': float,
        'random_seed': int,
        'updates_per_second': int,
        'ruleset': str,
    }
    _button_fields: Mapping[str, Callable[[str], Any]] = {
        'label': str,
        'width': int,
        'height': int,
        'x': int,
        'y': int,
        'event': str,
    }
    _slider_fields: Mapping[str, Callable[[str], Any]] = {
        'x': int,
        'y': int,
        'width': int,
        'height': int,
        'min_value': float,
        'max_value': float,
        'event': str,
    }

    def _read_mapping(self) -> Mapping[str, Any]:
        """Parse XML configuration into the shared mapping representation.

        Args:
            None.

        Returns:
            Configuration mapping with converted XML attribute values.
        """
        root = ET.parse(self._path).getroot()
        if root.tag != 'application':
            raise ConfigError("XML configuration root must be <application>")

        simulation = self._required_child(root, 'simulation')
        window = self._required_child(root, 'window')
        grid = self._required_child(root, 'grid')
        return {
            'engine': root.attrib.get('engine', 'pygame'),
            'simulation': self._convert_attributes(simulation, self._simulation_fields),
            'window': self._convert_attributes(window, self._window_fields),
            'grid': self._convert_attributes(grid, self._window_fields),
            'buttons': [
                self._convert_attributes(button, self._button_fields)
                for button in root.findall('./buttons/button')
            ],
            'sliders': [
                self._convert_slider_attributes(slider)
                for slider in root.findall('./sliders/slider')
            ],
        }

    @staticmethod
    def _required_child(root: ET.Element, tag: str) -> ET.Element:
        """Return a required direct child of an XML element.

        Args:
            root: Element whose direct child is required.
            tag: Tag name of the required child.

        Returns:
            The matching child element.
        """
        element = root.find(tag)
        if element is None:
            raise ConfigError(f"XML configuration requires <{tag}>")
        return element

    @staticmethod
    def _convert_attributes(
            element: ET.Element,
            fields: Mapping[str, Callable[[str], Any]]) -> dict[str, Any]:
        """Convert selected XML string attributes to typed values.

        Args:
            element: XML element containing the attributes.
            fields: Attribute names and their conversion functions.

        Returns:
            Mapping of converted attribute names to values.
        """
        try:
            return {name: convert(element.attrib[name]) for name, convert in fields.items()}
        except (KeyError, ValueError) as error:
            raise ConfigError(f"Invalid <{element.tag}> attributes: {error}") from error

    def _convert_slider_attributes(self, element: ET.Element) -> dict[str, Any]:
        """Convert slider attributes and preserve an optional initial value.

        Args:
            element: XML slider element to convert.

        Returns:
            Mapping of converted slider attributes.
        """
        slider = self._convert_attributes(element, self._slider_fields)
        if 'initial_value' in element.attrib:
            try:
                slider['initial_value'] = float(element.attrib['initial_value'])
            except ValueError as error:
                raise ConfigError(f"Invalid <{element.tag}> initial_value: {error}") from error
        return slider


class ConfigLoaderFactoryError(ConfigError):
    """Report an unsupported or missing configuration file extension."""


class ConfigLoaderFactory:
    """Create configuration loaders based on file extensions."""

    _loaders = {  # noqa: RUF012
        '.json': JSONConfigLoader,
        '.toml': TOMLConfigLoader,
        '.yaml': YAMLConfigLoader,
        '.yml': YAMLConfigLoader,
        '.xml': XMLConfigLoader,
    }

    @staticmethod
    def create(path: str) -> ConfigLoader:
        """Create a loader for the configuration file format.

        Args:
            path: Path to a supported configuration file.

        Returns:
            A loader configured to read the given file.
        """
        _, ext = os.path.splitext(path)
        ext = ext.lower()
        if not ext or ext not in ConfigLoaderFactory._loaders:
            raise ConfigLoaderFactoryError(f"Unsupported or missing config file extension: '{ext}'")
        loader_cls: type[ConfigLoader] = ConfigLoaderFactory._loaders[ext]
        return loader_cls(path)
