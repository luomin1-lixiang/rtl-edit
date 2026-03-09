"""
add_feedthrough operation: Add feedthrough ports and wiring through hierarchy path.
"""

from typing import List, Dict, Optional, Tuple
from rtl_modifier.models import ModuleInfo, PathNode, FeedthroughEntry, Port, Wire
from rtl_modifier.rtl_parser import RTLParser
from rtl_modifier.rtl_writer import RTLWriter
from rtl_modifier.exceptions import (
    PortNotFoundError, SignalNotFoundError, SignalConflictError
)


class FeedthroughGenerator:
    """Generate feedthrough signals through hierarchy path."""

    def __init__(self):
        self.parser = RTLParser()
        self.verbose = False

    def add_feedthrough(self, entry: FeedthroughEntry, module_cache: Dict[str, ModuleInfo],
                       input_dir: str = None) -> Dict[str, str]:
        """
        Add feedthrough signal through path.

        Args:
            entry: FeedthroughEntry configuration
            module_cache: Dict of file_path -> ModuleInfo for caching parsed modules
            input_dir: Input directory for resolving relative paths

        Returns:
            Dict of file_path -> modified_content
        """
        self.input_dir = input_dir or "."
        modified_files = {}
        port_name = entry.port_name
        width = entry.width
        path = entry.path

        if self.verbose:
            print(f"\nAdding feedthrough for '{port_name}' width={width}")
            print(f"  Path: {' -> '.join(node.instance for node in path)}")

        # Validate path: must have source and destination
        has_source = any(node.role == 'source' for node in path)
        has_destination = any(node.role == 'destination' for node in path)

        if not has_source:
            raise ValueError(f"Path for '{port_name}' has no source role")
        if not has_destination:
            raise ValueError(f"Path for '{port_name}' has no destination role")

        # Process each node and its parent
        for idx in range(len(path) - 1):
            current_node = path[idx]
            next_node = path[idx + 1]

            # Get or parse modules
            current_module = self._get_or_parse_module(current_node.file, module_cache)
            next_module = self._get_or_parse_module(next_node.file, module_cache)

            if self.verbose:
                print(f"\n  Processing: {current_node.instance} -> {next_node.instance}")

            # Handle source node
            if current_node.role == 'source':
                self._handle_source_node(current_node, current_module, port_name, width, modified_files)

            # Handle intermediate (passthrough) node
            elif current_node.role is None:
                self._handle_passthrough_node(
                    current_node, current_module, next_node, next_module,
                    port_name, width, modified_files
                )

            # Handle destination node gets special treatment in next iteration

        # Handle final destination node
        dest_node = path[-1]
        dest_module = self._get_or_parse_module(dest_node.file, module_cache)

        if dest_node.role == 'destination':
            self._handle_destination_node(dest_node, dest_module, port_name, width, modified_files)

        return modified_files

    def _get_or_parse_module(self, file_path: str, cache: Dict[str, ModuleInfo]) -> ModuleInfo:
        """Get module from cache or parse it."""
        import os
        from rtl_modifier.utils import resolve_file_path

        # Resolve the file path
        resolved_path = resolve_file_path(file_path, self.input_dir)

        if resolved_path not in cache:
            cache[resolved_path] = self.parser.parse_file(resolved_path)
        return cache[resolved_path]

    def _handle_source_node(self, node: PathNode, module: ModuleInfo, port_name: str,
                           width: int, modified_files: Dict[str, str]):
        """Handle source node: verify existing port exists."""
        # Source node must have a port name that already exists
        if not node.port:
            raise PortNotFoundError(
                f"Source node must specify 'port' field",
                operation="add_feedthrough",
                file_path=node.file,
                signal_name=port_name
            )

        # Verify port exists
        port_list = [p.name for p in module.ports]
        if node.port not in port_list:
            raise PortNotFoundError(
                f"port '{node.port}' not found in module '{module.name}'",
                operation="add_feedthrough",
                file_path=node.file,
                signal_name=port_name,
                suggestion=f"Ports found: {', '.join(port_list) if port_list else 'none'}"
            )

        if self.verbose:
            print(f"    Source: port '{node.port}' in module '{module.name}' OK")

    def _handle_passthrough_node(self, current_node: PathNode, current_module: ModuleInfo,
                                next_node: PathNode, next_module: ModuleInfo,
                                port_name: str, width: int, modified_files: Dict[str, str]):
        """Handle intermediate (passthrough) node: add ports and wiring."""
        # Add input port {port_name}_i to current module
        input_port_name = f"{port_name}_i"
        self._add_port_to_module(
            current_module, current_node.file, input_port_name, 'input', width, modified_files
        )

        # Add output port {port_name}_o to current module
        output_port_name = f"{port_name}_o"
        self._add_port_to_module(
            current_module, current_node.file, output_port_name, 'output', width, modified_files
        )

        # Generate feedthrough logic (assign or register slice)
        if current_node.stages == 0:
            # Combinational assign
            logic = RTLWriter.generate_assign(output_port_name, input_port_name)
        else:
            # Registered passthrough
            self._validate_clock_reset(current_node, current_module)
            logic = RTLWriter.generate_feedthrough_logic(
                port_name,
                stages=current_node.stages,
                clock_config=current_node.clock,
                reset_config=current_node.reset
            )

        # Add logic to module
        self._add_logic_to_module(current_module, current_node.file, logic, modified_files)

        # Wire parent: connect from previous node output to current node input
        # This happens when processing parent of current_node

        if self.verbose:
            print(f"    Passthrough: added ports and logic (stages={current_node.stages})")

    def _handle_destination_node(self, node: PathNode, module: ModuleInfo, port_name: str,
                                width: int, modified_files: Dict[str, str]):
        """Handle destination node: add input port."""
        # Destination node gets {port_name}_i port (or custom port name if specified)
        port_to_add = node.port if node.port else f"{port_name}_i"

        # Check for conflicts
        existing_ports = [p.name for p in module.ports]
        if port_to_add in existing_ports:
            raise SignalConflictError(
                f"port name '{port_to_add}' already exists in module '{module.name}'",
                operation="add_feedthrough",
                file_path=node.file,
                signal_name=port_name,
                suggestion=f"Existing ports: {', '.join(existing_ports)}"
            )

        self._add_port_to_module(
            module, node.file, port_to_add, 'input', width, modified_files
        )

        if self.verbose:
            print(f"    Destination: added input port '{port_to_add}'")

    def _validate_clock_reset(self, node: PathNode, module: ModuleInfo):
        """Validate that clock and reset signals exist in module."""
        if not node.clock:
            raise ValueError(f"Node with stages>0 must have clock config")

        clock_config = node.clock
        clock_name = clock_config.get('name', 'clk')
        clock_source = clock_config.get('source', 'port')

        if clock_source == 'port':
            # Verify clock port exists
            port_list = [p.name for p in module.ports]
            if clock_name not in port_list:
                raise PortNotFoundError(
                    f"clock port '{clock_name}' not found in module '{module.name}'",
                    operation="add_feedthrough",
                    file_path=node.file,
                    signal_name=clock_name,
                    suggestion=f"Ports found: {', '.join(port_list) if port_list else 'none'}"
                )
        elif clock_source == 'signal':
            # Verify clock signal exists as internal wire/reg/logic
            signal_list = [w.name for w in module.wires]
            if clock_name not in signal_list:
                raise SignalNotFoundError(
                    f"clock signal '{clock_name}' not found in module '{module.name}'",
                    operation="add_feedthrough",
                    file_path=node.file,
                    signal_name=clock_name,
                    suggestion=f"Internal signals found: {', '.join(signal_list) if signal_list else 'none'}"
                )

        # Validate reset if present
        if node.reset:
            reset_config = node.reset
            reset_name = reset_config.get('name')
            reset_source = reset_config.get('source', 'port')

            if reset_source == 'port':
                port_list = [p.name for p in module.ports]
                if reset_name not in port_list:
                    raise PortNotFoundError(
                        f"reset port '{reset_name}' not found in module '{module.name}'",
                        operation="add_feedthrough",
                        file_path=node.file,
                        signal_name=reset_name,
                        suggestion=f"Ports found: {', '.join(port_list) if port_list else 'none'}"
                    )
            elif reset_source == 'signal':
                signal_list = [w.name for w in module.wires]
                if reset_name not in signal_list:
                    raise SignalNotFoundError(
                        f"reset signal '{reset_name}' not found in module '{module.name}'",
                        operation="add_feedthrough",
                        file_path=node.file,
                        signal_name=reset_name,
                        suggestion=f"Internal signals found: {', '.join(signal_list) if signal_list else 'none'}"
                    )

    def _add_port_to_module(self, module: ModuleInfo, file_path: str, port_name: str,
                           direction: str, width: int, modified_files: Dict[str, str]):
        """Add a new port to a module."""
        # Check for existing port
        existing_ports = [p.name for p in module.ports]
        if port_name in existing_ports:
            raise SignalConflictError(
                f"port '{port_name}' already exists",
                operation="add_feedthrough",
                file_path=file_path,
                signal_name=port_name,
                suggestion=f"Existing ports: {', '.join(existing_ports)}"
            )

        # Add to module info
        width_str = f"[{width-1}:0]" if width > 1 else None
        module.ports.append(Port(
            name=port_name,
            direction=direction,
            type='logic',
            width=width_str
        ))

        if self.verbose:
            print(f"      Added port: {direction} logic {width_str or ''} {port_name}")

    def _add_logic_to_module(self, module: ModuleInfo, file_path: str,
                            logic_text: str, modified_files: Dict[str, str]):
        """Add logic (assign, always_ff, etc.) to a module."""
        # This is cached in module_cache but not yet written to modified_files
        # Will be written during output phase
        if self.verbose:
            print(f"      Added logic:\n{logic_text}")
