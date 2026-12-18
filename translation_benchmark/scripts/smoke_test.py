from ..common import arguments
from .run_benchmark import run

if __name__ == "__main__":
    a = arguments(True)
    run(a, smoke=True)
    from .evaluate_results import annotate_smoke
    annotate_smoke(a.output_dir)
