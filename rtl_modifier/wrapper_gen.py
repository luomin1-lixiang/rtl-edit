"""
group_instances operation: Extract instances into a wrapper module.
"""

import os
from typing import List, Set, Dict, Tuple
from rtl_modifier.models import ModuleInfo, Port, Wire, Instance
from rtl_modifier.rtl_parser import RTLParser
from rtl_modifier.rtl_writer import RTLWriter
from rtl_modifier.exceptions import InstanceNotFoundError


class WrapperGenerator:
    """Generate wrapper module for grouped instances."""

    def __init__(self):
        self.parser = RTLParser()
        self.verbose = False

    def generate_wrapper(self, parent_info: ModuleInfo, parent_content: str,
                        instance_names: List[str], wrapper_module_name: str,
                        wrapper_file_path: str, input_dir: str, output_dir: str,
                        backup: bool = True) -> Tuple[str, str]:
        """
        Extract specified instances from parent into wrapper module.

        Returns: (modified_parent_content, wrapper_content)
        """
        # Validate that all instances exist in parent
        parent_instance_names = {inst.name for inst in parent_info.instances}
        for inst_name in instance_names:
            if inst_name not in parent_instance_names:
                existing = sorted(parent_instance_names)
                raise InstanceNotFoundError(
                    f"instance '{inst_name}' not found in module '{parent_info.name}'",
                    operation="group_instances",
                    file_path=parent_info.file_path,
                    signal_name=inst_name,
                    suggestion=f"Valid instances: {', '.join(existing) if existing else 'none'}"
                )

        # Get instances to group
        instances_to_group = [i for i in parent_info.instances if i.name in instance_names]

        # Classify signals: internal vs external
        internal_signals = self._classify_signals(
            parent_info, instances_to_group
        )

        # Infer wrapper port directions
        wrapper_ports = self._infer_wrapper_ports(
            parent_info, internal_signals, instances_to_group
        )

        # Generate wrapper module
        wrapper_content = self._generate_wrapper_module(
            wrapper_module_name, wrapper_ports, instances_to_group, internal_signals
        )

        # Modify parent: replace instances with wrapper instance
        modified_parent_content = self._modify_parent(
            parent_content, instances_to_group, wrapper_module_name
        )

        return modified_parent_content, wrapper_content

    def _classify_signals(self, parent_info: ModuleInfo,
                         instances_to_group: List[Instance]) -> Set[str]:
        """
        Classify signals as internal (only between grouped instances)
        or external (parent ports or non-grouped instances).

        Returns: set of signal names that are internal.
        """
        internal_signals = set()

        # Collect all signals connected to grouped instances
        grouped_instance_signals = set()
        for inst in instances_to_group:
            for signal in inst.port_connections.values():
                # Strip index if present (e.g., "data[7:0]" -> "data")
                base_signal = signal.split('[')[0].strip()
                # Filter out non-signals (literals, etc.)
                if not self._is_valid_signal_name(base_signal):
                    continue
                grouped_instance_signals.add(base_signal)

        # A signal is internal if:
        # 1. It's not a parent port
        # 2. It's only used by grouped instances (not non-grouped instances)
        parent_ports = {p.name for p in parent_info.ports}
        non_grouped_instances = [i for i in parent_info.instances
                                 if i.name not in {inst.name for inst in instances_to_group}]

        for signal in grouped_instance_signals:
            if signal in parent_ports:
                continue  # Not internal

            # Check if any non-grouped instance uses this signal
            is_used_by_non_grouped = False
            for inst in non_grouped_instances:
                if signal in inst.port_connections.values():
                    is_used_by_non_grouped = True
                    break

            if not is_used_by_non_grouped:
                internal_signals.add(signal)

        if self.verbose:
            print(f"  Internal signals: {internal_signals}")
            print(f"  External signals: {grouped_instance_signals - internal_signals}")

        return internal_signals

    def _is_valid_signal_name(self, signal: str) -> bool:
        """Check if a string is a valid signal name (identifier)."""
        import re
        if not signal:
            return False
        # Must start with letter or underscore, followed by alphanumeric or underscores
        if not re.match(r'^[a-zA-Z_]\w*$', signal):
            return False
        return True

    def _infer_wrapper_ports(self, parent_info: ModuleInfo,
                            internal_signals: Set[str],
                            instances_to_group: List[Instance]) -> List[Port]:
        """
        Infer wrapper module port directions from external signals.
        External signals are those not internal.
        """
        wrapper_ports = []

        # Collect external signals
        external_signals = set()
        for inst in instances_to_group:
            for signal in inst.port_connections.values():
                base_signal = signal.split('[')[0].strip()
                # Only add valid signal names (not literals)
                if not self._is_valid_signal_name(base_signal):
                    continue
                if base_signal not in internal_signals:
                    external_signals.add(base_signal)

        # Infer directions from parent ports
        parent_port_dict = {p.name: p for p in parent_info.ports}

        for signal in sorted(external_signals):
            if signal in parent_port_dict:
                parent_port = parent_port_dict[signal]
                wrapper_ports.append(Port(
                    name=signal,
                    direction=parent_port.direction,
                    type=parent_port.type,
                    width=parent_port.width
                ))
            else:
                # Signal not a parent port - ambiguous direction, default to inout
                wrapper_ports.append(Port(
                    name=signal,
                    direction='inout',
                    type='logic',
                    width=None
                ))

        return wrapper_ports

    def _generate_wrapper_module(self, module_name: str, ports: List[Port],
                                instances_to_group: List[Instance],
                                internal_signals: Set[str]) -> str:
        """Generate wrapper module RTL code."""
        lines = []

        # Module declaration
        lines.append(f"module {module_name} (")
        for idx, port in enumerate(ports):
            width_str = f" {port.width}" if port.width else ""
            comma = "," if idx < len(ports) - 1 else ""
            type_str = f"{port.type} " if port.type else ""
            lines.append(f"  {port.direction} {type_str}{width_str} {port.name}{comma}")
        lines.append(");")
        lines.append("")

        # Internal wire declarations
        if internal_signals:
            lines.append("  // Internal signals")
            for signal in sorted(internal_signals):
                lines.append(f"  logic {signal};")
            lines.append("")

        # Instance declarations (copy verbatim)
        lines.append("  // Grouped instances")
        for inst in instances_to_group:
            port_connections = ", ".join(
                f".{port}({signal})"
                for port, signal in inst.port_connections.items()
            )
            lines.append(f"  {inst.module_name} {inst.name} ({port_connections});")

        lines.append("")
        lines.append("endmodule")

        return "\n".join(lines)

    def _modify_parent(self, parent_content: str, instances_to_group: List[Instance],
                      wrapper_module_name: str) -> str:
        """Replace grouped instances in parent with single wrapper instance."""
        lines = parent_content.split('\n')

        # Find and collect line ranges to remove
        line_ranges_to_remove = []
        for inst in instances_to_group:
            if inst.line_start and inst.line_end:
                line_ranges_to_remove.append((inst.line_start, inst.line_end))

        # Sort by line number descending to remove from bottom up
        line_ranges_to_remove.sort(key=lambda x: x[0], reverse=True)

        # Remove instances
        for start, end in line_ranges_to_remove:
            # Convert to 0-indexed
            del lines[start - 1:end]

        # Insert wrapper instance at the location of the first removed instance
        if line_ranges_to_remove:
            insert_line = line_ranges_to_remove[-1][0]  # Last in sorted order (original first)

            # Generate wrapper instance declaration
            wrapper_inst_name = f"u_{wrapper_module_name.lower()}"
            wrapper_inst = self._generate_wrapper_instance_call(
                instances_to_group, wrapper_module_name, wrapper_inst_name
            )

            lines.insert(insert_line - 1, wrapper_inst)

        return '\n'.join(lines)

    def _generate_wrapper_instance_call(self, instances_to_group: List[Instance],
                                       wrapper_module_name: str, wrapper_inst_name: str) -> str:
        """Generate the wrapper instance instantiation call."""
        # Collect all unique signals used
        signals = set()
        for inst in instances_to_group:
            for signal in inst.port_connections.values():
                base_signal = signal.split('[')[0].strip()
                # Only include valid signal names
                if self._is_valid_signal_name(base_signal):
                    signals.add(signal)

        # Build port connection list
        port_connections = []
        for signal in sorted(signals):
            base_signal = signal.split('[')[0].strip()
            port_connections.append(f".{base_signal}({signal})")

        return f"  {wrapper_module_name} {wrapper_inst_name} ({', '.join(port_connections)});"
