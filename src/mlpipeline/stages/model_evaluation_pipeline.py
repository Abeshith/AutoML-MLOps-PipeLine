from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.model_evaluation import ModelEvaluation
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class ModelEvaluationPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Model Evaluation Pipeline started")
        config = self.config_manager.get_model_evaluation_config()
        evaluation = ModelEvaluation(config=config)
        artifact = evaluation.evaluate()
        logger.info(f"Model Evaluation Pipeline completed with metrics: {artifact.evaluation_metrics}")
        return artifact


if __name__ == "__main__":
    pipeline = ModelEvaluationPipeline()
    pipeline.run()