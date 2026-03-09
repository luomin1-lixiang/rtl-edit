"""
Text-level RTL modification utilities.
Handles insertion and replacement of text in RTL files.
"""

import re
from typing import Optional, Tuple


class RTLWriter:
    """Utilities for modifying RTL text."""

    @staticmethod
    def insert_port(module_ports_section: str, new_port: str, direction: str) -> str:
        """
        Insert a new port into module port list.
        Handles both ANSI and non-ANSI style.

        For ANSI: adds to port list before )
        For non-ANSI: adds declaration in body
        """
        # For ANSI style: find the closing ) of port list
        # and insert before it
        if ')' in module_ports_section:
            # Add comma before new port if needed
            if module_ports_section.rstrip().endswith(','):
                new_port_decl = f"\n  {direction} {new_port},"
            else:
                # Check if there are existing ports
                if re.search(r'\w+\s*\)', module_ports_section):
                    new_port_decl = f",\n  {direction} {new_port}"
                else:
                    new_port_decl = f"{direction} {new_port}"

            # Insert before )
            result = module_ports_section.replace(')', new_port_decl + '\n)', 1)
            return result

        return module_ports_section

    @staticmethod
    def insert_text_before_line(content: str, line_number: int, text: str) -> str:
        """Insert text before a specific line number (1-indexed)."""
        lines = content.split('\n')
        if line_number < 1 or line_number > len(lines) + 1:
            return content
        lines.insert(line_number - 1, text)
        return '\n'.join(lines)

    @staticmethod
    def insert_text_after_line(content: str, line_number: int, text: str) -> str:
        """Insert text after a specific line number (1-indexed)."""
        lines = content.split('\n')
        if line_number < 1 or line_number > len(lines):
            return content
        lines.insert(line_number, text)
        return '\n'.join(lines)

    @staticmethod
    def replace_lines(content: str, start_line: int, end_line: int, replacement_text: str) -> str:
        """Replace lines start_line to end_line (1-indexed, inclusive) with replacement_text."""
        lines = content.split('\n')
        if start_line < 1 or end_line < start_line or end_line > len(lines):
            return content
        lines[start_line - 1:end_line] = [replacement_text]
        return '\n'.join(lines)

    @staticmethod
    def find_insertion_point(content: str, marker: str, insert_before: bool = False) -> int:
        """Find line number for insertion point based on a marker string."""
        lines = content.split('\n')
        for idx, line in enumerate(lines):
            if marker in line:
                return idx + (0 if insert_before else 1)
        return -1

    @staticmethod
    def insert_wire_declaration(content: str, insertion_line: int, wire_decls: str) -> str:
        """
        Insert wire declarations at a specific line.
        Typically after module port declarations and before first assign or always.
        """
        return RTLWriter.insert_text_before_line(content, insertion_line, wire_decls)

    @staticmethod
    def generate_wire_declaration(name: str, width: Optional[str] = None, type_: str = "logic") -> str:
        """Generate a wire/logic declaration."""
        if width:
            return f"  {type_} {width} {name};"
        else:
            return f"  {type_} {name};"

    @staticmethod
    def generate_assign(lhs: str, rhs: str) -> str:
        """Generate an assign statement."""
        return f"  assign {lhs} = {rhs};"

    @staticmethod
    def generate_instance(module_name: str, instance_name: str, port_connections: str) -> str:
        """Generate an instance instantiation."""
        return f"  {module_name} {instance_name} ({port_connections});"

    @staticmethod
    def generate_always_ff_block(clock_name: str, reset_config: Optional[dict],
                                 body: str) -> str:
        """Generate an always_ff block with optional reset."""
        if reset_config is None:
            # No reset
            block = f"  always_ff @(posedge {clock_name}) begin\n{body}\n  end"
        else:
            reset_name = reset_config['name']
            active_low = reset_config.get('active_low', True)
            reset_edge = 'negedge' if active_low else 'posedge'
            block = f"  always_ff @(posedge {clock_name} or {reset_edge} {reset_name}) begin\n"
            block += f"    if ({'' if active_low else '!'}({reset_name})) begin\n"
            block += body
            block += f"    end\n"
            block += f"  end"

        return block

    @staticmethod
    def generate_feedthrough_logic(port_name: str, stages: int = 0,
                                  clock_config: Optional[dict] = None,
                                  reset_config: Optional[dict] = None) -> str:
        """
        Generate feedthrough logic (assign or register slices).
        Returns a string ready to insert into module.
        """
        if stages == 0:
            # Combinational: simple assign
            return RTLWriter.generate_assign(f"{port_name}_o", f"{port_name}_i")

        # Registered: generate shift register pipeline
        lines = []

        # Declare shift register
        if stages == 1:
            lines.append(f"  logic {port_name}_ff;")
        else:
            lines.append(f"  logic [{stages-1}:0] {port_name}_pipe;")

        # Generate always_ff block
        if stages == 1:
            # Single FF
            ff_body = f"    {port_name}_ff <= {port_name}_i;"
        else:
            # Shift register
            ff_body = f"    {port_name}_pipe <= {{{port_name}_i, {port_name}_pipe[{stages-1}:1]}};"

        always_block = RTLWriter.generate_always_ff_block(
            clock_config['name'] if clock_config else 'clk',
            reset_config,
            ff_body
        )
        lines.append(always_block)

        # Generate output assignment
        if stages == 1:
            lines.append(RTLWriter.generate_assign(f"{port_name}_o", f"{port_name}_ff"))
        else:
            lines.append(RTLWriter.generate_assign(f"{port_name}_o", f"{port_name}_pipe[{stages-1}]"))

        return "\n".join(lines)
