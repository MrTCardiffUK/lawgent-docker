"""Seed missing user configuration atomically; never replace existing files."""
import os
from pathlib import Path
import sys
import tempfile


def initialize(directory, defaults):
    directory.mkdir(parents=True, exist_ok=True)
    templates = {
        "config.yaml": ((defaults / "config.yaml").read_bytes(), 0o644),
        "mcp.json": ((defaults / "mcp.json").read_bytes(), 0o644),
        ".env": (b"# Optional runtime settings. Portainer environment variables take precedence.\n", 0o600),
        "api_key": (b"# Optional KEY=value credentials. Prefer Portainer environment variables.\n", 0o600),
    }
    for name, (content, mode) in templates.items():
        target = directory / name
        if target.exists() or target.is_symlink():
            if not target.is_file():
                raise RuntimeError(f"{target} must be a file, not a directory or broken link")
            continue
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=directory, prefix=".seed-", delete=False) as stream:
                temporary = Path(stream.name)
                os.fchmod(stream.fileno(), mode)
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, target)
                print(f"Created {target}", flush=True)
            except FileExistsError:
                if not target.is_file():
                    raise RuntimeError(f"{target} must be a file")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    directory = Path(os.environ.get("LEGAL_HELPER_CONFIG_DIR", "/data/config"))
    os.environ["LEGAL_HELPER_CONFIG_DIR"] = str(directory)
    try:
        initialize(directory, Path("/usr/local/share/lawgent-defaults"))
    except (OSError, RuntimeError) as exc:
        sys.exit(f"Cannot initialize Lawgent configuration: {exc}. "
                 f"Ensure {directory} is writable by UID {os.getuid()}/GID {os.getgid()}.")
    if len(sys.argv) < 2:
        sys.exit("A command is required")
    os.execvp(sys.argv[1], sys.argv[1:])
