#!/usr/bin/env python3
"""
Radio Flow Pipeline - Main CLI entry point

Adapts event-flow methodology to Radio Nederland Wereldomroep broadcast schedules (1950-1966).
Implements Raymond Williams' concept of "flow" with both categorical and semantic measures.

Usage:
    python radio_flow_pipeline.py run --config radio_flow/config.yaml --stage all
    python radio_flow_pipeline.py run --config radio_flow/config.yaml --stage stage_a
    python radio_flow_pipeline.py validate --config radio_flow/config.yaml --test all
    python radio_flow_pipeline.py report --config radio_flow/config.yaml
"""

import argparse
import logging
import sys
import yaml
from pathlib import Path
from typing import Dict, Any

# Add radio_flow to Python path
sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


def load_config(config_path: Path) -> Dict[str, Any]:
    """Load YAML configuration file."""
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path) as f:
        config = yaml.safe_load(f)

    logger.info(f"Loaded config from {config_path}")
    logger.info(f"Project: {config['project']['name']}")

    return config


def setup_logging(config: Dict[str, Any]):
    """Configure logging from config."""
    log_config = config.get("logging", {})
    level_name = log_config.get("level", "INFO")
    level = getattr(logging, level_name.upper())

    logging.root.setLevel(level)

    # Optional file logging
    log_file = log_config.get("file")
    if log_file:
        handler = logging.FileHandler(log_file)
        handler.setFormatter(
            logging.Formatter(log_config.get("format", "%(message)s"))
        )
        logging.root.addHandler(handler)


def run_stage0(config: Dict[str, Any]):
    """Run Stage 0: Item extraction from page-level markdown."""
    from radio_flow.stages import stage0_extract_items
    logger.info("=" * 80)
    logger.info("STAGE 0: Item Extraction (LLM-based)")
    logger.info("=" * 80)
    stage0_extract_items.main(config)


def run_stage_a(config: Dict[str, Any]):
    """Run Stage A: Ingest & preprocess."""
    from radio_flow.stages import stage_a_ingest
    logger.info("=" * 80)
    logger.info("STAGE A: Ingest & Preprocess")
    logger.info("=" * 80)
    stage_a_ingest.main(config)


def run_stage_b(config: Dict[str, Any]):
    """Run Stage B: Embedding generation."""
    from radio_flow.stages import stage_b_embed
    logger.info("=" * 80)
    logger.info("STAGE B: Embedding Generation")
    logger.info("=" * 80)
    stage_b_embed.main(config)


def run_stage_c(config: Dict[str, Any]):
    """Run Stage C: Page-level semantic flow."""
    from radio_flow.stages import stage_c_page_flow
    logger.info("=" * 80)
    logger.info("STAGE C: Page-Level Semantic Flow")
    logger.info("=" * 80)
    stage_c_page_flow.main(config)


def run_stage_d(config: Dict[str, Any]):
    """Run Stage D: Day-level flow."""
    from radio_flow.stages import stage_d_day_flow
    logger.info("=" * 80)
    logger.info("STAGE D: Day-Level Flow")
    logger.info("=" * 80)
    stage_d_day_flow.main(config)


def run_stage_e(config: Dict[str, Any]):
    """Run Stage E: Week-level flow."""
    from radio_flow.stages import stage_e_week_flow
    logger.info("=" * 80)
    logger.info("STAGE E: Week-Level Flow")
    logger.info("=" * 80)
    stage_e_week_flow.main(config)


def run_stage_f(config: Dict[str, Any]):
    """Run Stage F: Transition analysis."""
    from radio_flow.stages import stage_f_transitions
    logger.info("=" * 80)
    logger.info("STAGE F: Transition Analysis")
    logger.info("=" * 80)
    stage_f_transitions.main(config)


def run_stage_g(config: Dict[str, Any]):
    """Run Stage G: Day-level windowed event flow."""
    from radio_flow.stages import stage_g_event_flow
    logger.info("=" * 80)
    logger.info("STAGE G: Event Flow (day-level, windowed)")
    logger.info("=" * 80)
    stage_g_event_flow.main(config)


def run_pipeline(config: Dict[str, Any], stage: str):
    """Run specified pipeline stage(s)."""
    stage_map = {
        "stage0": run_stage0,
        "stage_a": run_stage_a,
        "stage_b": run_stage_b,
        "stage_c": run_stage_c,
        "stage_d": run_stage_d,
        "stage_e": run_stage_e,
        "stage_f": run_stage_f,
        "stage_g": run_stage_g,
    }

    if stage == "all":
        # Run all stages in sequence
        stages = ["stage0", "stage_a", "stage_b", "stage_c", "stage_d", "stage_e", "stage_f"]
        for s in stages:
            try:
                stage_map[s](config)
            except ImportError as e:
                logger.error(f"Stage {s} not yet implemented: {e}")
                logger.info("Skipping to next stage...")
    else:
        # Run specific stage
        if stage not in stage_map:
            logger.error(f"Unknown stage: {stage}. Valid stages: {list(stage_map.keys()) + ['all']}")
            sys.exit(1)

        try:
            stage_map[stage](config)
        except ImportError as e:
            logger.error(f"Stage {stage} not yet implemented: {e}")
            sys.exit(1)


def run_validation(config: Dict[str, Any], test: str):
    """Run validation tests."""
    logger.info("=" * 80)
    logger.info("VALIDATION")
    logger.info("=" * 80)

    from radio_flow.validation import (
        cross_lingual,
        qualitative,
        shuffle_baseline,
        category_sanity
    )

    test_map = {
        "cross_lingual": cross_lingual.main,
        "qualitative": qualitative.main,
        "shuffle": shuffle_baseline.main,
        "category_sanity": category_sanity.main,
    }

    if test == "all":
        for test_name, test_fn in test_map.items():
            logger.info(f"\n--- Running {test_name} validation ---")
            try:
                test_fn(config)
            except ImportError as e:
                logger.warning(f"Validation test {test_name} not yet implemented: {e}")
    else:
        if test not in test_map:
            logger.error(f"Unknown test: {test}. Valid tests: {list(test_map.keys()) + ['all']}")
            sys.exit(1)

        try:
            test_map[test](config)
        except ImportError as e:
            logger.error(f"Validation test {test} not yet implemented: {e}")
            sys.exit(1)


def generate_report(config: Dict[str, Any]):
    """Generate analysis report."""
    logger.info("=" * 80)
    logger.info("GENERATE REPORT")
    logger.info("=" * 80)

    # Import report generator (to be implemented)
    # from radio_flow.utils import visualization
    # visualization.generate_report(config)

    logger.error("Report generation not yet implemented")
    logger.info("Outputs can be found in: " + config["paths"]["output_dir"])


def main():
    parser = argparse.ArgumentParser(
        description="Radio Flow Analysis Pipeline - Event-flow analysis of RNW broadcasts",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run pipeline stages")
    run_parser.add_argument(
        "--config",
        type=Path,
        default=Path("radio_flow/config.yaml"),
        help="Path to config file (default: radio_flow/config.yaml)"
    )
    run_parser.add_argument(
        "--stage",
        choices=["stage0", "stage_a", "stage_b", "stage_c", "stage_d", "stage_e", "stage_f", "stage_g", "all"],
        default="all",
        help="Stage to run (default: all)"
    )

    # Validate command
    val_parser = subparsers.add_parser("validate", help="Run validation tests")
    val_parser.add_argument(
        "--config",
        type=Path,
        default=Path("radio_flow/config.yaml"),
        help="Path to config file"
    )
    val_parser.add_argument(
        "--test",
        choices=["cross_lingual", "qualitative", "shuffle", "category_sanity", "all"],
        default="all",
        help="Validation test to run (default: all)"
    )

    # Report command
    rep_parser = subparsers.add_parser("report", help="Generate analysis report")
    rep_parser.add_argument(
        "--config",
        type=Path,
        default=Path("radio_flow/config.yaml"),
        help="Path to config file"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Load config
    config = load_config(args.config)
    setup_logging(config)

    # Run command
    try:
        if args.command == "run":
            run_pipeline(config, args.stage)
        elif args.command == "validate":
            run_validation(config, args.test)
        elif args.command == "report":
            generate_report(config)
    except Exception as e:
        logger.exception(f"Pipeline failed: {e}")
        sys.exit(1)

    logger.info("=" * 80)
    logger.info("PIPELINE COMPLETE")
    logger.info("=" * 80)


if __name__ == "__main__":
    main()
