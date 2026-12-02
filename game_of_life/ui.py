"""Define UI interfaces, builder contracts, and UI construction direction."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Generic, TypeVar

import numpy as np

from .config_loader import UIConfig
from .event_handling import Event, EventPublisher, EventType


class UIColor(Enum):
    """Define UI colors as RGB tuples."""

    WHITE = (255, 255, 255)
    BLACK = (0, 0, 0)
    GRAY = (128, 128, 128)
    GREEN = (0, 255, 0)
    LIGHT_GRAY = (211, 211, 211)


class UIWindow(ABC):
    """Define the interface for UI windows."""

    @abstractmethod
    def setup(self) -> None:
        """Set up the UI window.

        Args:
            None.

        Returns:
            None.
        """

    @abstractmethod
    def clear(self) -> None:
        """Clear or prepare the UI window for drawing.

        Args:
            None.

        Returns:
            None.
        """


class UIElement(EventPublisher, ABC):
    """Define the interface for drawable UI elements."""

    @abstractmethod
    def draw(self, window: UIWindow, **kwargs: Any) -> None:
        """Draw the UI element on the screen.

        Args:
            window: The window to draw on.
            **kwargs: Additional arguments required for dynamic drawing.

        Returns:
            None.
        """


class UIButton(UIElement):
    """Define the interface for UI buttons"""

    def __init__(self, event: EventType) -> None:
        """Initialize button with its assigned click event.

        Args:
            event (EventType): event to publish on button click.

        Returns:
            None.
        """
        super().__init__()
        self.event = event

    def on_click(self) -> None:
        """Publish button's configured event.

        Args:
            None.

        Returns:
            None.
        """
        self.publish(self.event)


# These type variables share the UI and builder implementations while preserving
# each backend's concrete component types.
WindowT = TypeVar("WindowT", bound=UIWindow)
GridT = TypeVar("GridT", bound=UIElement)
ButtonT = TypeVar("ButtonT", bound=UIButton)
SliderT = TypeVar("SliderT", bound=UIElement)


class UI(EventPublisher, ABC, Generic[WindowT, GridT, ButtonT, SliderT]):
    """Define input, rendering, frame pacing, and shutdown operations for a UI."""

    def __init__(
        self,
        screen: WindowT | None = None,
        grid: GridT | None = None,
        buttons: list[ButtonT] | None = None,
        sliders: list[SliderT] | None = None,
    ) -> None:
        """Store the shared UI components and initialize event publishing."""
        super().__init__()
        self._screen = screen
        self._grid = grid
        self.buttons = buttons if buttons is not None else []
        self.sliders = sliders if sliders is not None else []

    @property
    def grid(self) -> GridT:
        """Return the UI element used to render the board."""
        if self._grid is None:
            raise RuntimeError("UI grid has not been configured")
        return self._grid

    @property
    def screen(self) -> WindowT:
        """Return the window used to render the UI."""
        if self._screen is None:
            raise RuntimeError("UI screen has not been configured")
        return self._screen

    def render(self, board_state: np.ndarray) -> None:
        """Draw the current board and ensure native controls exist.

        Args:
            board_state: Current simulation board.

        Returns:
            None.
        """
        self.screen.clear()
        self.grid.draw(self.screen, board_state=board_state)
        for button in self.buttons:
            button.draw(self.screen)
        for slider in self.sliders:
            slider.draw(self.screen)

    @abstractmethod
    def process_events(self) -> None:
        """Process pending input events for the current UI frame.

        Args:
            None.

        Returns:
            None.
        """

    @abstractmethod
    def finish_frame(self) -> None:
        """Complete the current UI frame and apply its frame-rate limit.

        Args:
            None.

        Returns:
            None.
        """

    @abstractmethod
    def close(self) -> None:
        """Close the UI and release its resources.

        Args:
            None.

        Returns:
            None.
        """

    def notify(self, event: Event) -> None:
        """Forward control events to subscribers of the complete UI.

        Args:
            event: Event published by a child control.

        Returns:
            None.
        """
        self.publish(event.event_type, event.payload)


class UIBuilderError(RuntimeError):
    """Report invalid UI builder operation order or incomplete products."""


class UIBuilder(ABC, Generic[WindowT, GridT, ButtonT, SliderT]):
    """Define the interface for building UI objects in a prescribed sequence."""

    def __init__(self) -> None:
        """Initialize an empty builder.

        Args:
            None.

        Returns:
            None.
        """
        self._reset()

    def _reset(self) -> None:
        """Clear builder state so it can construct another UI.

        Args:
            None.

        Returns:
            None.
        """
        self.screen: WindowT | None = None
        self.grid: GridT | None = None
        self.buttons: list[ButtonT] = []
        self.sliders: list[SliderT] = []

    @abstractmethod
    def build_window(self, width: int, height: int) -> None:
        """Build the main UI window.

        Args:
            width: The window width in pixels.
            height: The window height in pixels.

        Returns:
            None.
        """

    @abstractmethod
    def build_grid(self, n_cells_x: int, n_cells_y: int, cell_width: int, cell_height: int) -> None:
        """Build the UI grid.

        Args:
            n_cells_x: Number of cells along the x-axis.
            n_cells_y: Number of cells along the y-axis.
            cell_width: Width of each cell in pixels.
            cell_height: Height of each cell in pixels.

        Returns:
            None.
        """

    @abstractmethod
    def build_button(self, label: str, width: int, height: int, x: int, y: int, event: EventType) -> None:
        """Build a button that publishes an event.

        Args:
            label: The button label.
            width: The button width in pixels.
            height: The button height in pixels.
            x: The button's horizontal position in pixels.
            y: The button's vertical position in pixels.
            event: The event published when the button is activated.

        Returns:
            None.
        """

    @abstractmethod
    def build_slider(self, x: int, y: int, width: int, height: int, min_value: float,
                    max_value: float, initial_value: float, event: EventType) -> None:
        """Build a slider that publishes its selected value.

        Args:
            x: The slider's horizontal position in pixels.
            y: The slider's vertical position in pixels.
            width: The slider width in pixels.
            height: The slider height in pixels.
            min_value: The minimum selectable value.
            max_value: The maximum selectable value.
            initial_value: The slider's initial value.
            event: The event published when the value changes.

        Returns:
            None.
        """

    @abstractmethod
    def get_ui(self) -> UI:
        """Return the completed UI and prepare the builder for another product.

        Args:
            None.

        Returns:
            The UI built by this builder.
        """


class UIDirector:
    """Direct a builder through the steps required to construct a UI."""

    def __init__(self, builder: UIBuilder) -> None:
        """Initialize the director with a UI builder.

        Args:
            builder: The builder used to construct the UI.

        Returns:
            None.
        """
        self._builder = builder

    def construct_ui(self, config: UIConfig, n_cells_x: int, n_cells_y: int) -> UI:
        """Build the configured UI for a board of the requested dimensions.

        Args:
            config: The configuration describing the window and controls.
            n_cells_x: Number of cells along the x-axis.
            n_cells_y: Number of cells along the y-axis.

        Returns:
            The constructed UI.
        """
        cell_width, cell_height = config.grid.cell_size(n_cells_x, n_cells_y)
        self._builder.build_window(config.window.width, config.window.height)
        self._builder.build_grid(n_cells_x, n_cells_y, cell_width, cell_height)
        for button in config.buttons:
            self._builder.build_button(
                button.label,
                button.width,
                button.height,
                button.x,
                button.y,
                button.event,
            )
        for slider in config.sliders:
            self._builder.build_slider(
                slider.x,
                slider.y,
                slider.width,
                slider.height,
                slider.min_value,
                slider.max_value,
                slider.initial_value,
                slider.event,
            )
        return self._builder.get_ui()
