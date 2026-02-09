from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.feature_engineering import FeatureEngineering
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class FeatureEngineeringPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Feature Engineering Pipeline started")
        config = self.config_manager.get_feature_engineering_config()
        feature_engineering = FeatureEngineering(config=config)
        artifact = feature_engineering.engineer_features()
        logger.info(f"Feature Engineering Pipeline completed: {artifact.message}")
        return artifact


if __name__ == "__main__":
    pipeline = FeatureEngineeringPipeline()
    pipeline.run()