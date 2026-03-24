from addict import Dict
import os

class Localconfig:
    PROJECT_NAME = "django-ruoyi-admin"

    REDIS_HOST = os.environ.get('REDIS_HOST', 'redis')
    REDIS_PORT = int(os.environ.get('REDIS_PORT', 6379))
    REDIS_DB = int(os.environ.get('REDIS_DB', 0))
    REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD', "123456")

    MYSQL_DB = os.environ.get('MYSQL_DATABASE', "django_ruoyi_admin")
    MYSQL_HOST = os.environ.get('MYSQL_HOST', "mysql")
    MYSQL_PORT = int(os.environ.get('MYSQL_PORT', 3306))
    MYSQL_USER = os.environ.get('MYSQL_USER', "root")
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', "root")
    MYSQL_ENGINE = 'django.db.backends.mysql'

    ENCRYPT_STRING = "c-QULHn+u=-BUSQ$"
    DEBUG = os.environ.get('DEBUG', 'True') == 'True'

    @classmethod
    def get_server_config(cls):
        return {item: getattr(cls, item) for item in dir(cls) if not item.startswith("__") and not callable(getattr(cls, item))}

config = Dict(Localconfig.get_server_config())

if __name__ == '__main__':
    print(config.MYSQL_DB)