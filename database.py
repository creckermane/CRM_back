from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Используем SQLite в файле для сохранения данных между запусками.
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"


engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)


# автоматически фиксироваться или сбрасываться в БД, пока мы явно не вызовем commit().
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base - это базовый класс, от которого будут наследоваться наши модели SQLAlchemy.
Base = declarative_base()

# Вспомогательная функция для получения сессии БД.
# Используется как зависимость в FastAPI.
def get_db():
    db = SessionLocal()
    try:
        yield db  # Возвращаем сессию
    finally:
        db.close() # Закрываем сессию после использования