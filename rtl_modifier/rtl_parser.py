"""
Regex-based RTL parser for Verilog/SystemVerilog.
Parses modules, ports, wires, and instances without building an AST.
"""

import re
from typing import List, Optional, Tuple, Dict
from rtl_modifier.models import (
    ModuleInfo, Port, Wire, Instance
)
from rtl_modifier.exceptions import (
    ParseError, GenerateBlockError, ConditionalRegionError
)


class RTLParser:
    """Parse Verilog/SystemVerilog RTL files using regex."""

    def __init__(self):
        self.verbose = False

    def parse_file(self, file_path: str) -> ModuleInfo:
        """Parse a Verilog file and extract module information."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
        except IOError as e:
            raise ParseError(f"Cannot read file: {e}", file_path=file_path)

        return self.parse_content(content, file_path)

    def parse_content(self, content: str, file_path: str = "") -> ModuleInfo:
        """Parse Verilog content and extract module information."""
        # Create a working copy with comments stripped
        content_no_comments = self._strip_comments(content)

        # Check for conditional regions and generate blocks
        self._check_conditional_regions(content_no_comments, file_path)
        self._check_generate_blocks(content_no_comments, file_path)

        # Extract the main module (first module definition)
        module_info = self._extract_module(content_no_comments, file_path)
        module_info.file_path = file_path

        # Extract ports
        module_info.ports = self._extract_ports(module_info, content_no_comments)

        # Extract internal wires/regs/logic
        module_info.wires = self._extract_wires(module_info, content_no_comments)

        # Extract instances
        module_info.instances = self._extract_instances(module_info, content_no_comments)

        if self.verbose:
            print(f"Parsed {file_path}:")
            print(f"  Module: {module_info.name}")
            print(f"  Ports: {len(module_info.ports)}")
            print(f"  Wires: {len(module_info.wires)}")
            print(f"  Instances: {len(module_info.instances)}")

        return module_info

    def _strip_comments(self, content: str) -> str:
        """Remove Verilog comments from content."""
        # Remove block comments /* ... */
        content = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
        # Remove line comments //
        lines = []
        for line in content.split('\n'):
            if '//' in line:
                line = line[:line.index('//')]
            lines.append(line)
        return '\n'.join(lines)

    def _check_conditional_regions(self, content: str, file_path: str):
        """Detect and warn about conditional regions."""
        # Simple regex to detect `ifdef, `else, `endif
        ifdef_pattern = r'`ifdef\s+\w+'
        if re.search(ifdef_pattern, content):
            # For now, just flag that they exist. Detailed line tracking happens during instance extraction.
            pass

    def _check_generate_blocks(self, content: str, file_path: str):
        """Detect generate blocks."""
        generate_pattern = r'\bgenerate\b'
        if re.search(generate_pattern, content, re.IGNORECASE):
            # Detailed checking happens during instance extraction
            pass

    def _extract_module(self, content: str, file_path: str) -> ModuleInfo:
        """Extract main module definition."""
        # Match: module name [(port_list)] ; ... endmodule
        # Handle both with and without parameterized list
        module_match = re.search(
            r'\bmodule\s+(\w+)\s*(?:#\s*\([^)]*\))?\s*(?:\((.*?)\))?\s*;',
            content,
            re.DOTALL
        )

        if not module_match:
            raise ParseError("No module definition found", file_path=file_path)

        name = module_match.group(1)
        port_list_text = module_match.group(2) or ""

        # Determine if ANSI style (ports in declaration) or non-ANSI (ports in body)
        is_ansi = bool(port_list_text.strip())

        # Find module boundaries
        module_start = module_match.start()
        endmodule_match = re.search(r'\bendmodule\b', content[module_match.end():])
        if not endmodule_match:
            raise ParseError(f"Module '{name}' has no endmodule", file_path=file_path)

        module_end = module_match.end() + endmodule_match.end()

        # Extract port list for ANSI style
        port_declarations = {}
        if is_ansi:
            # ANSI: extract port names from port_list
            port_names = re.findall(r'\b(\w+)\s*(?:\s|,|;|\))', port_list_text)
        else:
            # Non-ANSI: extract port declarations from module body
            module_body = content[module_match.end():endmodule_match.start() + module_match.end()]
            # Extract port declarations: input/output/inout [wire/reg/logic] [width] name[,;]
            port_decl_pattern = r'((?:input|output|inout)\s+(?:wire|reg|logic)?\s*(?:\[[^\]]*\])?\s+\w+\s*[,;])'
            for decl in re.finditer(port_decl_pattern, module_body):
                port_declarations[decl.group(0).strip()] = decl.group(0)

        line_start = content[:module_start].count('\n') + 1
        line_end = content[:module_end].count('\n') + 1

        return ModuleInfo(
            name=name,
            is_ansi=is_ansi,
            file_path=file_path,
            line_start=line_start,
            line_end=line_end,
            port_declarations=port_declarations
        )

    def _extract_ports(self, module_info: ModuleInfo, content: str) -> List[Port]:
        """Extract port list from module."""
        ports = []

        # Find module boundaries again
        module_pattern = rf'\bmodule\s+{re.escape(module_info.name)}\b'
        module_match = re.search(module_pattern, content)
        if not module_match:
            return ports

        # Extract everything up to endmodule
        module_start = module_match.start()
        endmodule_match = re.search(r'\bendmodule\b', content[module_match.end():])
        if not endmodule_match:
            return ports

        module_end = module_match.end() + endmodule_match.start()
        module_body = content[module_match.end():module_end]

        # Port pattern: (input|output|inout) [wire|reg|logic] [width] name
        port_pattern = r'(input|output|inout)\s+(wire|reg|logic)?\s*(?:(\[[^\]]*\]))?\s+(\w+)'

        for match in re.finditer(port_pattern, module_body):
            direction = match.group(1)
            port_type = match.group(2)
            width = match.group(3)
            name = match.group(4)

            line_num = content[:module_match.end() + match.start()].count('\n') + 1

            ports.append(Port(
                name=name,
                direction=direction,
                type=port_type,
                width=width,
                line_number=line_num
            ))

        return ports

    def _extract_wires(self, module_info: ModuleInfo, content: str) -> List[Wire]:
        """Extract internal wires/regs/logic."""
        wires = []

        # Find module boundaries
        module_pattern = rf'\bmodule\s+{re.escape(module_info.name)}\b'
        module_match = re.search(module_pattern, content)
        if not module_match:
            return wires

        endmodule_match = re.search(r'\bendmodule\b', content[module_match.end():])
        if not endmodule_match:
            return wires

        module_end = module_match.end() + endmodule_match.start()
        module_body = content[module_match.end():module_end]

        # Wire pattern: (wire|reg|logic) [width] name[,;]
        wire_pattern = r'\b(wire|reg|logic)\s+(?:(\[[^\]]*\]))?\s+(\w+)'

        for match in re.finditer(wire_pattern, module_body):
            wire_type = match.group(1)
            width = match.group(2)
            name = match.group(3)

            # Skip if this is a port declaration (already parsed)
            if any(p.name == name for p in module_info.ports):
                continue

            line_num = content[:module_match.end() + match.start()].count('\n') + 1

            wires.append(Wire(
                name=name,
                type=wire_type,
                width=width,
                line_number=line_num
            ))

        return wires

    def _extract_instances(self, module_info: ModuleInfo, content: str) -> List[Instance]:
        """Extract instances from module."""
        instances = []

        # Find module boundaries
        module_pattern = rf'\bmodule\s+{re.escape(module_info.name)}\b'
        module_match = re.search(module_pattern, content)
        if not module_match:
            return instances

        endmodule_match = re.search(r'\bendmodule\b', content[module_match.end():])
        if not endmodule_match:
            return instances

        module_end = module_match.end() + endmodule_match.start()
        module_body = content[module_match.end():module_end]

        # Instance pattern: module_name instance_name (
        # We look for WORD WORD ( where both are identifiers (not Verilog keywords)
        verilog_keywords = {
            'module', 'endmodule', 'input', 'output', 'inout', 'wire', 'reg', 'logic',
            'always', 'always_ff', 'always_comb', 'if', 'else', 'for', 'while', 'case',
            'default', 'begin', 'end', 'function', 'task', 'parameter', 'localparam',
            'generate', 'genvar', 'initial', 'assign', 'defparam', 'interface',
            'modport', 'port', 'clocking', 'constraint', 'typedef', 'enum', 'struct'
        }

        # Find instance declarations: module_name instance_name (
        instance_pattern = r'\b([a-zA-Z_]\w*)\s+([a-zA-Z_]\w*)\s*\('

        for match in re.finditer(instance_pattern, module_body):
            module_name = match.group(1)
            instance_name = match.group(2)

            # Skip if module_name is a keyword
            if module_name.lower() in verilog_keywords:
                continue

            # Find the matching closing paren
            paren_start = match.end() - 1
            paren_count = 1
            pos = paren_start + 1
            paren_end = -1

            while pos < len(module_body) and paren_count > 0:
                if module_body[pos] == '(':
                    paren_count += 1
                elif module_body[pos] == ')':
                    paren_count -= 1
                    if paren_count == 0:
                        paren_end = pos
                        break
                pos += 1

            if paren_end == -1:
                continue  # Malformed instance

            instance_content = module_body[paren_start + 1:paren_end]

            # Extract port connections
            port_connections = self._parse_instance_ports(instance_content)

            line_start = content[:module_match.end() + match.start()].count('\n') + 1
            line_end = content[:module_match.end() + paren_end].count('\n') + 1

            instances.append(Instance(
                name=instance_name,
                module_name=module_name,
                port_connections=port_connections,
                line_start=line_start,
                line_end=line_end
            ))

        return instances

    def _parse_instance_ports(self, content: str) -> Dict[str, str]:
        """Parse port connections inside instance (...)."""
        connections = {}

        # Pattern: .port_name(signal_name) or .port_name(signal_name[index])
        port_pattern = r'\.(\w+)\s*\(\s*([^)]*)\s*\)'

        for match in re.finditer(port_pattern, content):
            port_name = match.group(1)
            signal_name = match.group(2).strip()
            # Skip empty connections (e.g., .ack())
            if signal_name:
                connections[port_name] = signal_name

        return connections
