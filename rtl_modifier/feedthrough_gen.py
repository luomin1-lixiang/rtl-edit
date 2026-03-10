"""
add_feedthrough operation: Add feedthrough ports and wiring through hierarchy path.
"""

import re
from typing import List, Dict, Optional, Tuple
from rtl_modifier.models import ModuleInfo, PathNode, FeedthroughEntry, Port, Wire
from rtl_modifier.rtl_parser import RTLParser
from rtl_modifier.rtl_writer import RTLWriter
from rtl_modifier.exceptions import (
    PortNotFoundError, SignalNotFoundError, SignalConflictError
)
from rtl_modifier.utils import resolve_file_path, read_file


class FeedthroughGenerator:
    """Generate feedthrough signals through hierarchy path."""

    def __init__(self):
        self.parser = RTLParser()
        self.verbose = False
        self.file_contents = {}  # Lazy-loaded file cache: resolved_path -> content

    def add_feedthrough(self, entry: FeedthroughEntry, module_cache: Dict[str, ModuleInfo],
                       input_dir: str = None) -> Dict[str, str]:
        """
        Add feedthrough signal through path.

        Args:
            entry: FeedthroughEntry configuration
            module_cache: Dict of file_path -> ModuleInfo for caching parsed modules
            input_dir: Input directory for resolving relative paths

        Returns:
            Dict of resolved_file_path -> modified_content
        """
        self.input_dir = input_dir or "."
        self.file_contents = {}  # Reset for each feedthrough entry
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

        # Process each node
        for idx in range(len(path)):
            current_node = path[idx]
            current_module = self._get_or_parse_module(current_node.file, module_cache)
            resolved_path = self._resolve_path(current_node.file)

            if self.verbose:
                print(f"\n  Processing node {idx}: {current_node.instance}")

            # Handle source node
            if current_node.role == 'source':
                self._handle_source_node(current_node, current_module, port_name, width)

            # Handle intermediate (passthrough) node
            elif current_node.role is None:
                self._handle_passthrough_node(
                    current_node, current_module, port_name, width
                )

            # Handle destination node
            elif current_node.role == 'destination':
                self._handle_destination_node(current_node, current_module, port_name, width)

        return self.file_contents

    def _resolve_path(self, node_file: str) -> str:
        """Resolve file path to absolute path."""
        return resolve_file_path(node_file, self.input_dir)

    def _get_content(self, resolved_path: str) -> str:
        """Get file content, lazily loading and caching from disk."""
        if resolved_path not in self.file_contents:
            self.file_contents[resolved_path] = read_file(resolved_path)
        return self.file_contents[resolved_path]

    def _set_content(self, resolved_path: str, content: str):
        """Update cached content."""
        self.file_contents[resolved_path] = content

    def _get_or_parse_module(self, file_path: str, cache: Dict[str, ModuleInfo]) -> ModuleInfo:
        """Get module from cache or parse it."""
        resolved_path = self._resolve_path(file_path)

        if resolved_path not in cache:
            cache[resolved_path] = self.parser.parse_file(resolved_path)
        return cache[resolved_path]

    def _handle_source_node(self, node: PathNode, module: ModuleInfo, port_name: str,
                           width: int):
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
                                port_name: str, width: int):
        """Handle intermediate (passthrough) node: add ports and wiring."""
        resolved_path = self._resolve_path(current_node.file)

        # Add input port {port_name}_i to current module
        input_port_name = f"{port_name}_i"
        self._add_port_to_module(
            current_module, current_node.file, input_port_name, 'input', width
        )

        # Add output port {port_name}_o to current module
        output_port_name = f"{port_name}_o"
        self._add_port_to_module(
            current_module, current_node.file, output_port_name, 'output', width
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
        self._add_logic_to_module(current_node.file, logic)

        if self.verbose:
            print(f"    Passthrough: added ports and logic (stages={current_node.stages})")

    def _handle_destination_node(self, node: PathNode, module: ModuleInfo, port_name: str,
                                width: int):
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
            module, node.file, port_to_add, 'input', width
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
                           direction: str, width: int):
        """
        Add a new port to a module.
        Updates both the ModuleInfo and the file content.
        """
        resolved_path = self._resolve_path(file_path)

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
        width_str = f"[{width-1}:0]" if width > 1 else ""
        port_decl = f"{direction} logic {width_str} {port_name}".strip()
        module.ports.append(Port(
            name=port_name,
            direction=direction,
            type='logic',
            width=width_str if width_str else None
        ))

        # Modify file content
        content = self._get_content(resolved_path)

        # Find module header with optional parameters
        # Pattern: module <name> [#(...)] ( ... );
        # Allow for optional parameter block
        module_pattern = r'module\s+\w+(?:\s*#\s*\([^)]*\))?\s*\('
        match = re.search(module_pattern, content)
        if not match:
            if self.verbose:
                print(f"      WARNING: Could not find module header in {file_path}")
            return

        # Find the closing paren of port list
        start_pos = match.end() - 1  # Position of opening paren
        paren_count = 1
        pos = start_pos + 1
        close_paren_pos = -1

        while pos < len(content) and paren_count > 0:
            if content[pos] == '(':
                paren_count += 1
            elif content[pos] == ')':
                paren_count -= 1
                if paren_count == 0:
                    close_paren_pos = pos
                    break
            pos += 1

        if close_paren_pos == -1:
            if self.verbose:
                print(f"      WARNING: Could not find port list closing paren in {file_path}")
            return

        # Insert new port before closing paren
        # Add comma if there are existing ports
        port_section = content[start_pos+1:close_paren_pos]
        if port_section.strip():
            # Has existing ports, add comma and newline before
            insertion = f",\n  {port_decl}"
        else:
            # Empty port list
            insertion = f"\n  {port_decl}\n  "

        new_content = content[:close_paren_pos] + insertion + content[close_paren_pos:]
        self._set_content(resolved_path, new_content)

        if self.verbose:
            print(f"      Added port: {port_decl}")

    def _add_logic_to_module(self, file_path: str, logic_text: str):
        """
        Add logic (assign, always_ff, etc.) to a module.
        Inserts just before 'endmodule'.
        """
        resolved_path = self._resolve_path(file_path)
        content = self._get_content(resolved_path)

        # Find endmodule
        endmodule_pos = content.rfind('endmodule')
        if endmodule_pos == -1:
            if self.verbose:
                print(f"      WARNING: Could not find 'endmodule' in {file_path}")
            return

        # Find the line start (go back to newline)
        line_start = endmodule_pos
        while line_start > 0 and content[line_start - 1] != '\n':
            line_start -= 1

        # Insert logic with newlines
        insertion = f"\n{logic_text}\n"
        new_content = content[:line_start] + insertion + content[line_start:]
        self._set_content(resolved_path, new_content)

        if self.verbose:
            print(f"      Added logic (before endmodule)")
