import dataclasses
from typed_configparser import ConfigParser


"""
Config format:

[telegram]
token=
admin_usernames=username1,username2

[rating_db]
host=
port=
database=
user=
password=
"""


@dataclasses.dataclass
class TelegramSectionRaw:
    """Raw telegram section for parsing (without admin_usernames)."""
    token: str


@dataclasses.dataclass
class TelegramSection:
    token: str
    admin_usernames: list[str] = dataclasses.field(default_factory=list)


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
    
    # Parse raw telegram section (without admin_usernames to avoid type issues)
    telegram_raw = parser.parse_section(using_dataclass=TelegramSectionRaw, section_name='telegram')
    
    # Parse admin_usernames from comma-separated string (without @)
    admin_usernames_str = parser.get('telegram', 'admin_usernames', fallback='')
    admin_usernames = []
    if admin_usernames_str:
        admin_usernames = [
            x.strip().lstrip('@').lower() 
            for x in admin_usernames_str.split(',') 
            if x.strip()
        ]
    
    telegram_section = TelegramSection(
        token=telegram_raw.token,
        admin_usernames=admin_usernames,
    )
    
    return Config(
        telegram=telegram_section,
        rating_db=parser.parse_section(using_dataclass=PostgresSection, section_name='rating_db'),
    )
