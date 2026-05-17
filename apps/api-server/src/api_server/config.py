from pydantic_settings import BaseSettings


class ServerConfig(BaseSettings):
    db_path: str = "replay.db"
    host: str = "0.0.0.0"
    port: int = 8080
    debug: bool = False
    service_name: str = "replay-api-server"

    model_config = {"env_prefix": "REPLAY_SERVER_"}
