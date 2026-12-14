"""Load the model and planner sources and verify their on-disk origin."""

from importlib import import_module
from pathlib import Path
import sys


BACKEND = Path(__file__).resolve().parent
PLANNING_V1 = (
    'build_supply_chain_graph',
    'propagate_disruption',
    'financial_blast_radius',
    'generate_mitigation_strategies',
    'optimize_mitigation',
)


def load_source(package, directory, name, legacy_name=None):
    target = directory / f'{name}.py'
    if not target.is_file() and legacy_name:
        target = directory / f'{legacy_name}.py'
    if not target.is_file():
        raise FileNotFoundError(target)

    if directory == BACKEND / package:
        module = import_module(f'{__package__}.{package}.{target.stem}')
    else:
        # The archived CLIs also accept explicitly selected source bundles.
        sys.path.insert(0, str(directory))
        try:
            module = import_module(target.stem)
        finally:
            sys.path.remove(str(directory))
    if Path(module.__file__).resolve() != target.resolve():
        raise ValueError(f'Module shadowing detected: {name}; run in a fresh process')
    return module


def load_planning(project, v2):
    original = project / 'src/backend/planning_v1'
    if not original.is_dir():
        original = project
    modules = {
        name: load_source('planning_v1', original, f'{name}_v1', legacy_name=name)
        for name in PLANNING_V1
    }
    modules.update({
        name: load_source('planning_v2', v2, name)
        for name in ('extend_dataset_v2', 'optimize_mitigation_v2')
    })
    return modules
