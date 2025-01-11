import dataclasses
from typed_configparser import ConfigParser


"""
Config format:

[telegram]
token=

[rating_db]
host=
port=
database=
user=
password=
"""


@dataclasses.dataclass
class TelegramSection:
    token: str


@dataclasses.dataclass
class PostgresSection:
    host: str
    port: str
    database: str
    user: str
    password: str


@dataclasses.dataclass
class Config:
    telegram: TelegramSection
    rating_db: PostgresSection


def load_config(filename):
    parser = ConfigParser()
    parser.read(filename)
    return Config(
        telegram=parser.parse_section(using_dataclass=TelegramSection, section_name='telegram'),
        rating_db=parser.parse_section(using_dataclass=PostgresSection, section_name='rating_db'),
    )
