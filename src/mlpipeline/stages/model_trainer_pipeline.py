from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.automl_trainer import AutoMLTrainer
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class ModelTrainerPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Model Trainer Pipeline started")
        config = self.config_manager.get_model_trainer_config()
        trainer = AutoMLTrainer(config=config)
        artifact = trainer.train()
        logger.info(f"Model Trainer Pipeline completed with metrics: {artifact.train_metrics}")
        return artifact


if __name__ == "__main__":
    pipeline = ModelTrainerPipeline()
    pipeline.run()