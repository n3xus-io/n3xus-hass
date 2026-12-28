"""Dialog des Themes, es hat keine Einstellungen."""

from homeassistant.helpers.schema_config_entry_flow import (
    SchemaFlowFormStep,
    SchemaFlowStep,
)

TITLE = "n3xus Theme"
CONFIG_STEPS: dict[str, SchemaFlowStep] = {"theme": SchemaFlowFormStep()}
OPTIONS_STEPS: dict[str, SchemaFlowStep] = {}
