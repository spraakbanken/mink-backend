"""Default configuration for Sparv module."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class SparvSettings(BaseSettings):
    """Settings for the Sparv module."""

    SPARV_ENABLED: bool = True  # Whether Sparv integration is enabled
    SPARV_RES_INFO: str = "The corpus resource type is used to store corpora that can be processed with Sparv."

    SPARV_CACHE_LIFETIME: int = 60 * 60 * 24 * 10  # How long to cache output from static Sparv commands (in seconds)
    SPARV_EXPORT_CONTENTS_CACHE_LIFETIME: int = 60 * 60  # Cache time for per-corpus export listings

    SPARV_RECOMMENDED_MIN_FILE_LENGTH: int = 1024 * 1024 * 1  # Recommended min size (bytes) for one corpus source file
    SPARV_RECOMMENDED_MAX_FILE_LENGTH: int = 1024 * 1024 * 5  # Recommended max size (bytes) for one corpus source file

    # Sparv server settings
    SPARV_HOST: str = ""  # Host where Sparv is run
    SPARV_USER: str = ""  # User for running Sparv (has no effect if SPARV_HOST is localhost)
    # Dir where user corpora are stored and run, e.g. "/home/user/mink-data/corpus"
    SPARV_CORPORA_DIR: str = ""
    # Dir for running listings like 'sparv run -l', e.g. "/home/user/mink-data/corpus/default"
    SPARV_DEFAULT_CORPORA_DIR: str = ""
    # Environment variables to set when running Sparv, e.g. SPARV_DATADIR=/home/user/sparv-pipeline/data/
    SPARV_ENVIRON: str = ""
    # Command for calling Sparv, e.g. "/home/user/sparv-pipeline/venv/bin/python -u -m sparv"
    SPARV_COMMAND: str = ""
    SPARV_RUN: str = "run --socket ~/sparv-pipeline/sparv.socket --json-log --log-to-file info"  # Sparv's 'run' command
    SPARV_INSTALL: str = "install --json-log --log-to-file info"  # Sparv's 'install' command
    SPARV_UNINSTALL: str = "uninstall --log-to-file info"  # Sparv's 'uninstall' command

    # Sparv data dirs and file naming
    SPARV_SOURCE_DIR: str = "source"  # Dir for storing corpus source files
    SPARV_EXPORT_DIR: str = "export"  # Dir for storing corpus exports
    SPARV_WORK_DIR: str = "sparv-workdir"  # Dir for Sparv work files
    SPARV_LOG_DIR: str = "logs"  # Dir for Sparv log files
    SPARV_CORPUS_CONFIG: str = "config.yaml"  # Name of the corpus config file
    SPARV_PLAIN_TEXT_FILE: str = "@text"  # Name of the plain text file in Sparv

    # Path to the JSON file listing available Sparv analyses. If overridden in .env the path becomes relative to the
    # instance dir, unless an absolute path is given. The file must contain valid JSON.
    SPARV_AVAILABLE_ANALYSES_FILE: str = str(Path(__file__).resolve().parent / "data" / "available_analyses.json")

    # File extensions for corpus input and the modules that handle them
    SPARV_IMPORTER_MODULES: dict[str, str] = Field(
        default_factory=lambda: {
            ".xml": "xml_import",
            ".txt": "text_import",
            ".docx": "docx_import",
            ".odt": "odt_import",
            ".pdf": "pdf_import",
        }
    )

    SPARV_NOHUP_FILE: str = "mink.out"  # File collecting Sparv output for a job
    SPARV_TMP_RUN_SCRIPT: str = "run_sparv.sh"  # Temporary Sparv run script created for every job
    # Max size (chars) to keep for each of the warnings/errors/misc output fields (prevents oversized cache items)
    SPARV_OUTPUT_MAX_LENGTH: int = 1024 * 200

    # Default export formats to create if nothing is specified
    SPARV_DEFAULT_EXPORTS: list[str] = Field(
        default_factory=lambda: [
            "xml_export:pretty",
            "text_export:plain_text",
            "csv_export:csv",
            "stats_export:sbx_freq_list",
            "conll_export:conllu",
        ]
    )
    # Glob patterns for exports that will be excluded from listings and downloads
    SPARV_EXPORT_BLACKLIST: list[str] = Field(
        default_factory=lambda: [
            "cwb.*",
            "korp.*",
            "sbx_strix.*",
        ]
    )
    # Default Korp install targets to create
    SPARV_DEFAULT_KORP_INSTALLS: list[str] = Field(
        default_factory=lambda: [
            "korp:install_timespan",
            "korp:install_config",
            "korp:install_lemgrams",
            "korp:install_wordpicture",
        ]
    )
    # Default Korp uninstall targets
    SPARV_DEFAULT_KORP_UNINSTALLS: list[str] = Field(
        default_factory=lambda: [
            "cwb:uninstall_corpus",
            "korp:uninstall_timespan",
            "korp:uninstall_config",
            "korp:uninstall_lemgrams",
            "korp:uninstall_wordpicture",
        ]
    )
    # Default Strix install targets to create
    SPARV_DEFAULT_STRIX_INSTALLS: list[str] = Field(
        default_factory=lambda: [
            "sbx_strix:install_config",
            "sbx_strix:install_corpus",
            "sbx_strix:install_xml",
        ]
    )
    # Default Strix uninstall targets
    SPARV_DEFAULT_STRIX_UNINSTALLS: list[str] = Field(
        default_factory=lambda: [
            "sbx_strix:uninstall_config",
            "sbx_strix:uninstall_corpus",
            "sbx_strix:uninstall_xml",
        ]
    )
    # Config options that users are not allowed to set
    SPARV_PROTECTED_CONFIG_OPTIONS: list[str] = Field(
        default_factory=lambda: [
            "cwb",
            "korp.config_dir",
            "korp.modes",
            "korp.mysql_dbname",
            "korp.protected",
            "korp.remote_host",
            "korp.wordpicture_table",
            "sbx_strix",
            "hunpos.binary",
            "hunpus.model",
            "segment.tokenizer_config",
            "import.source_dir",
            "swener.binary",
        ]
    )

    # Annotations which are automatically added to every corpus, regardless of the analyses run, unless a custom config
    # is uploaded. These are needed for Korp and Strix to work properly.
    SPARV_AUTO_ANNOTATIONS: list[str] = Field(
        default_factory=lambda: [
            "<sentence>:misc.id",
            "<text>:misc.id as _id",
            "<text>:misc.source",
            "<token>:misc.head as _head",
            "<token>:misc.tail as _tail",
        ]
    )

    # -----------------------------------------
    # Sparv demo mode settings
    # -----------------------------------------

    # Dir for running demo corpora, e.g. "/home/user/mink-data/corpus/demo"
    SPARV_DEMO_CORPORA_DIR: str = ""

    # Default config file path for demo corpora. If overridden in .env the path becomes relative to the instance dir,
    # unless an absolute path is given. Make sure the file contains a valid Sparv config.
    SPARV_DEMO_DEFAULT_CONFIG: str = str(Path(__file__).resolve().parent / "data" / "default_demo_config.yaml")

    # Filename for the input text file in demo corpora to be created as input for Sparv
    SPARV_DEMO_INPUT_FILENAME: str = "input.txt"

    # Default demo export formats to create
    SPARV_DEMO_DEFAULT_EXPORTS: list[str] = Field(
        default_factory=lambda: [
            "xml_export:pretty",
            "csv_export:csv",
        ]
    )

    # Named files returned by `/demo/corpus/export/get/`, relative to the export directory.
    # Must be included in the default demo exports.
    SPARV_DEMO_OUTPUT_FILES: dict[str, str] = Field(
        default_factory=lambda data: {
            "xml": f"xml_export.pretty/{Path(data['SPARV_DEMO_INPUT_FILENAME']).stem}_export.xml",
            "csv": f"csv_export/{Path(data['SPARV_DEMO_INPUT_FILENAME']).stem}.csv",
        }
    )

    SPARV_DEMO_ALLOWED_EXPORTS: list[str] = Field(
        default_factory=lambda: [
            "xml_export:pretty",
            "text_export:plain_text",
            "csv_export:csv",
            "stats_export:freq_list",
        ]
    )

    SPARV_DEMO_ALLOWED_EXPORT_PATHS: list[str] = Field(
        default_factory=lambda: [
            "xml_export.pretty",
            "csv_export",
            "text_export",
            "stats_export.frequency_list",
        ]
    )

    # How long a demo resource is kept before it expires (in hours)
    SPARV_DEMO_RESOURCE_LIFETIME: int = 24 * 7

    model_config = SettingsConfigDict(
        env_file=".env",  # Load variables from a .env file if it exists
        env_file_encoding="utf-8",
        extra="ignore",  # Ignore extra environment variables from other modules
    )


sparv_settings = SparvSettings()
