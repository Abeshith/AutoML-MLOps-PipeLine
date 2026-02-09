from mlpipeline.config.configuration import ConfigurationManager
from mlpipeline.components.model_pusher import ModelPusher
from mlpipeline.logging.logger import get_logger

logger = get_logger(__name__)


class ModelPusherPipeline:
    def __init__(self):
        self.config_manager = ConfigurationManager()
    
    def run(self):
        logger.info("Model Pusher Pipeline started")
        config = self.config_manager.get_model_pusher_config()
        pusher = ModelPusher(config=config)
        artifact = pusher.push_model()
        logger.info(f"Model Pusher Pipeline completed: {artifact.message}")
        return artifact


if __name__ == "__main__":
    pipeline = ModelPusherPipeline()
    pipeline.run()