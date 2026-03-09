"""
Core data models used throughout the tool.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class Port:
    """Represents a port in a module."""
    name: str
    direction: str  # 'input', 'output', 'inout'
    type: Optional[str] = None  # 'wire', 'reg', 'logic', None for non-ANSI
    width: Optional[str] = None  # e.g., '[7:0]', '[0:7]', None for 1-bit
    line_number: Optional[int] = None


@dataclass
class Wire:
    """Represents an internal wire/reg/logic in a module."""
    name: str
    type: str  # 'wire', 'reg', 'logic'
    width: Optional[str] = None  # e.g., '[7:0]', None for 1-bit
    line_number: Optional[int] = None


@dataclass
class Instance:
    """Represents an instance in a module."""
    name: str
    module_name: str
    port_connections: Dict[str, str] = field(default_factory=dict)  # port_name -> signal_name
    line_start: Optional[int] = None
    line_end: Optional[int] = None


@dataclass
class PortConnection:
    """Represents a port connection in an instance (signal_name for port_name)."""
    port_name: str
    signal_name: str


@dataclass
class ModuleInfo:
    """Complete information about a module parsed from RTL."""
    name: str
    ports: List[Port] = field(default_factory=list)
    wires: List[Wire] = field(default_factory=list)
    instances: List[Instance] = field(default_factory=list)
    file_path: str = ""
    is_ansi: bool = True  # True if module uses ANSI port style
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    port_declarations: Dict[str, str] = field(default_factory=dict)  # for non-ANSI: port_name -> declaration text
    has_generate_block: bool = False
    has_conditional_region: bool = False


@dataclass
class PathNode:
    """Represents one node in an add_feedthrough path."""
    instance: str  # hierarchical dot-notation path (e.g., 'top.u_grpA.u_instA')
    file: str
    role: Optional[str] = None  # 'source', 'destination', or None (passthrough)
    port: Optional[str] = None  # existing port name for source/dest
    stages: int = 0  # 0 for combinational, >0 for registered passthrough
    clock: Optional[Dict[str, Any]] = None  # {'name': 'clk', 'source': 'port'|'signal'}
    reset: Optional[Dict[str, Any]] = None  # {'name': 'rst', 'source': 'port'|'signal', 'active_low': bool, 'reset_value': int}
    line_number: Optional[int] = None


@dataclass
class FeedthroughEntry:
    """Configuration entry for one add_feedthrough signal."""
    port_name: str
    width: int
    path: List[PathNode] = field(default_factory=list)


@dataclass
class GlobalConfig:
    """Global configuration parameters."""
    input_dir: str = "./rtl/src"
    output_dir: Optional[str] = "./rtl/out"
    backup: bool = True


@dataclass
class ToolConfig:
    """Complete tool configuration loaded from YAML."""
    global_config: GlobalConfig = field(default_factory=GlobalConfig)
    group_instances: List[Dict[str, Any]] = field(default_factory=list)
    add_feedthrough: List[Dict[str, Any]] = field(default_factory=list)
