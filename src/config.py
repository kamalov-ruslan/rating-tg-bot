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
    admin_ids: list[int] = dataclasses.field(default_factory=list)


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
    
    telegram_section = parser.parse_section(using_dataclass=TelegramSection, section_name='telegram')
    
    # Parse admin_ids from comma-separated string
    admin_ids_str = parser.get('telegram', 'admin_ids', fallback='')
    if admin_ids_str:
        telegram_section.admin_ids = [int(x.strip()) for x in admin_ids_str.split(',') if x.strip()]
    
    return Config(
        telegram=telegram_section,
        rating_db=parser.parse_section(using_dataclass=PostgresSection, section_name='rating_db'),
    )
