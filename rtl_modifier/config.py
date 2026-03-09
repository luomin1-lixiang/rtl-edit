"""
YAML configuration loading and validation.
Collects all errors and reports them together before processing.
"""

import os
import yaml
from typing import Any, Dict, List, Optional
from rtl_modifier.exceptions import (
    YAMLParseError, ConfigError, DuplicatePortNameError,
    MissingSourceRoleError, MissingDestinationRoleError
)
from rtl_modifier.models import (
    GlobalConfig, ToolConfig, PathNode, FeedthroughEntry
)


class ConfigValidator:
    """Validates YAML config and reports all errors together."""

    def __init__(self):
        self.errors = []
        self.warnings = []

    def _add_error(self, message, **kwargs):
        """Collect an error."""
        exc = ConfigError(message, **kwargs)
        self.errors.append(str(exc))

    def _add_warning(self, message, **kwargs):
        """Collect a warning."""
        exc = ConfigError(message, **kwargs)
        self.warnings.append(str(exc))

    def load_config(self, config_file: str) -> ToolConfig:
        """
        Load and validate YAML config file.
        Raises ConfigError with all collected errors if validation fails.
        """
        # Read and parse YAML
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise YAMLParseError(
                f"YAML parse error: {e}. Fix: check indentation, colons, quotes."
            )
        except IOError as e:
            raise ConfigError(f"Cannot read config file: {e}")

        if data is None:
            data = {}

        # Validate top-level keys
        valid_top_keys = {'global', 'group_instances', 'add_feedthrough'}
        for key in data.keys():
            if key not in valid_top_keys:
                self._add_error(
                    f"Unknown key '{key}' at top level.",
                    suggestion=f"Valid keys: {', '.join(sorted(valid_top_keys))}"
                )

        # Parse global config
        global_section = data.get('global', {})
        if not isinstance(global_section, dict):
            self._add_error("'global' section must be a dictionary")
            global_config = GlobalConfig()
        else:
            global_config = self._parse_global_config(global_section)

        # Parse group_instances
        group_instances_section = data.get('group_instances', [])
        if not isinstance(group_instances_section, list):
            self._add_error("'group_instances' must be a list")
            group_instances_list = []
        else:
            group_instances_list = self._parse_group_instances(group_instances_section)

        # Parse add_feedthrough
        feedthrough_section = data.get('add_feedthrough', [])
        if not isinstance(feedthrough_section, list):
            self._add_error("'add_feedthrough' must be a list")
            feedthrough_list = []
        else:
            feedthrough_list = self._parse_feedthrough(feedthrough_section)

        # Check for duplicate port names in add_feedthrough
        port_names = set()
        for entry in feedthrough_list:
            if isinstance(entry, FeedthroughEntry):
                if entry.port_name in port_names:
                    self._add_error(
                        f"Duplicate port_name '{entry.port_name}' in add_feedthrough",
                        suggestion="Each entry must have a unique port_name"
                    )
                port_names.add(entry.port_name)

        # Report all errors together
        if self.errors:
            error_msg = "Configuration validation failed:\n" + "\n".join(self.errors)
            raise ConfigError(error_msg)

        # Convert back to raw dict format for return (caller may use both dict and dataclass)
        config = ToolConfig(
            global_config=global_config,
            group_instances=group_instances_section if isinstance(group_instances_section, list) else [],
            add_feedthrough=feedthrough_section if isinstance(feedthrough_section, list) else []
        )

        return config

    def _parse_global_config(self, section: Dict[str, Any]) -> GlobalConfig:
        """Parse global config section."""
        try:
            input_dir = section.get('input_dir', './rtl/src')
            output_dir = section.get('output_dir', './rtl/out')
            backup = section.get('backup', True)

            if not isinstance(input_dir, str):
                self._add_error("'global.input_dir' must be a string")
                input_dir = './rtl/src'

            if output_dir is not None and not isinstance(output_dir, str):
                self._add_error("'global.output_dir' must be a string or null")
                output_dir = './rtl/out'

            if not isinstance(backup, bool):
                self._add_error("'global.backup' must be a boolean")
                backup = True

            return GlobalConfig(
                input_dir=input_dir,
                output_dir=output_dir,
                backup=backup
            )
        except Exception as e:
            self._add_error(f"Error parsing global config: {e}")
            return GlobalConfig()

    def _parse_group_instances(self, section: List[Any]) -> List[Dict[str, Any]]:
        """Parse group_instances list."""
        result = []
        for idx, entry in enumerate(section):
            if not isinstance(entry, dict):
                self._add_error(f"group_instances[{idx}] must be a dictionary")
                continue

            # Check required fields
            required_fields = ['wrapper_name', 'wrapper_module', 'wrapper_file', 'parent_file', 'instances']
            for field in required_fields:
                if field not in entry:
                    self._add_error(
                        f"group_instances[{idx}]: missing required field '{field}'",
                        suggestion=f"Add '{field}' under this entry"
                    )

            # Check instances is a list
            if 'instances' in entry and not isinstance(entry['instances'], list):
                self._add_error(
                    f"group_instances[{idx}].instances must be a list",
                    suggestion="Use a YAML list (- item1, - item2)"
                )

            result.append(entry)

        return result

    def _parse_feedthrough(self, section: List[Any]) -> List[FeedthroughEntry]:
        """Parse add_feedthrough list."""
        result = []
        for idx, entry in enumerate(section):
            if not isinstance(entry, dict):
                self._add_error(f"add_feedthrough[{idx}] must be a dictionary")
                continue

            # Check required fields
            if 'port_name' not in entry:
                self._add_error(
                    f"add_feedthrough[{idx}]: missing required field 'port_name'",
                    suggestion="Add 'port_name' under this entry"
                )
                continue

            if 'width' not in entry:
                self._add_error(
                    f"add_feedthrough[{idx}]: missing required field 'width'",
                    suggestion="Add 'width' (integer) under this entry"
                )
                width = 1
            else:
                width = entry['width']
                if not isinstance(width, int):
                    self._add_error(
                        f"add_feedthrough[{idx}].width: expected integer, got '{width}'",
                        suggestion=f"Change to an integer (e.g., width: {int(width) if isinstance(width, str) and width.isdigit() else 8})"
                    )
                    width = 1

            if 'path' not in entry:
                self._add_error(
                    f"add_feedthrough[{idx}]: missing required field 'path'",
                    suggestion="Add 'path' (list of nodes) under this entry"
                )
                continue

            if not isinstance(entry['path'], list):
                self._add_error(
                    f"add_feedthrough[{idx}].path must be a list",
                    suggestion="Use a YAML list format"
                )
                continue

            # Parse path nodes
            path_nodes = self._parse_path(idx, entry['path'], entry.get('port_name', 'unknown'))

            # Validate path: must have source and destination
            has_source = any(node.role == 'source' for node in path_nodes)
            has_destination = any(node.role == 'destination' for node in path_nodes)

            if not has_source:
                self._add_error(
                    f"add_feedthrough[{idx}].path: no entry with role: source found",
                    suggestion="The first functional node must have role: source"
                )

            if not has_destination:
                self._add_error(
                    f"add_feedthrough[{idx}].path: no entry with role: destination found",
                    suggestion="The last functional node must have role: destination"
                )

            # Check stages > 0 requires clock
            for node_idx, node in enumerate(path_nodes):
                if node.stages and node.stages > 0 and node.clock is None:
                    self._add_error(
                        f"add_feedthrough[{idx}].path[{node_idx}] ({node.file}): stages={node.stages} requires a 'clock:' declaration",
                        suggestion="Add clock section with name and source fields"
                    )

            result.append(FeedthroughEntry(
                port_name=entry.get('port_name', ''),
                width=width,
                path=path_nodes
            ))

        return result

    def _parse_path(self, entry_idx: int, path_list: List[Any], port_name: str) -> List[PathNode]:
        """Parse path nodes for add_feedthrough."""
        result = []
        for node_idx, node in enumerate(path_list):
            if not isinstance(node, dict):
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}] must be a dictionary"
                )
                continue

            # Check required fields
            if 'instance' not in node:
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}]: missing required field 'instance'"
                )
                continue

            if 'file' not in node:
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}]: missing required field 'file'"
                )
                continue

            instance = node.get('instance', '')
            file = node.get('file', '')
            role = node.get('role', None)
            port = node.get('port', None)
            stages = node.get('stages', 0)

            # Validate stages is int
            if not isinstance(stages, int):
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}].stages: expected integer, got '{stages}'",
                    suggestion="Change to an integer (e.g., stages: 2)"
                )
                stages = 0

            # Validate role if provided
            if role is not None and role not in ['source', 'destination']:
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}].role: '{role}' is not valid",
                    suggestion="Use 'source', 'destination', or omit for passthrough"
                )

            # Parse clock/reset
            clock_config = node.get('clock', None)
            reset_config = node.get('reset', None)

            if clock_config is not None:
                if not isinstance(clock_config, dict):
                    self._add_error(
                        f"add_feedthrough[{entry_idx}].path[{node_idx}].clock must be a dictionary"
                    )
                    clock_config = None
                else:
                    clock_config = self._validate_clock_reset(
                        entry_idx, node_idx, 'clock', clock_config
                    )

            if reset_config is not None:
                if not isinstance(reset_config, dict):
                    self._add_error(
                        f"add_feedthrough[{entry_idx}].path[{node_idx}].reset must be a dictionary"
                    )
                    reset_config = None
                else:
                    reset_config = self._validate_clock_reset(
                        entry_idx, node_idx, 'reset', reset_config
                    )

            result.append(PathNode(
                instance=instance,
                file=file,
                role=role,
                port=port,
                stages=stages,
                clock=clock_config,
                reset=reset_config
            ))

        return result

    def _validate_clock_reset(self, entry_idx: int, node_idx: int, field_type: str,
                              config: Dict[str, Any]) -> Dict[str, Any]:
        """Validate clock or reset configuration."""
        result = {}

        # Check required fields
        if 'name' not in config:
            self._add_error(
                f"add_feedthrough[{entry_idx}].path[{node_idx}].{field_type}: missing 'name' field"
            )
            return None

        if 'source' not in config:
            self._add_error(
                f"add_feedthrough[{entry_idx}].path[{node_idx}].{field_type}: missing 'source' field"
            )
            return None

        result['name'] = config['name']
        source = config['source']

        if source not in ['port', 'signal']:
            self._add_error(
                f"add_feedthrough[{entry_idx}].path[{node_idx}].{field_type}.source: '{source}' is not valid",
                suggestion="Use 'port' or 'signal'"
            )
            return None

        result['source'] = source

        # For reset, also handle active_low and reset_value
        if field_type == 'reset':
            result['active_low'] = config.get('active_low', True)
            result['reset_value'] = config.get('reset_value', 0)

            if not isinstance(result['active_low'], bool):
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}].reset.active_low must be boolean"
                )

            if not isinstance(result['reset_value'], int):
                self._add_error(
                    f"add_feedthrough[{entry_idx}].path[{node_idx}].reset.reset_value must be integer"
                )

        return result


def load_config(config_file: str) -> ToolConfig:
    """Load and validate YAML config file."""
    validator = ConfigValidator()
    return validator.load_config(config_file)
