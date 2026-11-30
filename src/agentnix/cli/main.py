import argparse
import json
import sys
from pathlib import Path
from agentnix import __version__
from agentnix.agents.registry import NAMES, agent_id, get
from agentnix.config.loader import load, DEFAULT
from agentnix.errors import StackError
from agentnix.service import Service
from agentnix.state.paths import Paths
from agentnix.state.lockfile import write_json
from agentnix.state.generations import Transactions
from agentnix.state.locking import locked
from agentnix.cli.commands.export import export_environment
from agentnix.cli.commands.doctor import diagnose


def parser():
    root = argparse.ArgumentParser(
        prog="agentnix", description="Manage reproducible AI application environments"
    )
    root.add_argument("--version", action="version", version=f"agentnix {__version__}")
    root.add_argument("--config", type=Path, help="Global manifest path")
    root.add_argument(
        "--project",
        type=Path,
        help="Explicit project root; project settings are never auto-applied",
    )
    root.add_argument("--profile", help="Named configuration profile")
    root.add_argument("--resolved-config", action="store_true", help=argparse.SUPPRESS)
    root.add_argument(
        "--state-dir", type=Path, help="Override state directory (useful for isolated environments)"
    )
    sub = root.add_subparsers(dest="command", required=True)

    def command(name, description, changes=False):
        p = sub.add_parser(name, help=description)
        p.add_argument("--json", action="store_true", help="Print machine-readable output")
        if changes:
            p.add_argument(
                "--dry-run",
                action="store_true",
                help="Preview without changing files or resolving sources",
            )
        return p

    init = command("init", "Create a configuration manifest", True)
    init.add_argument("--preset", choices=["minimal", "development"], default="minimal")
    init.add_argument("--agents", nargs="+", choices=(*NAMES, "zcode-cli"), default=[])
    command("list", "List application capabilities")
    command("status", "Show versions and environment state")
    config = sub.add_parser("config", help="Inspect configuration changes")
    config_sub = config.add_subparsers(dest="config_command", required=True)
    diff = config_sub.add_parser("diff", help="Preview managed configuration changes")
    diff.add_argument("--json", action="store_true")
    apply = command("apply", "Install and apply the selected environment", True)
    apply.add_argument(
        "--adopt", action="store_true", help="Back up and adopt existing configuration fields"
    )
    apply.add_argument(
        "--configuration-only", action="store_true", help="Use Home Manager-provided packages"
    )
    update = command("update", "Resolve and build upstream releases", True)
    update.add_argument("applications", nargs="*", type=agent_id)
    update.add_argument(
        "--all", action="store_true", help="Update enabled applications, excluding plugins"
    )
    update.add_argument("--plugins", nargs="+", choices=["superpowers"])
    update.add_argument(
        "--no-activate",
        action="store_true",
        help="Prepare versions without changing active applications or configuration",
    )
    pin = command("pin", "Resolve and pin an application version", True)
    pin.add_argument("application", type=agent_id, choices=NAMES)
    pin.add_argument("version")
    command("rollback", "Restore the preceding generation", True)
    doctor = command("doctor", "Check configuration, credentials, and integrations")
    doctor.add_argument(
        "--probe-mcp",
        action="store_true",
        help="Start configured local MCP servers and check their protocol without invoking tools",
    )
    export = command("export", "Export configuration references and reproducible artifacts", True)
    export.add_argument("destination", type=Path)
    runtime = sub.add_parser("_exec", help=argparse.SUPPRESS)
    runtime.add_argument("spec", type=Path)
    runtime.add_argument("arguments", nargs=argparse.REMAINDER)
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "_exec":
            from agentnix.runtime import execute

            execute(args.spec, args.arguments)
            return 0
        paths = Paths.discover(args.project)
        paths = Paths(
            paths.home,
            args.config.expanduser().absolute() if args.config else paths.config,
            args.state_dir.expanduser().absolute() if args.state_dir else paths.state,
            paths.project,
        )
        if args.command == "init":
            target = paths.project / ".agentnix/config.json" if paths.project else paths.config
            if target.exists():
                raise StackError(f"Configuration already exists: {target}")
            config = dict(DEFAULT)
            targets = args.agents or (["pi"] if args.preset == "development" else [])
            config["agents"] = {
                ("zcode-cli" if name == "zcode" else name): {"enable": True} for name in targets
            }
            if args.preset == "development":
                from agentnix.integrations.plugins.superpowers import NATIVE

                supported = [name for name in targets if name in NATIVE]
                config["plugins"] = (
                    {"superpowers": {"enable": True, "agents": supported}} if supported else {}
                )
            if not args.dry_run:
                write_json(target, config)
            result = {"path": str(target), "dryRun": args.dry_run, "configuration": config}
        elif args.command == "list":
            result = {
                name: {"executable": get(name).executable, **get(name).capabilities()}
                for name in NAMES
            }
        else:
            config = load(
                paths.config, None if args.resolved_config else paths.project, args.profile
            )
            service = Service(paths, config)
            if args.command == "status":
                result = service.inspection()
            elif args.command == "doctor":
                result = diagnose(service, args.probe_mcp)
            elif args.command == "config":
                result = service.preview()
            elif args.command == "apply":
                result = (
                    service.preview()
                    if args.dry_run
                    else service.apply(
                        adopt=args.adopt,
                        configuration_only=args.configuration_only
                        or config["mode"] == "declarative",
                    )
                )
            elif args.command == "update":
                names = list(service.enabled) if args.all else args.applications
                if not names and not args.plugins:
                    raise StackError("Select an application, --all, or --plugins")
                if args.all and args.applications:
                    raise StackError("Choose application names or --all, not both")
                for name in names:
                    if name not in service.enabled:
                        raise StackError(f"Application is not enabled: {name}")
                if any(
                    name not in config["plugins"] or not config["plugins"][name].get("enable", True)
                    for name in (args.plugins or [])
                ):
                    raise StackError("Enable the selected plugin before updating it")
                result = (
                    service.preview("update", names, args.plugins)
                    if args.dry_run
                    else service.apply(
                        update_names=names if names else None,
                        update_plugins=args.plugins,
                        activate=config["mode"] == "managed" and not args.no_activate,
                        configuration_only=not names,
                    )
                )
            elif args.command == "pin":
                if args.application not in service.enabled:
                    raise StackError("Enable the application before pinning a version")
                result = (
                    service.preview("pin", [args.application])
                    if args.dry_run
                    else service.apply(
                        update_names=[args.application],
                        pin=args.version,
                        activate=config["mode"] == "managed",
                    )
                )
                if args.dry_run:
                    result["requestedVersion"] = args.version
            elif args.command == "rollback":
                from agentnix.updates import scheduler
                from agentnix.updates.activation import restore_runtime

                lockfile = paths.lockfile(config)
                transaction = Transactions(
                    paths.state, paths.project, external=(lockfile, *scheduler.unit_paths(paths))
                )
                if args.dry_run:
                    result = transaction.rollback(True)
                else:
                    with (
                        locked(paths.state),
                        locked(lockfile.parent / ("." + lockfile.name + ".guard")),
                    ):
                        before = scheduler.active_units(paths.state)
                        result = transaction.rollback(
                            restore_runtime=lambda runtime: restore_runtime(paths.state, runtime)
                        )
                        result["notices"] = scheduler.reconcile(
                            before, scheduler.active_units(paths.state), service.builder.runner
                        )
            elif args.command == "export":
                result = export_environment(paths, config, args.destination, args.dry_run)
        print(
            json.dumps(result, indent=2, ensure_ascii=False)
            if getattr(args, "json", False)
            else format_output(result)
        )
        return 1 if args.command == "doctor" and not result["ok"] else 0
    except (StackError, OSError, ValueError) as exc:
        message = (
            str(exc)
            if isinstance(exc, StackError)
            else f"Operation failed ({type(exc).__name__}); no credentials are included in this diagnostic"
        )
        if getattr(args, "json", False):
            print(json.dumps({"error": message}), file=sys.stderr)
        else:
            print(f"agentnix: {message}", file=sys.stderr)
        return 1


def format_output(value):
    # Stable readable output shares the same data model as --json.
    return json.dumps(value, indent=2, ensure_ascii=False)
