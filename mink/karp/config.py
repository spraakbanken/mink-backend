"""Default configuration for Karp module."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class KarpSettings(BaseSettings):
    """Settings for the Karp module."""

    KARP_ENABLED: bool = True  # Whether Karp integration is enabled
    KARP_RES_INFO: str = "The lexicon resource type is used to store lexicons that can be processed with Karp."

    KARP_CACHE_LIFETIME: int = 60 * 60 * 24 * 10  # How long to cache output from static Karp commands (in seconds)
    KARP_OUTPUT_CONTENTS_CACHE_LIFETIME: int = 60 * 60  # Cache time for per-lexicon output listings

    # Karp server settings
    KARP_HOST: str = ""  # Host where Karp is run
    KARP_USER: str = ""  # User for running Karp
    KARP_DATA_DIR: str = ""  # Dir where user lexicons are stored and run
    KARP_PARENT_CONFIG: str = ""  # Path to parent config file that is used for all Karp runs
    KARP_COMMAND: str = ""  # Command for calling Karp, e.g. "~/.local/bin/karp-pipeline"
    KARP_RUN: str = "run --json-output"  # Karp's 'run' command
    KARP_INSTALL_KARPS: str = "install karps --json-output"  # Karp's 'install karps' command
    KARP_UNINSTALL_KARPS: str = "uninstall karps --json-output"  # Karp's 'uninstall karps' command
    KARP_INSTALL_KARPRED: str = "install karp_red --json-output"  # Karp's 'install karp_red' command
    KARP_UNINSTALL_KARPRED: str = "uninstall karp_red --json-output"  # Karp's 'uninstall karp_red' command

    # Karp data dirs and file naming
    KARP_SOURCE_DIR: str = "source"  # Dir for storing source files
    KARP_OUTPUT_DIR: str = "output"  # Dir for storing karp output
    KARP_CONFIG: str = "config.yaml"  # Name of the config file

    # Glob patterns for output files that will be excluded from listings and downloads
    KARP_OUTPUT_BLACKLIST: list[str] = Field(
        default_factory=lambda: [
            "export/*.jsonl",
            "datatransform/*",
            "generate_categorical_values/*",
            "karp_red/*",
            "karps/*",
            "mink/*",
            "sbxmetadata/*",
            "sbxrepo/*",
            "schema/*",
        ]
    )

    KARP_NOHUP_FILE: str = "mink.out"  # File collecting Karp output for a job
    KARP_TMP_RUN_SCRIPT: str = "run_karp.sh"  # Temporary Karp run script created for every job
    # Max size (chars) to keep for each of the warnings/errors/misc output fields (prevents oversized cache items)
    KARP_OUTPUT_MAX_LENGTH: int = 1024 * 200

    model_config = SettingsConfigDict(
        env_file=".env",  # Load variables from a .env file if it exists
        env_file_encoding="utf-8",
        extra="ignore",  # Ignore extra environment variables from other modules
    )


karp_settings = KarpSettings()
