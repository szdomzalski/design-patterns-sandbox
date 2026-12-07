# Game of Life Architecture

`main.py` is the composition root. It selects concrete adapters and factories,
wires observers, and starts the controller. Other modules do not import it.

```mermaid
flowchart LR
    ConfigFile --> ConfigLoaderFactory
    ConfigLoaderFactory --> ApplicationConfig
    ApplicationConfig --> UIBuilderFactory
    UIBuilderFactory --> UIDirector
    ApplicationConfig --> UIDirector
    ApplicationConfig --> SimulationFactory
    RulesetFactory --> Simulation
    UIDirector --> UI
    SimulationFactory --> Simulation
    UI -- events --> GameController
    UI -- speed --> Ticker
    GameController --> Ticker
    GameController --> Simulation
    GameController --> UI
```

## Pattern Responsibilities

- **Adapter:** JSON, TOML, YAML, and XML loaders normalize external formats;
  `PygameUI` and `TkinterUI` adapt their engines to the `UI` interface.
- **Builder:** `UIDirector` applies a typed UI recipe through `UIBuilder`.
- **Factory Method:** loader, UI builder, and ruleset factories select
  implementations by configuration-friendly names or file extensions.
- **Observer:** controls publish UI events; the composed UI forwards them to the
  controller and ticker through explicit subscriptions.
- **State:** running and stopped states decide transitions and tick behavior.
- **Strategy:** `Simulation` delegates generation calculation to its ruleset.

`GameController` coordinates the model, UI, and ticker. It is deliberately not
a Singleton: the composition root creates one controller per application while
tests can create independent applications without shared global state.

## Dependency Direction

The controller depends on `Simulation`, `UI`, and `TickSource`, not on Pygame,
file formats, or the system clock. `Simulation` depends only on the ruleset
strategy. Concrete loaders, the configured UI builder, and `SystemClock` are
selected at the composition boundary, keeping domain behavior usable in
headless tests.

## Interactive Configurator Direction

The configuration schema is planned to be split into two independent documents:

- **App config** describes presentation and process behavior: UI engine,
  window, grid, buttons, and sliders.
- **Game config** describes simulation behavior: board dimensions, initial
  density, random seed, update speed, and ruleset.

The JSON examples in `config/app_config.json` and `config/game_config.json`
are a skeleton of that target shape. They are intentionally not used by the
current runtime.

`UIConfigTemplate` holds presentation settings independently of the game.
Composing it with `SimulationSpec` resolves slider values and produces the
launch-ready `UIConfig` and `ApplicationConfig`.

### Planned implementation sequence

1. Reuse `SimulationSpec` as the game settings model and adapt game documents
   independently. Add an independently validated app configuration model and
   adapter, keeping slider initialization dependent on the selected game speed.
2. Keep `ApplicationConfig` as the composed result of an app config and a game
   config. Continue accepting existing combined `ui_config.*` files while
   migration is in progress.
3. Load app and game config through the existing loader factory. Add
   `--app-config` and `--game-config`; leave `--config` as a deprecated
   compatibility alias for legacy combined files.
4. Build the configurator as an application-layer workflow, not inside
   `PygameUI` or `TkinterUI`. It should edit typed specs, validate the complete
   pair, and return a composed `ApplicationConfig` only after validation
   succeeds.
5. Let the configurator launch the selected UI engine with the chosen window
   and board settings. It should write only to explicitly selected app/game
   config paths and never mutate bundled defaults.

### Cross-boundary validation

- Window and grid dimensions must be positive and fit together.
- Grid dimensions must be divisible by the configured board dimensions.
- Controls must fit inside the window.
- Board dimensions, probability, seed, update speed, and ruleset must remain
  independently valid.
- UI and game values that affect window layout or board generation must be
  checked again after the configurator combines both documents.

The configurator should provide sensible presets, expose validation errors
beside their fields, and distinguish a saved draft from a valid launch
configuration. Implementation should remain engine-independent so the same
workflow can serve Pygame, Tkinter, or a future UI. The starting board editor
should support an empty or randomly generated board and allow individual cells
to be toggled before launch.