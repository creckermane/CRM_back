from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
# Изменено: абсолютный импорт
from database import Base

# Модель Operator представляет оператора службы поддержки.
class Operator(Base):
    __tablename__ = "operators"  # Имя таблицы в БД

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False) # Активен ли оператор, может ли получать новые лиды
    max_leads = Column(Integer, default=10, nullable=False) # Максимальное количество активных лидов, которое может обрабатывать оператор
    current_leads_count = Column(Integer, default=0, nullable=False) # Текущее количество активных лидов у оператора

    # Отношения с другими моделями
    configs = relationship("SourceOperatorConfig", back_populates="operator", cascade="all, delete-orphan")
    calls = relationship("Call", back_populates="operator")

# Модель Lead представляет конечного клиента.
class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, index=True, nullable=False) # Уникальный внешний идентификатор (например, ID в мессенджере, телефон)
    name = Column(String, nullable=True) # Имя лида (опционально)

    # Отношения с другими моделями
    calls = relationship("Call", back_populates="lead", cascade="all, delete-orphan")

# Модель Source представляет источник обращения (например, конкретный бот).
class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False) # Уникальное имя источника

    # Отношения с другими моделями
    configs = relationship("SourceOperatorConfig", back_populates="source", cascade="all, delete-orphan")
    calls = relationship("Call", back_populates="source", cascade="all, delete-orphan")

# Модель SourceOperatorConfig связывает источник с оператором и определяет его "вес" для этого источника.
class SourceOperatorConfig(Base):
    __tablename__ = "source_operator_configs"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=False)
    weight = Column(Integer, default=1, nullable=False) # Вес оператора для данного источника, используется для распределения

    # Отношения с другими моделями
    source = relationship("Source", back_populates="configs")
    operator = relationship("Operator", back_populates="configs")

# Модель Call представляет конкретное обращение лида из определенного источника.
class Call(Base):
    __tablename__ = "calls"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True) # Оператор, назначенный на это обращение (может быть NULL)
    is_active = Column(Boolean, default=True, nullable=False) # Флаг активности обращения. Если True, учитывается в current_leads_count оператора.
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False) # Время создания обращения
    additional_data = Column(String, nullable=True) # Дополнительные данные обращения (например, текст сообщения, JSON-строка)

    # Отношения с другими моделями
    lead = relationship("Lead", back_populates="calls")
    source = relationship("Source", back_populates="calls")
    operator = relationship("Operator", back_populates="calls")