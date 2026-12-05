"""First-start creation is offline, atomic and preserves user files."""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
from pathlib import Path
import tempfile

spec = importlib.util.spec_from_file_location('bootstrap', Path(__file__).resolve().parents[1] / 'container/bootstrap.py')
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    defaults = root / 'defaults'; defaults.mkdir()
    (defaults / 'config.yaml').write_text('provider: openai\n')
    (defaults / 'mcp.json').write_text('{"mcpServers": {}}\n')
    directory = root / 'config'
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: bootstrap.initialize(directory, defaults), range(2)))
    assert (directory / 'config.yaml').read_text() == 'provider: openai\n'
    assert (directory / '.env').stat().st_mode & 0o777 == 0o600
    assert (directory / 'api_key').stat().st_mode & 0o777 == 0o600
    for filename in ('config.yaml', 'mcp.json', '.env', 'api_key'):
        (directory / filename).write_text('user-edited\n')
    (defaults / 'config.yaml').write_text('changed-image-default\n')
    bootstrap.initialize(directory, defaults)
    assert all((directory / filename).read_text() == 'user-edited\n' for filename in ('config.yaml', 'mcp.json', '.env', 'api_key'))
    assert not list(directory.glob('.seed-*'))
    (directory / 'config.yaml').unlink()
    (directory / 'config.yaml').mkdir()
    try:
        bootstrap.initialize(directory, defaults)
        raise AssertionError('Directory used as config file was accepted')
    except RuntimeError as error:
        assert 'must be a file' in str(error)
print('First-start, concurrent initialization and preservation tests passed')
