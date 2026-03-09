"""
CLI entry point and orchestration.
"""

import argparse
import sys
import os
from rtl_modifier.config import load_config
from rtl_modifier.rtl_parser import RTLParser
from rtl_modifier.wrapper_gen import WrapperGenerator
from rtl_modifier.feedthrough_gen import FeedthroughGenerator
from rtl_modifier.utils import read_file, write_file, resolve_file_path, ensure_output_dir
from rtl_modifier.models import ModuleInfo
from rtl_modifier.exceptions import RTLModifierError


class RTLModifierCLI:
    """Main CLI orchestrator."""

    def __init__(self):
        self.parser = RTLParser()
        self.wrapper_gen = WrapperGenerator()
        self.feedthrough_gen = FeedthroughGenerator()
        self.verbose = False
        self.dry_run = False

    def run(self, args):
        """Main entry point."""
        try:
            # Load config
            if self.verbose:
                print(f"Loading config from {args.config}")

            config = load_config(args.config)

            # Determine input/output directories
            input_dir = os.path.abspath(config.global_config.input_dir)
            output_dir = args.output_dir or config.global_config.output_dir
            if output_dir:
                output_dir = os.path.abspath(output_dir)
            if args.in_place:
                output_dir = None  # In-place modification

            if self.verbose:
                print(f"Input dir: {input_dir}")
                print(f"Output dir: {output_dir if output_dir else 'in-place'}")
                print(f"Backup: {config.global_config.backup}")

            # Determine which operations to run
            operations = args.operation
            if 'all' in operations:
                operations = ['group_instances', 'add_feedthrough']

            # Run operations
            if 'group_instances' in operations and config.group_instances:
                self._run_group_instances(config, input_dir, output_dir)

            if 'add_feedthrough' in operations and config.add_feedthrough:
                self._run_feedthrough(config, input_dir, output_dir)

            print("Done!")
            return 0

        except RTLModifierError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
            if self.verbose:
                import traceback
                traceback.print_exc()
            return 1

    def _run_group_instances(self, config, input_dir, output_dir):
        """Run group_instances operation."""
        print("\n=== group_instances ===")

        for entry in config.group_instances:
            wrapper_name = entry.get('wrapper_name')
            wrapper_module = entry.get('wrapper_module')
            wrapper_file = entry.get('wrapper_file')
            parent_file = entry.get('parent_file')
            instances = entry.get('instances', [])

            print(f"\nGrouping instances for {wrapper_name}...")
            if self.verbose:
                print(f"  Parent: {parent_file}")
                print(f"  Wrapper: {wrapper_module} ({wrapper_file})")
                print(f"  Instances: {instances}")

            # Resolve file paths
            parent_file_path = resolve_file_path(parent_file, input_dir)
            wrapper_file_path = resolve_file_path(wrapper_file, input_dir)

            if output_dir:
                from rtl_modifier.utils import get_relative_output_path
                parent_output_path = get_relative_output_path(parent_file_path, input_dir, output_dir)
                wrapper_output_path = get_relative_output_path(wrapper_file_path, input_dir, output_dir)
            else:
                parent_output_path = parent_file_path
                wrapper_output_path = wrapper_file_path

            # Parse parent module
            parent_content = read_file(parent_file_path)
            parent_info = self.parser.parse_content(parent_content, parent_file_path)

            # Generate wrapper
            modified_parent, wrapper_content = self.wrapper_gen.generate_wrapper(
                parent_info, parent_content, instances, wrapper_module,
                wrapper_file_path, input_dir, output_dir,
                backup=config.global_config.backup
            )

            # Output
            if self.dry_run:
                print(f"\n[DRY RUN] Would write {parent_output_path}:")
                print("  (modified parent module)")
                print(f"\n[DRY RUN] Would write {wrapper_output_path}:")
                print(wrapper_content)
            else:
                write_file(parent_output_path, modified_parent, config.global_config.backup)
                write_file(wrapper_output_path, wrapper_content, config.global_config.backup)
                print(f"  Wrote {parent_output_path}")
                print(f"  Wrote {wrapper_output_path}")

    def _run_feedthrough(self, config, input_dir, output_dir):
        """Run add_feedthrough operation."""
        print("\n=== add_feedthrough ===")

        # Build module cache
        module_cache = {}

        for entry_config in config.add_feedthrough:
            port_name = entry_config.get('port_name')
            width = entry_config.get('width', 1)
            path_config = entry_config.get('path', [])

            print(f"\nAdding feedthrough for '{port_name}' (width={width})...")

            # Parse path nodes
            from rtl_modifier.models import PathNode, FeedthroughEntry
            path_nodes = []
            for node_config in path_config:
                node = PathNode(
                    instance=node_config.get('instance'),
                    file=node_config.get('file'),
                    role=node_config.get('role'),
                    port=node_config.get('port'),
                    stages=node_config.get('stages', 0),
                    clock=node_config.get('clock'),
                    reset=node_config.get('reset')
                )
                path_nodes.append(node)

            entry = FeedthroughEntry(
                port_name=port_name,
                width=width,
                path=path_nodes
            )

            # Add feedthrough
            modified_files = self.feedthrough_gen.add_feedthrough(entry, module_cache, input_dir)

            # Output
            if self.dry_run:
                print(f"\n[DRY RUN] Would modify {len(modified_files)} files")
                for file_path in modified_files:
                    print(f"  {file_path}")
            else:
                for file_path in modified_files:
                    content = modified_files[file_path]
                    if output_dir:
                        from rtl_modifier.utils import get_relative_output_path
                        output_path = get_relative_output_path(file_path, input_dir, output_dir)
                    else:
                        output_path = file_path

                    write_file(output_path, content, config.global_config.backup)
                    print(f"  Wrote {output_path}")


def main():
    """Entry point."""
    parser = argparse.ArgumentParser(
        description="RTL Modifier Tool - Modify Verilog/SystemVerilog via YAML config"
    )
    parser.add_argument('--config', required=True, help='YAML config file')
    parser.add_argument('--op', dest='operation', default=['all'], nargs='+',
                       choices=['group_instances', 'add_feedthrough', 'all'],
                       help='Operation(s) to run (default: all)')
    parser.add_argument('--output-dir', help='Override output directory from config')
    parser.add_argument('--in-place', action='store_true', help='Modify files in place')
    parser.add_argument('--dry-run', action='store_true', help='Preview without writing')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')

    args = parser.parse_args()

    cli = RTLModifierCLI()
    cli.verbose = args.verbose
    cli.dry_run = args.dry_run
    cli.parser.verbose = args.verbose
    cli.wrapper_gen.verbose = args.verbose
    cli.feedthrough_gen.verbose = args.verbose

    return cli.run(args)


if __name__ == '__main__':
    sys.exit(main())
