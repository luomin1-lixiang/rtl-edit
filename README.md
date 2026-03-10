# RTL Modifier Tool

A Python CLI tool for modifying Verilog/SystemVerilog RTL source code via YAML config.

## Features

Two main operations:

1. **`group_instances`**: Extract specified instances from a parent module into a new wrapper module
2. **`add_feedthrough`**: Add ports + feedthrough wires + pipeline register slices through an explicit module hierarchy path

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python -m rtl_modifier --config config.yaml [--op group_instances|add_feedthrough|all] [--output-dir ./out] [--in-place] [--dry-run] [--verbose]
```

## YAML Config Schema

See detailed examples in:
- **`YAML_EXAMPLES.md`** - Complete documentation with 10+ examples
- **`examples/`** - Ready-to-run configuration files

### Quick Example: add_feedthrough

```yaml
global:
  input_dir: ./rtl/src
  output_dir: ./rtl/out
  backup: true

add_feedthrough:
  - port_name: debug_signal
    width: 8
    path:
      # Source: existing output port
      - instance: chip_top.u_cpu
        file: cpu_core.sv
        port: debug_out
        role: source

      # Passthrough: add ports to intermediate modules
      - instance: chip_top
        file: chip_top.sv
        stages: 0  # Combinational logic

      # Destination: create new input port
      - instance: chip_top.u_mem
        file: mem_controller.sv
        role: destination
```

### add_feedthrough

Add feedthrough signals through a hierarchy path:

```yaml
add_feedthrough:
  - port_name: data
    width: 8
    path:
      - instance: top.u_grpA.u_instA
        file: modA.sv
        port: data_out
        role: source
      - instance: top.u_grpA
        file: grpA.sv
        stages: 0
      - instance: top.u_grpB.u_instB
        file: modB.sv
        stages: 2
        clock:
          name: clk_fast
          source: port
        reset:
          name: rst_n
          source: signal
          active_low: true
      - instance: top.u_grpB.u_instC
        file: modC.sv
        port: data_in
        role: destination
```

## CLI Options

- `--config CONFIG_FILE`: Path to YAML config file (required)
- `--op OPERATION`: Operation to run: `group_instances`, `add_feedthrough`, or `all` (default: all)
- `--output-dir DIR`: Override output directory from config
- `--in-place`: Modify files in place (overrides output_dir setting)
- `--dry-run`: Print planned modifications without writing files
- `--verbose`: Show detailed parsing info and wiring decisions

## Examples

### Dry-run to preview changes

```bash
python -m rtl_modifier --config my_config.yaml --dry-run
```

### Process only group_instances operation

```bash
python -m rtl_modifier --config my_config.yaml --op group_instances
```

### Modify files in place

```bash
python -m rtl_modifier --config my_config.yaml --in-place
```

## Error Handling

All validation errors are collected and printed together at startup. The tool exits before modifying any files if errors are found.

Error messages include:
- Operation name and specific signal/instance name
- File path and line number (where available)
- Description of the problem
- Concrete suggestion for fixing

## Limitations

- Sub-module port directions unknown during grouping (inferred from parent ports)
- Macros and `` `ifdef `` regions detected and errors raised
- Complex SV types (struct, interface) warrant warnings
- Instances inside `generate` blocks not supported
- Non-ANSI port style supported
