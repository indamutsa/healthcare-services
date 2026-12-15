"""
Main training script.
"""

from training.pipeline import TrainingPipeline
from utils.config_loader import load_config


def main():
    """Run training pipeline."""
    # Load configuration
    config_path = "configs/model_config.yaml"
    config = load_config(config_path)
    
    # Initialize and run pipeline
    pipeline = TrainingPipeline(config)
    pipeline.run()


if __name__ == "__main__":
    main()